"""Check the published Pi CSV snapshot against saved real-board packet traces."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
study = json.loads((ROOT / 'results/pi/study.json').read_text())
ids = {r['metadata']['run'] for r in study}
assert len(study) == len(ids) == 58
pi = defaultdict(Counter)
with (ROOT / 'results/pi/gateway.csv').open() as f:
    for row in csv.DictReader(f):
        topic, msg = row['topic'], row['payload']
        rid = msg.split('|')[int('/out/' in topic)]
        if rid in ids:
            pi[rid][topic, msg] += 1

counts = Counter()
for r in study:
    rid = r['metadata']['run']
    path = ROOT / 'runs' / rid
    states = sum(1 for _ in (path / 'states.jsonl').open())
    assert states == r['metadata']['rows']
    counts['state_rows'] += states
    sent = {}
    returned = set()
    for line in (path / 'packets.jsonl').open():
        event = json.loads(line)
        status = event['status']
        if status == 'sent':
            sent[event['station'], event['seq']] = event['packet']
        elif status in ('accepted', 'out_of_order', 'injected_drop'):
            key = event['station'], event['seq']
            expected = r['metadata']['chips'][key[0]] + '|' + sent[key]
            assert event['packet'] == expected
            assert pi[rid]['hai/out/' + key[0], expected] == 1
            returned.add(key)
    assert len(sent) == states * 3
    assert len(returned) == len(sent)
    for (station, seq), payload in sent.items():
        assert pi[rid]['hai/in/' + station, payload] == 1
        assert pi[rid]['hai/out/' + station, r['metadata']['chips'][station] + '|' + payload] == 1
    counts['scheduled'] += len(sent)
    counts['matching_returns'] += len(returned)
    counts['pi_inputs'] += sum(n for (topic, _), n in pi[rid].items() if '/in/' in topic)
    counts['pi_outputs'] += sum(n for (topic, _), n in pi[rid].items() if '/out/' in topic)

result = {'runs': len(study), **dict(counts)}
assert (counts['scheduled'], counts['matching_returns'], counts['pi_inputs'], counts['pi_outputs']) == (53136,) * 4
out = ROOT / 'research/results/audit.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(result, indent=2) + '\n')
print(result)
