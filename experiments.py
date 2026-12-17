from replay import run,Chronos
from pathlib import Path
import json
model=Chronos()
for case in ['clean','complete','delay','drop','reorder','duplicate']:
    clean=case=='clean'
    cfg=dict(mode='fake',virtual=True,speed=1,scenario='complete' if clean else case,
             file='hai-train1.csv' if clean else 'hai-test1.csv',
             start=0 if clean else 1400,count=500)
    out=run(cfg,model)
    dest=Path('results')/case
    dest.mkdir(parents=True,exist_ok=True)
    for f in out.glob('*.json'): (dest/f.name).write_bytes(f.read_bytes())
