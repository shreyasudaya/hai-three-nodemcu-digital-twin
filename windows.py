"""Offline study design. Labels select evaluation slices, never model inputs."""
import csv,itertools,json
from pathlib import Path
from replay import run,Chronos

def main():
    model=Chronos()
    dest=Path('results/windows')
    dest.mkdir(parents=True,exist_ok=True)
    summaries=[]
    for n in (1,2):
        with open(f'.data/hai-23.05/label-test{n}.csv') as f:
            labels=[int(r['label']) for r in csv.DictReader(f)]
        for flag,g in itertools.groupby(range(len(labels)),key=labels.__getitem__):
            if not flag: continue
            idx=list(g)
            start=max(0,idx[0]-64)
            cfg=dict(mode='fake',virtual=True,speed=1,scenario='complete',
                     file=f'hai-test{n}.csv',start=start,count=idx[-1]+1-start)
            out=run(cfg,model)
            row={p.stem:json.loads(p.read_text()) for p in out.glob('*.json')}
            summaries.append(row)
            (dest/'study.json').write_text(json.dumps(summaries,indent=2))
if __name__=='__main__': main()
