import json,csv,statistics,sys
from pathlib import Path
from twin import TAGS,MODELS
dest=Path(sys.argv[1] if len(sys.argv)>1 else 'results/ubuntu')
data=json.loads((dest/'study.json').read_text())
windows=data[6:]
with (dest/'decisions.csv').open('w') as f:
 w=csv.writer(f)
 w.writerow('case file start model delay_recorded_s missed false_alarm_samples clean_samples unjustified_no_attack attack_samples insufficient_all insufficient_attack run'.split())
 for r in data:
    for m,d in r['report']['detection'].items():
        win=next(iter(d['windows']),{})
        w.writerow([r['case'],r['config']['file'],win.get('start'),m,win.get('delay_s'),d['missed'],d['false_alarm_samples'],d['clean_samples'],d['unjustified_no_attack'],d['attack_samples'],d['insufficient'],win.get('insufficient'),r['metadata']['run']])
with (dest/'services.csv').open('w') as f:
 w=csv.writer(f)
 w.writerow('case run service physical fresh joint observable median_ms p95_ms returned'.split())
 for r in data:
    for p,s in r['report']['services'].items():
        d=r['latency_ms'][p]
        w.writerow([r['case'],r['metadata']['run'],p,s['physical_satisfaction'],s['freshness_satisfaction'],s['joint_satisfaction'],s['observability'],d['median'],d['p95'],d['n']])
for r in data[:6]:
 print(r['case'],r['report']['packets'],[d['insufficient'] for d in r['report']['detection'].values()])
if windows:
 for m in MODELS:
    scores=[r['report']['detection'][m] for r in windows]
    delay=[d['windows'][0]['delay_s'] for d in scores if not d['missed']]
    print(m,len(scores),len(delay),statistics.median(delay) if delay else None,{k:sum(d[k] for d in scores) for k in ['missed','false_alarm_samples','clean_samples','unjustified_no_attack','attack_samples','insufficient']},sum(d['windows'][0]['insufficient'] for d in scores))
 for p in TAGS:
    scores=[r['report']['services'][p] for r in windows]
    print(p,[sum(d[k]*d['observable_samples'] for d in scores)/sum(d['observable_samples'] for d in scores) for k in ['physical_satisfaction','freshness_satisfaction','joint_satisfaction']],sum(d['observable_samples'] for d in scores)/sum(d['eligible_samples'] for d in scores))
