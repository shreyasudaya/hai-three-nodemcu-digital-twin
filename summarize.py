import json,csv,statistics
from pathlib import Path
data=json.loads(Path('results/windows/study.json').read_text())
with open('results/by-window.csv','w') as f:
    writer=csv.writer(f)
    writer.writerow(['file','start','end','model','delay_s_or_missed','unjustified_no_attack','insufficient','false_alarm_samples_in_context','run'])
    for name in ['chronos','persistence']:
        delays=[]
        false=ins=no=att=clean=0
        for row in data:
            r=row['report']['detection'][name]
            w,=r['windows']
            d=w['delay_s']
            if d is not None: delays.append(d)
            writer.writerow([row['config']['file'],w['start'],w['end'],name,d if d is not None else 'missed',w['no_attack'],w['insufficient'],r['false_alarm_samples'],row['metadata']['run']])
            false+=r['false_alarm_samples']
            ins+=r['insufficient']
            no+=r['unjustified_no_attack']
            att+=r['attack_samples']
            clean+=r['clean_samples']
        print(name,len(data),len(delays),len(data)-len(delays),statistics.median(delays) if delays else None,false,clean,no,att,ins)
