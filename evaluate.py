"""Offline only. No imports of this module required for model inference."""
import csv,json,itertools
from pathlib import Path
import numpy as np
from dt_fidelity import ServiceContract,Trajectory,Delivery,nanoseconds,evaluate
from twin import MODELS,TAGS,LIMITS

def service(p,rows,events,queries):
    tag=TAGS[p]
    k=list(TAGS).index(p)
    ref=Trajectory(nanoseconds(queries),{tag:[v[k] for _,v in rows]})
    # No accepted packet means no source value, including for lost samples.
    vals=np.full(len(rows),np.nan)
    for i,v,a in events:
        vals[i]=v
    src=Trajectory(nanoseconds(np.arange(len(rows))),{tag:vals})
    delivery=Delivery(np.array([i for i,v,a in events],dtype=np.int64),
                      nanoseconds([a for i,v,a in events]))
    contract=ServiceContract(tag,{tag:LIMITS[k]},.75,units={tag:['degC','rpm','counts'][k]})
    def difference(r,s,current,previous,held,old):
        return {tag:np.abs(r.values[tag][current]-s.values[tag][held])}
    result=evaluate(physical_reference=ref,source_states=src,delivery=delivery,
                    contract=contract,discrepancy=difference,required_fields=(tag,))
    return {k:(None if isinstance(v,float) and not np.isfinite(v) else v)
            for k,v in vars(result).items() if k!='diagnostics'}

def score(rows,labels,states,queries):
    report={}
    for name in MODELS:
        d=[s['security'][name] for s in states]
        windows=[]
        for flag,g in itertools.groupby(range(len(rows)),key=labels.__getitem__):
            idx=list(g)
            if not flag: continue
            hit=next((i for i in idx if d[i]=='attack'),None)
            windows.append(dict(start=rows[idx[0]][0],end=rows[idx[-1]][0],
                delay_s=None if hit is None else queries[hit]-idx[0],
                no_attack=sum(d[i]=='no attack' for i in idx),
                insufficient=sum(d[i]=='insufficient evidence' for i in idx)))
        errors=np.array([s['absolute_error'][name] for s in states],dtype=float)
        report[name]=dict(windows=windows,missed=sum(w['delay_s'] is None for w in windows),
            false_alarm_samples=sum(not y and a=='attack' for y,a in zip(labels,d)),
            clean_samples=labels.count(0),attack_samples=labels.count(1),
            unjustified_no_attack=sum(w['no_attack'] for w in windows),
            insufficient=d.count('insufficient evidence'),
            mae=[float(np.nanmean(x)) if np.isfinite(x).any() else None for x in errors.T])
    return report

def offline(rows,file,start,states,events,queries,decisions):
    labels=[0]*len(rows)
    if file.name.startswith('hai-test'):
        path=file.with_name(file.name.replace('hai-','label-'))
        with path.open() as f:
            data=list(itertools.islice(csv.DictReader(f),start,start+len(rows)))
        expected=[r[0] for r in rows]
        if file.name=='hai-test2.csv':
            expected=[t[:16].replace(' 0',' ') for t in expected]
        if [r['timestamp'] for r in data]!=expected:
            raise ValueError('label timestamp mismatch')
        labels=[int(r['label']) for r in data]
        if not set(labels)<={0,1}: raise ValueError('labels')
    return dict(detection=score(rows,labels,states,decisions),
                services={p:service(p,rows,events[p],queries) for p in TAGS})
