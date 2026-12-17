"""Loopback Mosquitto integration. No physical devices or real credentials."""
import os,sys,shutil,tempfile,time,secrets,subprocess,sqlite3,json
from pathlib import Path
from mqtt_link import connect,Link
from gateway import Gateway
from replay import frame,read,Receiver
from twin import TAGS

def test():
    src=Path(__file__).resolve().parent
    rows=read(src/'.data/hai-23.05/hai-test1.csv',1400,60)
    broker=shutil.which('mosquitto')
    passwd=shutil.which('mosquitto_passwd')
    assert broker and passwd
    old=os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            server(tmp,src,rows,broker,passwd)
        finally:
            os.chdir(old)

def server(tmp,src,rows,broker,passwd):
    ids=dict(P1='000001',P2='000002',P3='000003')
    cfg={}
    pw=Path(tmp)/'passwords'
    for user in ['pc','gateway',*ids]:
        cfg[user]=dict(host='127.0.0.1',port=31883,password=secrets.token_hex(20))
    pw.write_text(''.join(u+':'+v['password']+'\n' for u,v in cfg.items()))
    pw.chmod(0o600)
    subprocess.run([passwd,'-U',str(pw)],check=True)
    Path('pc.local').write_text(json.dumps(dict(cfg['pc'],chips=ids)))
    Path('local.conf').write_text(f'listener 31883 127.0.0.1\nallow_anonymous false\npassword_file {pw}\nacl_file {src}/hai.acl\n')
    proc=subprocess.Popen([broker,'-c','local.conf'])
    clients=[]
    gate=Gateway('test.sqlite')
    try:
        time.sleep(.35)
        assert proc.poll() is None
        clients.append(connect(cfg['gateway'],'gateway',['hai/in/+','hai/out/+'],gate.receive))
        def echo(p):
            def cb(c,u,m): c.publish('hai/out/'+p,ids[p].encode()+b'|'+m.payload)
            return cb
        for p in ids:
            clients.append(connect(cfg[p],p,['hai/in/'+p],echo(p)))
        link=Link()
        clients.append(link.client)
        rx=Receiver('test',ids,lambda x:None)
        for i,(stamp,values) in enumerate(rows):
            for p,v in zip(TAGS,values):
                rx.sent[p,i]=frame('test',i,stamp,v)
                link.send(p,rx.sent[p,i],i)
            end=time.monotonic()+2
            while len(rx.seen)<3*(i+1) and time.monotonic()<end:
                time.sleep(.01)
                for arrival,p,b in link.drain(None):rx.accept(p,b,i+.1,i+.11)
            assert len(rx.seen)==3*(i+1),rx.stats
        assert rx.stats=={'accepted':180}
    finally:
        for c in clients:c.disconnect();c.loop_stop()
        gate.db.close()
        proc.terminate()
        proc.wait(timeout=5)
    db=sqlite3.connect('test.sqlite')
    counts=dict(db.execute('select topic,count(*) from packets group by topic'))
    db.close()
    assert len(counts)==6 and set(counts.values())=={60},counts
    print('PASS loopback only, software endpoints, 180 validated echoes, SQLite after reopen',counts)

if __name__=='__main__':test()
