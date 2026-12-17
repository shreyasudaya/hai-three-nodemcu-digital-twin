import argparse,csv,datetime,hashlib,heapq,itertools,json,math,time,uuid,re
from pathlib import Path
from collections import Counter,deque
from twin import TAGS,LIMITS,Chronos,Twin,CHECKPOINT

def digest(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()

def read(file,start,count):
    with file.open() as f:
        columns=next(csv.reader(f))
        reader=csv.DictReader(itertools.islice(f,start,start+count),fieldnames=columns)
        if not set(TAGS.values())<=set(reader.fieldnames):
            raise ValueError('Missing HAI tags or LFS pointer')
        rows=[]
        for r in reader:
            t=datetime.datetime.fromisoformat(r['timestamp'])
            if rows and (t-prev).total_seconds()!=1: raise ValueError('noncontinuous file')
            prev=t
            vals=[float(r[k]) for k in TAGS.values()]
            if not all(map(math.isfinite,vals)): raise ValueError('invalid measurement')
            rows.append((r['timestamp'],vals))
    if not rows: raise ValueError('empty slice')
    return rows

def frame(run,i,t,v):
    b=f'{run}|{i}|{t}|{v!r}'
    if len(b.encode())>160: raise ValueError('frame too long')
    return b

class Fake:
    def __init__(self,scenario):
        self.queue=[]
        self.chips={p:'fake'+p for p in TAGS}
        self.history={p:deque(maxlen=16) for p in TAGS}
        self.scenario=scenario
    def send(self,p,b,i):
        self.history[p].append(b)
        if self.scenario=='drop' and p=='P3': return
        delay=.05
        if self.scenario=='delay' and p=='P2': delay=1.2
        if self.scenario=='reorder' and p=='P1' and i%2==0: delay=1.25
        for dt in ([delay,.15] if self.scenario=='duplicate' else [delay]):
            heapq.heappush(self.queue,(i+dt,p,self.chips[p]+'|'+b))
    def drain(self,until):
        while self.queue and self.queue[0][0]<=until:
            yield heapq.heappop(self.queue)
    def close(self): pass

class Receiver:
    def __init__(self,run,chips,log):
        self.run,self.chips,self.log=run,chips,log
        self.held={}
        self.sent={}
        self.seen=set()
        self.stats=Counter()
        self.events={p:[] for p in TAGS}
    def accept(self,p,msg,arrival,available):
        try:
            chip,b=msg.split('|',1)
            run,num,stamp,value=b.split('|')
            i=int(num)
            if (run!=self.run or chip!=self.chips[p] or self.sent[p,i]!=b
                or available<i or arrival>available): raise ValueError()
        except (KeyError,ValueError):
            self.stats['invalid']+=1
            self.log(dict(status='invalid',station=p,arrival=arrival))
            return
        late=available>i+.5
        if late: self.stats['late']+=1
        if (p,i) in self.seen: status='duplicate'
        elif i<=self.held.get(p,(-1,))[0]: status='out_of_order'
        else:
            status='accepted'
            self.held[p]=(i,float(value))
            self.events[p].append((i,float(value),available))
        self.seen.add((p,i))
        self.stats[status]+=1
        self.log(dict(status=status,station=p,seq=i,arrival=arrival,available=available,
                      late=late,packet=msg))

def save(file,x):
    file.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')

def run(cfg,predict=None,root=Path('runs')):
    name=cfg['file']
    if not re.fullmatch(r'hai-(train[1-4]|test[12])\.csv',name): raise ValueError(name)
    file=Path('.data/hai-23.05')/name
    rows=read(file,cfg['start'],cfg['count'])
    if cfg['mode'] not in ('fake','real'): raise ValueError('mode')
    real=cfg['mode']=='real'
    speed=cfg['speed']
    virtual=cfg['virtual']
    if speed<=0 or not math.isfinite(speed) or real and virtual:
        raise ValueError('invalid timing/mode')
    rid=uuid.uuid4().hex
    out=root/rid
    out.mkdir(parents=True)
    save(out/'config.json',cfg)
    files=[file]
    if name.startswith('hai-test'): files.append(file.with_name(name.replace('hai','label')))
    hashes={str(f):digest(f) for f in files}
    for line in Path('SHA256SUMS').read_text().splitlines():
        h,f=line.split()
        if f in hashes and hashes[f]!=h: raise ValueError(f)
    code={str(f):digest(f) for f in [*Path('.').glob('*.py'),*Path('firmware').glob('*/*.ino'),
                                   Path('firmware/node.h'),Path('requirements.txt')]}
    twin=Twin(predict or Chronos())
    if real:
        from mqtt_link import Link
        bus=Link()
    else: bus=Fake(cfg['scenario'])
    meta=dict(run=rid,version='HAI 23.05',sha256=hashes,code=code,tags=TAGS,limits=LIMITS,
              checkpoint=CHECKPOINT if predict is None or isinstance(predict,Chronos) else 'test double',chips=bus.chips,
              phase=.5,grace=2,rows=len(rows),start_epoch_ns=time.time_ns(),
              outputs=['packets.jsonl','states.jsonl','report.json'])
    save(out/'metadata.json',meta)
    states,queries,decisions=[],[],[]
    with (out/'packets.jsonl').open('w') as log,(out/'states.jsonl').open('w') as stream:
        def record(x): print(json.dumps(x),file=log)
        rx=Receiver(rid,bus.chips,record)
        origin=time.monotonic()
        def now(): return (time.monotonic()-origin)*speed
        def wait(t):
            if not virtual: time.sleep(max(0,(t-now())/speed))
        pending=[]
        def drain(t):
            if not real:
                wait(t)
                for a,p,msg in bus.drain(t): rx.accept(p,msg,a,a+.01)
                return
            # Controlled impairments only after actual MQTT returns.
            while True:
                for wall,p,msg in bus.drain(t):
                    a=(wall-origin)*speed
                    try: seq=int(msg.split('|')[2])
                    except (IndexError,ValueError): seq=-1
                    case=cfg['scenario']
                    if case=='drop' and p=='P3':
                        record(dict(status='injected_drop',station=p,seq=seq,arrival=a,packet=msg))
                        continue
                    delay=0
                    if case=='delay' and p=='P2': delay=1.2
                    if case=='reorder' and p=='P1' and seq%2==0: delay=1.25
                    heapq.heappush(pending,(a+delay,a,p,msg))
                    if case=='duplicate': heapq.heappush(pending,(a+.1,a,p,msg))
                while pending and pending[0][0]<=now():
                    _,a,p,msg=heapq.heappop(pending)
                    rx.accept(p,msg,a,now())
                if now()>=t: break
                time.sleep(min(.0008,(max(0,t-now()))/speed))
        try:
            for i,(stamp,vals) in enumerate(rows):
                wait(i)
                for p,v in zip(TAGS,vals):
                    b=frame(rid,i,stamp,v)
                    rx.sent[p,i]=b
                    bus.send(p,b,i)
                    record(dict(status='sent',station=p,seq=i,packet=b,sent=now() if real else i))
                drain(i+.5)
                q=now() if real else i+.5
                queries.append(q)
                s=twin.tick(i,rx.held)
                states.append(s)
                decisions.append(now() if real else q)
                print(json.dumps(dict(seq=i,timestamp=stamp,held=rx.held,query=q,
                                      decision_time=decisions[-1],**s)),file=stream)
            drain(len(rows)+1.5)
        finally: bus.close()
        for p,i in sorted(set(rx.sent)-rx.seen):
            rx.stats['missing']+=1
            record(dict(status='missing',station=p,seq=i))
    from evaluate import offline
    result=offline(rows,file,cfg['start'],states,rx.events,queries,decisions)
    result['packets']=dict(rx.stats)
    save(out/'report.json',result)
    print(out,dict(rx.stats),flush=True)
    return out

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--config')
    ap.add_argument('--file',default='hai-train1.csv')
    ap.add_argument('--start',type=int,default=0)
    ap.add_argument('--count',type=int,default=60)
    ap.add_argument('--speed',type=float,default=1)
    ap.add_argument('--mode',choices=['fake','real'],default='fake')
    ap.add_argument('--virtual',action='store_true')
    ap.add_argument('--scenario',choices=['complete','drop','delay','reorder','duplicate'],default='complete')
    args=vars(ap.parse_args())
    config=args.pop('config')
    run(json.loads(Path(config).read_text()) if config else args)
