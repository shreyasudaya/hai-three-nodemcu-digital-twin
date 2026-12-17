"""Check replay packet logs against the independent Ubuntu SQLite MQTT log."""
import json,sqlite3,csv,sys
from pathlib import Path
from collections import Counter,defaultdict
dest=Path(sys.argv[1] if len(sys.argv)>1 else 'results/ubuntu')
data=json.loads((dest/'study.json').read_text())
assert len(data)==58
ids={r['metadata']['run'] for r in data}
assert len(ids)==58
counts=defaultdict(Counter)
db=sqlite3.connect('file:'+str(Path(sys.argv[2] if len(sys.argv)>2 else '.lab/ubuntu.sqlite'))+'?mode=ro',uri=True)
with (dest/'gateway.csv').open('w') as stream:
 w=csv.writer(stream)
 w.writerow(['id','ubuntu_epoch_ns','ubuntu_monotonic_ns','topic','payload'])
 for key,epoch,mono,topic,b in db.execute('select id,pi_epoch_ns,pi_mono_ns,topic,payload from packets order by id'):
    msg=b.decode('ascii')
    rid=msg.split('|')[int('/out/' in topic)]
    if rid in ids:
        counts[rid][topic,msg]+=1
        w.writerow([key,epoch,mono,topic,msg])
db.close()
totals=Counter()
for row in data:
 meta=row['metadata']
 rid=meta['run']
 cfg=row['config']
 assert cfg['mode']=='real' and not cfg['virtual']
 base=Path('runs')/rid
 assert sum(1 for _ in (base/'states.jsonl').open())==meta['rows']
 sent={}
 seen=set()
 for line in (base/'packets.jsonl').open():
    x=json.loads(line)
    p=x['station']
    if x['status']=='invalid':continue
    pair=(p,x['seq'])
    if x['status']=='sent':
        sent[pair]=x['packet']
        continue
    if x['status']=='missing':continue
    if x['status']=='duplicate':continue
    assert x['packet']==meta['chips'][p]+'|'+sent[pair]
    assert counts[rid]['hai/out/'+p,x['packet']]
    seen.add(pair)
 assert len(sent)==3*meta['rows']
 totals['scheduled']+=len(sent)
 totals['matching_returns']+=len(seen)
 totals['logged_inputs']+=sum(v for (t,b),v in counts[rid].items() if '/in/' in t)
 totals['logged_outputs']+=sum(v for (t,b),v in counts[rid].items() if '/out/' in t)
print(totals)
