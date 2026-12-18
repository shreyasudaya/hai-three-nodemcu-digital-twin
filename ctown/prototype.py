"""Small C-Town closed-loop pilot. Generated faults are not BATADAL traces."""
import argparse
import csv
import hashlib
import json
import queue
import sys
import tempfile
import time
import warnings
from pathlib import Path

import wntr
from wntr.network import LinkStatus
from wntr.network.controls import Control, ControlAction, SimTimeCondition

HERE = Path(__file__).resolve().parent
MODEL = HERE / 'data/CTOWN.INP'
HOURS = 24
START = '2026-01-01T00:00:00Z'  # synthetic simulation clock
POLICIES = ('original', 'fixed_on_alarm', 'substitute')
SCENARIOS = ('clean', 'bias', 'missing', 'disturbance')


class BoardBridge:
    """PC -> broker -> board echo -> Pi gateway -> broker -> PC."""
    def __init__(self, config):
        import paho.mqtt.client as mqtt
        cfg = json.loads(Path(config).read_text())
        self.chips = cfg['chips']
        self.mqtt = mqtt
        self.q = queue.Queue()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id='ctown-pilot-pc')
        self.client.username_pw_set('pc', cfg['password'])
        def connected(c, _u, _f, reason, _p):
            if reason.is_failure:
                raise ConnectionError(f'MQTT connection: {reason}')
            c.subscribe('hai/rx/+')
        def received(_c, _u, m):
            if not m.retain:
                self.q.put((time.time_ns(), time.monotonic_ns(),
                            m.topic.rsplit('/', 1)[-1], m.payload.decode('ascii')))
        self.client.on_connect = connected
        self.client.on_message = received
        self.client.connect(cfg['host'], cfg.get('port', 1883), 30)
        self.client.loop_start()
        time.sleep(.2)

    def exchange(self, board, frame, deadline_s=1.0):
        assert len(frame.encode('ascii')) <= 160
        sent_epoch = time.time_ns()
        start = time.monotonic_ns()
        rc = self.client.publish(f'hai/in/{board}', frame).rc
        if rc != self.mqtt.MQTT_ERR_SUCCESS:
            raise ConnectionError(f'MQTT publish failed: {rc}')
        while (time.monotonic_ns() - start) < deadline_s * 1e9:
            try:
                epoch, mono, station, payload = self.q.get(timeout=.05)
            except queue.Empty:
                continue
            if station == board and payload == f'{self.chips[board]}|{frame}':
                return {'send_epoch_ns': sent_epoch, 'receiver_epoch_ns': epoch,
                        'roundtrip_ms': (mono - start) / 1e6, 'deadline_missed': 0}
        return {'send_epoch_ns': sent_epoch, 'receiver_epoch_ns': None,
                'roundtrip_ms': None, 'deadline_missed': 1}

    def close(self):
        self.client.disconnect()
        self.client.loop_stop()


def model(disturbance=False, commands=(), external=True):
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Not all curves were used')
        w = wntr.network.WaterNetworkModel(str(MODEL))
    w.options.time.duration = HOURS * 3600
    w.options.time.hydraulic_timestep = 3600
    w.options.time.report_timestep = 3600
    w.options.hydraulic.demand_model = 'PDD'
    w.options.hydraulic.minimum_pressure = 0
    w.options.hydraulic.required_pressure = 20
    if disturbance:
        # +20% demand at hours 10-14, applied identically in every policy.
        for _, pat in w.patterns():
            pat.multipliers = [v * (1.2 if 10 <= i % 24 < 15 else 1)
                               for i, v in enumerate(pat.multipliers)]
    if external:
        for name in ('control 3', 'control 4'):
            w.remove_control(name)
        for hour, opened in commands:
            action = ControlAction(w.get_link('PU2'), 'status',
                                   LinkStatus.Open if opened else LinkStatus.Closed)
            cond = SimTimeCondition(w, '>=', hour * 3600, repeat=False)
            w.add_control(f'external_PU2_{hour}', Control(cond, action))
    return w


def run_hydraulics(commands, disturbance=False):
    w = model(disturbance, commands)
    with tempfile.TemporaryDirectory(prefix='ctown-') as tmp:
        r = wntr.sim.EpanetSimulator(w).run_sim(file_prefix=str(Path(tmp) / 'run'))
    return w, r


def sample(r, h):
    t = h * 3600
    return {'T1_m': float(r.node['pressure'].loc[t, 'T1']),
            'PU2_on': int(r.link['status'].loc[t, 'PU2'] == 1),
            'J269_m': float(r.node['pressure'].loc[t, 'J269'])}


def observed_level(scenario, h, true_level):
    if scenario == 'bias' and 10 <= h < 21:
        return true_level + 3.0
    if scenario == 'missing' and 10 <= h < 15:
        return None
    return true_level


