"""Live hardware experiments using the same slices as the offline study."""
import sys,json,statistics,csv
from pathlib import Path
from replay import Chronos,run
from twin import TAGS,MODELS
import numpy as np

def execute(speed):
    model=Chronos()
    model([[1.0]*32]*3)
    dest=Path('results/pi')
    dest.mkdir(exist_ok=True)
    def case(cfg,name):
        cfg.update(mode='real',speed=speed,virtual=False)
        out=run(cfg,model)
        row={p.stem:json.loads(p.read_text()) for p in out.glob('*.json')}
        row['case']=name
        row['broker']='Raspberry Pi 5'
        row['latency_ms']={}
        sends={}
        arrivals={p:[] for p in TAGS}
        with (out/'packets.jsonl').open() as f:
            for line in f:
                x=json.loads(line)
                if 'seq' not in x: continue
                key=x['station'],x['seq']
                if x['status']=='sent': sends[key]=x['sent']
                elif x['status'] in ('accepted','out_of_order','injected_drop'):
                    arrivals[key[0]].append((x['arrival']-sends[key])*1000/speed)
        for p,d in arrivals.items():
            if not d: raise RuntimeError('No hardware response from '+p)
            row['latency_ms'][p]=dict(n=len(d),median=statistics.median(d),p95=float(np.percentile(d,95)))
        rows.append(row)
        (dest/'study.json').write_text(json.dumps(rows,indent=2))
    rows=json.loads((dest/'study.json').read_text()) if (dest/'study.json').exists() else []
    completed=len(rows)
    index=0
    for name in ['clean','complete','delay','drop','reorder','duplicate']:
        if index>=completed: case(json.loads(Path('results',name,'config.json').read_text()),name)
        index+=1
    for r in json.loads(Path('results/windows/study.json').read_text()):
        if index>=completed: case(r['config'],'window')
        index+=1

if __name__=='__main__': execute(float(sys.argv[1]))
