# C-Town closed-loop feasibility pilot

This is a separate extension to the repository's recorded-data HAI benchmark. The HAI firmware, logs, models and research results were retained. Here, [BATADAL C-Town](https://www.batadal.net/data.html) provides a hydraulic plant model, and WNTR 1.5.0 runs EPANET 2.2 hydraulics with pressure-dependent demand. The pilot asks whether changing a decision after compromised telemetry changes **simulated** tank safety and customer service. It is not a BATADAL attack-trace reproduction and no physical water network is connected.

## Reproduce

From the repository root, use Python 3.13 and run:

```sh
python3.13 -m venv .ctown-venv
.ctown-venv/bin/python -m pip install -r ctown/requirements.txt
.ctown-venv/bin/python -m unittest discover -s ctown -p 'test_*.py' -v
.ctown-venv/bin/python ctown/prototype.py --output ctown/results/pilot1
sha256sum ctown/data/*
```

`ctown/results/pilot1/` contains the complete 24-step CSV trajectories, summary, run manifest, and an intact-control reference. The fixed random seed is 0; this pilot uses no random draws. The simulator time is synthetic, starting at `2026-01-01T00:00:00Z`. `sim_source_s` is the original hydraulic source time and must never be interpreted as PC/Pi wall time. The `*_epoch_ns` fields are actual PC send and receiver wall timestamps; `roundtrip_ms` uses a monotonic clock. Re-running generates fresh wall timestamps but deterministic hydraulic trajectories.

To exercise the existing Pi and three NodeMCUs, use a *local, untracked* PC configuration with the same schema as `pc.local` in the HAI setup:

```sh
.ctown-venv/bin/python ctown/prototype.py --transport boards \
  --config /path/to/pc.local --scenarios clean --policies original \
  --output ctown/results/board-clean
```

The board mode requires the existing broker, gateway service, AP, firmware and MQTT ACLs. It publishes a short `C1|...` ASCII frame to `hai/in/P1`, `P2`, or `P3`. Firmware echoes `<chip>|<frame>` to `hai/out/<station>`; the Pi logs and forwards to `hai/rx/<station>`; the PC checks chip and exact frame. A PU2 command is also echoed by P2 **before** it is applied to the next simulation step. The NodeMCU is a telemetry/control **endpoint emulator**, not a pump actuator. P1 carries T1 level, P2 carries PU2 state and a later command receipt, and P3 carries J269 pressure. All three values originate in one simulator; they are different variables, not three independent field sensors. A P1 missing or bias fault is introduced at the PC after board reply, so it cannot be attributed to board hardware. If an echo deadline is missed the CSV says so; missing P2, P3 or command echo halts the experiment.

## Plant and decision

C-Town has 388 junctions, seven tanks, 11 pumps, four valves, and one reservoir. This pilot focuses on tank T1 (physical model range 0–6.5 m), pump PU2, and pressure J269. The intact INP opens PU2 below T1=1 m and closes it above T1=4.5 m. We remove just those two PU2 rules and implement the same hysteresis externally at **one-hour** decision intervals. All other network controls remain in EPANET. Thus `original` means hourly externalized original hysteresis without a security response; `intact_reference.json` reports the unmodified INP's automatic control. They are not numerically identical. The model is rerun from the same initial state with each chosen command in the recorded history, then advanced to the next report hour. This is a causal closed-loop counterfactual, albeit implemented by replaying the short horizon rather than carrying EPANET state in memory.

Study operating band: T1 from 1.0 to 6.3 m. This is a researcher-selected warning band using the INP's PU2-open and PU1-close thresholds, distinct from the model's absolute 0–6.5 m bounds. Physical harm is the summed positive distance beyond that band at each hourly endpoint, in m·h, plus the reported minimum and maximum level. Customer service is pressure-dependent unmet demand across all 388 junctions in m³, approximated from hourly expected minus delivered demand times 3600 seconds. This is distinct from tank harm. PU2 commanded-on hours and switches proxy intervention/energy cost; they are not measured electrical energy. A policy that indiscriminately closes pumps can incur high unmet demand even if it avoids a tank overflow. Values between hourly samples and water quality are not evaluated.

The runtime monitor sees the received T1 value and its own history, not `true_T1_m`, true pressure or future demand. It alarms on missing T1 or a change over 0.6 m/hour. Bias alarms latch through the fault window. Three policies use the same initial model and scenario: `original` applies the external hysteresis to the value received; `fixed_on_alarm` forces PU2 on while alarmed; `substitute` estimates T1 from the last trusted reading minus 0.15 m per hour and applies hysteresis. The last two are simple conventional responses, not novel estimators. Their chosen actions happen to coincide in the current bias pilot. `original` retains its prior command during missing T1, which is the specified no-security-response behavior.

Scenarios are bounded to a 24-hour horizon: clean; +3 m P1/T1 bias during hours 10–20; P1 value withheld during hours 10–14; and a benign +20% network demand during hours 10–14. Demand patterns, initial states and other controls match across policies. Bias and missing delivery are PC-side post-reply faults in board mode. A one-second deadline applies separately to every board telemetry echo and PU2 command echo; `decision_step_ms` records the complete simulation/relay/decision step. No fault is claimed for the real NodeMCUs from these synthetic scenarios.

See [report.md](report.md) for measured results, limits and related work. See [SOURCES.md](SOURCES.md) for provenance, licenses and hashes.