def detect(current, last, h, scenario):
    if current is None:
        return True, 'missing'
    if last is not None and abs(current - last) > 0.6:
        return True, 'rate'
    return False, ''


def command(policy, level, alarm, substitute, previous):
    if policy == 'fixed_on_alarm' and alarm:
        return True
    if policy == 'substitute' and alarm:
        level = substitute
    if level is None:
        return previous
    if level < 1.0:
        return True
    if level > 4.5:
        return False
    return previous


def episode(policy, scenario, out, bridge=None):
    disturbance = scenario == 'disturbance'
    commands = []
    previous = True
    last_observed = None
    trusted = None
    trusted_hour = None
    latched = False
    rows = []
    first_alarm = None
    for h in range(HOURS):
        step_start = time.monotonic_ns()
        w, r = run_hydraulics(commands, disturbance)
        state = sample(r, h)
        value = observed_level(scenario, h, state['T1_m'])
        event = {}
        for board, name, datum in [('P1', 'T1', state['T1_m']),
                                   ('P2', 'PU2', state['PU2_on']),
                                   ('P3', 'J269', state['J269_m'])]:
            frame = f'C1|{scenario}|{policy}|{h}|{h * 3600}|{name}|{datum:.5f}'
            timing = bridge.exchange(board, frame) if bridge else {
                'send_epoch_ns': time.time_ns(),
                'receiver_epoch_ns': time.time_ns(),
                'roundtrip_ms': 0.0, 'deadline_missed': 0}
            event[board] = timing
        if event['P2']['deadline_missed'] or event['P3']['deadline_missed']:
            raise TimeoutError(f'P2/P3 telemetry echo missed at hour {h}')
        # Scenario faults occur after board replies. Missing P1 is withheld here.
        if event['P1']['deadline_missed']:
            value = None
        alarm, reason = detect(value, last_observed, h, scenario)
        if scenario == 'bias' and h >= 10 and h < 21 and latched:
            alarm, reason = True, 'latched_rate'
        if alarm:
            latched = True
            if first_alarm is None:
                first_alarm = h
        else:
            trusted, trusted_hour = value, h
        if value is not None:
            last_observed = value
        fallback = None if trusted is None else trusted - 0.15 * (h - trusted_hour)
        chosen = command(policy, value, alarm, fallback, previous)
        cmd_frame = f'C1|{scenario}|{policy}|{h}|{h * 3600}|CMD_PU2|{int(chosen)}'
        ack = bridge.exchange('P2', cmd_frame) if bridge else {
            'send_epoch_ns': time.time_ns(), 'receiver_epoch_ns': time.time_ns(),
            'roundtrip_ms': 0.0, 'deadline_missed': 0}
        if ack['deadline_missed']:
            raise TimeoutError(f'PU2 command echo missed at hour {h}; simulation halted')
        step_ms = (time.monotonic_ns() - step_start) / 1e6
        commands.append((h, chosen))
        previous = chosen
        rows.append({'hour': h, 'sim_source_s': h * 3600,
                     'P1_send_epoch_ns': event['P1']['send_epoch_ns'],
                     'P1_receiver_epoch_ns': event['P1']['receiver_epoch_ns'],
                     'P1_roundtrip_ms': event['P1']['roundtrip_ms'],
                     'P1_deadline_missed': event['P1']['deadline_missed'],
                     'P2_receiver_epoch_ns': event['P2']['receiver_epoch_ns'],
                     'P2_roundtrip_ms': event['P2']['roundtrip_ms'],
                     'P2_deadline_missed': event['P2']['deadline_missed'],
                     'P3_receiver_epoch_ns': event['P3']['receiver_epoch_ns'],
                     'P3_roundtrip_ms': event['P3']['roundtrip_ms'],
                     'P3_deadline_missed': event['P3']['deadline_missed'],
                     'command_ack_epoch_ns': ack['receiver_epoch_ns'],
                     'command_roundtrip_ms': ack['roundtrip_ms'],
                     'decision_step_ms': step_ms,
                     'true_T1_m': state['T1_m'],
                     'received_T1_m': value, 'true_PU2_on': state['PU2_on'],
                     'true_J269_m': state['J269_m'], 'alarm': int(alarm),
                     'alarm_reason': reason, 'command_PU2_on': int(chosen)})
    w, r = run_hydraulics(commands, disturbance)
    expected = wntr.metrics.expected_demand(w, start_time=0, end_time=HOURS * 3600,
                                             timestep=3600)
    delivered = r.node['demand'][w.junction_name_list]
    unmet = (expected - delivered).clip(lower=0).sum(axis=1)
    demand = expected.sum(axis=1)
    level = r.node['pressure']['T1']
    pu2 = r.link['status']['PU2']
    for h, row in enumerate(rows):
        row['post_T1_m'] = float(level.loc[(h + 1) * 3600])
        row['post_J269_m'] = float(r.node['pressure'].loc[(h + 1) * 3600, 'J269'])
        row['unmet_m3_interval'] = float(unmet.loc[h * 3600] * 3600)
        row['expected_m3_interval'] = float(demand.loc[h * 3600] * 3600)
        row['T1_below_1_m'] = max(0.0, 1 - row['post_T1_m'])
        row['T1_above_6_3_m'] = max(0.0, row['post_T1_m'] - 6.3)
        row['actual_PU2_on'] = int(pu2.loc[(h + 1) * 3600] == 1)
    out.mkdir(parents=True, exist_ok=True)
    with (out / f'{scenario}_{policy}.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    return {'scenario': scenario, 'policy': policy,
            'min_T1_m': min(float(x) for x in level),
            'max_T1_m': max(float(x) for x in level),
            'T1_limit_violation_m_hours': sum(row['T1_below_1_m'] + row['T1_above_6_3_m'] for row in rows),
            'unmet_demand_m3': sum(row['unmet_m3_interval'] for row in rows),
            'expected_demand_m3': sum(row['expected_m3_interval'] for row in rows),
            'PU2_commanded_on_hours': sum(row['command_PU2_on'] for row in rows),
            'PU2_switches': sum(rows[i]['command_PU2_on'] != rows[i-1]['command_PU2_on'] for i in range(1, HOURS)),
            'first_alarm_hour': first_alarm,
            'detection_delay_h': (None if scenario not in ('bias', 'missing') or first_alarm is None
                                  else first_alarm - 10),
            'telemetry_deadline_misses': sum(row['P1_deadline_missed'] for row in rows),
            'max_P1_roundtrip_ms': max((row['P1_roundtrip_ms'] or 0) for row in rows),
            'max_command_roundtrip_ms': max(row['command_roundtrip_ms'] for row in rows),
            'max_decision_step_ms': max(row['decision_step_ms'] for row in rows)}


