import csv,json,re,unittest,tempfile,sqlite3
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from gateway import Gateway
from replay import Receiver,Fake,frame,run,read,digest
from twin import Twin,TAGS
from mqtt_link import Link
import queue

class Study(unittest.TestCase):
    def test_dataset(self):
        for line in Path('SHA256SUMS').read_text().splitlines():
            h,name=line.split()
            self.assertEqual(h,digest(name))
            if Path(name).name.startswith('hai-') and name.endswith('.csv'):
                with open(name) as f: cols=next(csv.reader(f))
                self.assertEqual(len(cols),87)
                for p,t in TAGS.items():
                    self.assertIn(t,cols)
                    self.assertTrue(t.startswith(p+'_'))
        self.assertEqual(read(Path('.data/hai-23.05/hai-test1.csv'),0,1)[0][1],
                         [29.21143,916,13539])

    def test_label_boundaries(self):
        for n in '12':
            root=Path('.data/hai-23.05')
            with (root/f'hai-test{n}.csv').open() as f: times=[l[:19] for l in f][1:]
            with (root/f'label-test{n}.csv').open() as f: labels=list(csv.DictReader(f))
            self.assertEqual(len(times),len(labels))
            edges=[]
            for i,(t,r) in enumerate(zip(times,labels)):
                self.assertEqual(r['timestamp'],t if n=='1' else t[:16].replace(' 0',' '))
                if r['label']=='1' and (labels[i-1]['label']=='0' or labels[i+1]['label']=='0'):
                    edges.append(t)
            summary=(root/f'summary_label{n}.txt').read_text()
            self.assertEqual(edges,re.findall(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d',summary)[2:])

    def test_wire(self):
        bus=Fake('complete')
        for i in range(50):
            b=frame('a'*32,i,'2022-08-19 09:00:00',-1.7976931348623157e308)
            self.assertLessEqual(len(b),160)
            self.assertLessEqual(5+2+len('hai/out/P1')+7+160,256)
            bus.send('P1',b,i)
        self.assertEqual(len(bus.history['P1']),16)
        self.assertRaises(ValueError,frame,'a'*200,0,'t',1)

    def test_newest_only(self):
        rx=Receiver('r',{'P1':'chip'},lambda x:None)
        for i in range(3):rx.sent['P1',i]=frame('r',i,'t',i)
        for i in [1,0,1,2]:
            rx.accept('P1','chip|'+rx.sent['P1',i],1.1,1.2)
        for bad in ['wrong|r|1|t|1','chip|r|1|t|2','chip|stale|1|t|1']:
            rx.accept('P1',bad,3,3)
        self.assertEqual(rx.held['P1'],(1,1))
        self.assertEqual(rx.stats['out_of_order'],1)
        self.assertEqual(rx.stats['invalid'],4)
        self.assertEqual(rx.stats['duplicate'],1)

    def test_model_boundary(self):
        calls=[]
        def spy(h):
            calls.append(h)
            return [x[-1] for x in h]
        model=Twin(spy)
        for i in range(40):
            held={p:(i,1000*k+i) for k,p in enumerate(TAGS)}
            model.tick(i,held)
            if i>=7:
                self.assertEqual(calls[-1],[[1000*k+j for j in range(max(0,i-31),i+1)] for k in range(3)])
        s=model.tick(40,{'P1':(41,999999),'P2':(40,1040)})
        self.assertEqual(len(calls[-1]),1)
        self.assertEqual(s['security']['chronos'],'insufficient evidence')

    def test_leakage_and_reproduction(self):
        cfg=dict(file='hai-test1.csv',mode='fake',virtual=True,speed=1,scenario='complete',start=1500,count=20)
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def spy(h):
                calls.append(h)
                return [x[-1] for x in h]
            a=run(cfg,spy,Path(d))
            actual=read(Path('.data/hai-23.05/hai-test1.csv'),1500,20)
            for i,h in enumerate(calls,7):
                self.assertEqual(h,[[v[k] for t,v in actual[:i+1]] for k in range(3)])
            b=run(json.loads((a/'config.json').read_text()),spy,Path(d))
            for name in ['report.json','states.jsonl']:
                self.assertEqual((a/name).read_bytes(),(b/name).read_bytes())
            self.assertEqual(len((a/'packets.jsonl').read_text().splitlines()),120)
            for case,metric in [('drop','missing'),('delay','late'),('reorder','out_of_order'),('duplicate','duplicate')]:
                path=run(dict(cfg,scenario=case),spy,Path(d))
                r=json.loads((path/'report.json').read_text())
                self.assertGreater(r['packets'][metric],0)
                if case=='drop': self.assertEqual(r['services']['P3']['observability'],0)

    def test_pi_log(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'pi.sqlite'
            g=Gateway(db)
            c=Mock()
            c.publish.return_value.rc=0
            for topic,retain in [('hai/in/P2',False),('hai/out/P2',False),('hai/out/P2',True)]:
                g.receive(c,None,SimpleNamespace(topic=topic,retain=retain,payload=b'123'))
            c.publish.assert_called_once_with('hai/rx/P2',b'123')
            g.db.close()
            con=sqlite3.connect(db)
            self.assertEqual(con.execute('select count(*) from packets where pi_epoch_ns>0 and pi_mono_ns>0').fetchone()[0],3)
            con.close()
            link=Link.__new__(Link)
            link.queue=queue.SimpleQueue()
            link.receive(None,None,SimpleNamespace(topic='hai/rx/P2',payload=b'123',retain=False))
            self.assertEqual(list(link.drain(1))[0][1:],('P2','123'))
