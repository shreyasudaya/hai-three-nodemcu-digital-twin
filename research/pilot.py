"""Read-only pilots on saved Pi traces and original HAI files; no model training."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / '.data/hai-23.05'
STUDY = json.loads((ROOT / 'results/pi/study.json').read_text())
OUT = ROOT / 'research/results'
OUT.mkdir(parents=True, exist_ok=True)
TAGS = ('P1_TIT01', 'P2_SIT01', 'P3_LIT01')


def numeric(name, max_rows=None):
    path = DATA / name
    with path.open() as f:
        header = next(csv.reader(f))
    x = np.loadtxt(path, delimiter=',', skiprows=1,
                   usecols=range(1, len(header)), max_rows=max_rows)
    if not np.isfinite(x).all():
        raise ValueError(f'nonfinite values in {name}')
    return header[1:], x


def labels(name):
    with (DATA / name.replace('hai-', 'label-')).open() as f:
        return np.fromiter((int(r['label']) for r in csv.DictReader(f)), dtype=np.int8)


def counts(decisions, truth):
    pos = truth == 1
    clean = ~pos
    return dict(attack=int(np.sum((decisions == 'attack') & pos)),
                no_attack=int(np.sum((decisions == 'no attack') & pos)),
                insufficient=int(np.sum((decisions == 'insufficient evidence') & pos)),
                false_alarm=int(np.sum((decisions == 'attack') & clean)),
                clean=int(clean.sum()), attack_samples=int(pos.sum()))


def make_scores(x, columns, scales, subset):
    ix = [columns.index(t) for t in subset]
    delta = np.abs(np.diff(x[:, ix], axis=0))
    return np.max(delta / scales[ix], axis=1)


def main():
    # Train1 first 20,000 rows fixes feature scales; its following 20,000
    # clean rows calibrate a 1% single-sample alarm threshold. Train2 first
    # 20,000 rows is an untouched clean check. All are HAI training files.
    columns, train = numeric('hai-train1.csv', 40000)
    other_columns, check = numeric('hai-train2.csv', 20000)
    assert columns == other_columns
    raw_scale = np.quantile(np.abs(np.diff(train[:20000], axis=0)), .99, axis=0)
    value_floor = np.maximum(1e-9, 1e-6 * np.max(np.abs(train[:20000]), axis=0))
    scales = np.maximum(raw_scale, value_floor)
    subsets = {'three_tags': TAGS, 'all_86_offline': tuple(columns)}
    thresholds = {}
    clean_checks = {}
    for name, subset in subsets.items():
        calibration = make_scores(train[19999:], columns, scales, subset)
        threshold = float(np.quantile(calibration, .99))
        thresholds[name] = threshold
        held = make_scores(check, columns, scales, subset)
        clean_checks[name] = dict(alarms=int(np.sum(held > threshold)),
                                  samples=len(held), rate=float(np.mean(held > threshold)))

    test = {}
    test_labels = {}
    for name in ('hai-test1.csv', 'hai-test2.csv'):
        test_columns, x = numeric(name)
        assert columns == test_columns
        y = labels(name)
        assert len(y) == len(x)
        test[name], test_labels[name] = x, y

    window_rows = []
    aggregate = {s: dict(hits=0, attack_alarms=0, attack_samples=0,
                         clean_alarms=0, clean_samples=0) for s in subsets}
    for entry in STUDY[6:]:
        cfg = entry['config']
        name, start, n = cfg['file'], cfg['start'], cfg['count']
        x = test[name][start:start+n]
        y = test_labels[name][start:start+n]
        assert len(x) == n and np.any(y) and np.all(np.diff(np.flatnonzero(y)) == 1)
        item = dict(file=name, start=entry['report']['detection']['chronos']['windows'][0]['start'],
                    run=entry['metadata']['run'], attack_samples=int(y.sum()),
                    prefix_samples=int((y == 0).sum()))
        for method, subset in subsets.items():
            scores = make_scores(x, columns, scales, subset)
            # First row has no predecessor in this independently reset slice.
            alarms = np.r_[False, scores > thresholds[method]]
            attack_alarms = int(np.sum(alarms & (y == 1)))
            clean_alarms = int(np.sum(alarms & (y == 0)))
            hit = attack_alarms > 0
            item[method] = dict(hit=hit, attack_alarms=attack_alarms,
                                clean_alarms=clean_alarms)
            a = aggregate[method]
            a['hits'] += int(hit)
            a['attack_alarms'] += attack_alarms
            a['attack_samples'] += int(y.sum())
            a['clean_alarms'] += clean_alarms
            a['clean_samples'] += int((y == 0).sum())
        # Evidence of selected-tag activity is an alarm proxy, not an attack-target label.
        selected_ix = [columns.index(t) for t in TAGS]
        item['selected_tag_alarms'] = {}
        for tag, j in zip(TAGS, selected_ix):
            per_tag = np.r_[False, np.abs(np.diff(x[:, j])) / scales[j] > thresholds['three_tags']]
            item['selected_tag_alarms'][tag] = int(np.sum(per_tag & (y == 1)))
        # Existing Pi receiver decisions at their actual recorded deadlines.
        states = [json.loads(line) for line in (ROOT / 'runs' / item['run'] / 'states.jsonl').open()]
        assert len(states) == n
        item['pi'] = {}
        for method in ('chronos', 'persistence'):
            d = np.array([s['security'][method] for s in states])
            c = counts(d, y)
            c['hit'] = c['attack'] > 0
            for horizon in (10, 30, 60):
                idx = np.flatnonzero(y)[:horizon]
                c[f'hit_{horizon}s'] = bool(np.any(d[idx] == 'attack'))
            item['pi'][method] = c
        services = entry['report']['services']
        item['telemetry_qualified'] = all(
            (services[p]['physical_satisfaction'] or 0) >= .99
            and (services[p]['freshness_satisfaction'] or 0) >= .95
            and services[p]['observability'] >= .95 for p in ('P1','P2','P3'))
        window_rows.append(item)

    pi = {}
    for method in ('chronos', 'persistence'):
        cs = [w['pi'][method] for w in window_rows]
        pi[method] = {k: sum(c[k] for c in cs) for k in
                      ('attack', 'no_attack', 'insufficient', 'false_alarm', 'clean', 'attack_samples')}
        pi[method].update({k: sum(int(c[k]) for c in cs) for k in
                           ('hit', 'hit_10s', 'hit_30s', 'hit_60s')})
        pi[method]['missed_despite_telemetry_qualified'] = sum(
            w['telemetry_qualified'] and not w['pi'][method]['hit'] for w in window_rows)

    faults = []
    for entry in STUDY[:6]:
        cfg = entry['config']
        name, start, n = cfg['file'], cfg['start'], cfg['count']
        y = test_labels[name][start:start+n] if name.startswith('hai-test') else np.zeros(n, dtype=np.int8)
        states = [json.loads(line) for line in
                  (ROOT / 'runs' / entry['metadata']['run'] / 'states.jsonl').open()]
        assert len(states) == n
        faults.append(dict(case=entry['case'], packets=entry['report']['packets'],
                           services=entry['report']['services'],
                           methods={m: counts(np.array([s['security'][m] for s in states]), y)
                                    for m in ('chronos', 'persistence')}))

    source_paths = [Path(__file__), ROOT / 'results/pi/study.json',
                    *(DATA / name for name in ('hai-train1.csv','hai-train2.csv',
                    'hai-test1.csv','hai-test2.csv','label-test1.csv','label-test2.csv'))]
    source_sha256 = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in source_paths if path != Path(__file__)}
    source_sha256['research/pilot.py'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    output = dict(source_sha256=source_sha256, protocol=dict(scale_rows='train1[0:20000]',
        calibration_rows='train1[20000:40000]', clean_check='train2[0:20000]',
        test='52 independently saved Pi windows, each with up to 64 clean prefix rows',
        threshold_quantile=.99, score='max_j |x_j(t)-x_j(t-1)| / scale_j',
        scale='max(train1 first-20k 99th percentile absolute difference, 1e-6 max absolute value, 1e-9)',
        deadline='Pi decisions at saved ~0.5 recorded-second queries; projection pilot uses ideal dataset timing',
        seed='none; deterministic'),
        thresholds=thresholds, clean_checks=clean_checks,
        projection=aggregate, pi_decisions=pi, faults=faults, windows=window_rows)
    (OUT / 'pilot.json').write_text(json.dumps(output, indent=2) + '\n')
    with (OUT / 'windows.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(['file','start','attack_samples','prefix_samples','P1_tag_alarms','P2_tag_alarms','P3_tag_alarms',
                         'three_hit','three_attack_alarms','three_clean_alarms',
                         'all86_hit','all86_attack_alarms','all86_clean_alarms',
                         'chronos_hit','chronos_hit_30s','chronos_attack','chronos_no_attack',
                         'persistence_hit','persistence_attack','telemetry_qualified','run'])
        for w in window_rows:
            writer.writerow([w['file'],w['start'],w['attack_samples'],w['prefix_samples'],
                *[w['selected_tag_alarms'][t] for t in TAGS],
                int(w['three_tags']['hit']),w['three_tags']['attack_alarms'],w['three_tags']['clean_alarms'],
                int(w['all_86_offline']['hit']),w['all_86_offline']['attack_alarms'],w['all_86_offline']['clean_alarms'],
                int(w['pi']['chronos']['hit']),int(w['pi']['chronos']['hit_30s']),
                w['pi']['chronos']['attack'],w['pi']['chronos']['no_attack'],
                int(w['pi']['persistence']['hit']),w['pi']['persistence']['attack'],
                int(w['telemetry_qualified']),w['run']])
    print(json.dumps({k:output[k] for k in ('thresholds','clean_checks','projection','pi_decisions')}, indent=2))
    print('wrote', OUT / 'pilot.json', OUT / 'windows.csv')


if __name__ == '__main__':
    main()