def intact_reference(out):
    w = model(external=False)
    with tempfile.TemporaryDirectory(prefix='ctown-') as tmp:
        r = wntr.sim.EpanetSimulator(w).run_sim(file_prefix=str(Path(tmp) / 'run'))
    expected = wntr.metrics.expected_demand(w, start_time=0, end_time=HOURS * 3600,
                                             timestep=3600)
    unmet = (expected - r.node['demand'][w.junction_name_list]).clip(lower=0)
    result = {'reference': 'C-Town controls intact, no external PU2 commands',
              'min_T1_m': float(r.node['pressure']['T1'].min()),
              'max_T1_m': float(r.node['pressure']['T1'].max()),
              'unmet_demand_m3': float(unmet.iloc[:-1].sum().sum() * 3600),
              'PU2_on_report_hours': int((r.link['status']['PU2'].iloc[:-1] == 1).sum())}
    (out / 'intact_reference.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--output', type=Path, default=HERE / 'results/pilot1')
    ap.add_argument('--transport', choices=('software', 'boards'), default='software')
    ap.add_argument('--config', type=Path, help='PC MQTT config for board mode')
    ap.add_argument('--scenarios', nargs='+', choices=SCENARIOS, default=SCENARIOS)
    ap.add_argument('--policies', nargs='+', choices=POLICIES, default=POLICIES)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.transport == 'boards' and not args.config:
        ap.error('--config is required in board mode')
    intact_reference(args.output)
    bridge = BoardBridge(args.config) if args.transport == 'boards' else None
    try:
        summary = [episode(p, s, args.output, bridge)
                   for s in args.scenarios for p in args.policies]
    finally:
        if bridge:
            bridge.close()
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    outputs = sorted(args.output.glob('*.csv')) + [args.output / 'summary.json',
                                                    args.output / 'intact_reference.json']
    (args.output / 'manifest.json').write_text(json.dumps({
        'model_sha256': hashlib.sha256(MODEL.read_bytes()).hexdigest(),
        'wntr': wntr.__version__, 'python': sys.version, 'hours': HOURS,
        'seed': 0, 'start': START, 'transport': args.transport,
        'board_chip_ids': bridge.chips if bridge else None,
        'echo_deadline_s': 1.0,
        'selected_scenarios': args.scenarios, 'selected_policies': args.policies,
        'demand_model': 'PDD', 'minimum_pressure_m': 0,
        'required_pressure_m': 20, 'step_s': 3600,
        'result_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in outputs},
        'scenario_definitions': {'bias': '+3 m T1 at hours 10-20',
                                 'missing': 'T1 unavailable at hours 10-14',
                                 'disturbance': '+20% demand at hours 10-14'}}, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
