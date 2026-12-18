# C-Town closed-loop pilot: what was demonstrated

Run date: 2026-12-18. Source, environment and run commands are in [README.md](README.md) and [SOURCES.md](SOURCES.md). Raw, per-hour trajectories and exact run manifests are in `results/pilot1/`; files under `results/board-pilot/` record the relay run. All physical outcomes below come from the **software hydraulics**. A board round trip supplies real communication timing, not a physical tank or pump.

## Normal-operation check

WNTR 1.5.0 loads the official C-Town INP and runs the EPANET 2.2 engine. The intact model has 388 junctions, seven tanks, one reservoir, 11 pumps and four valves. In the first 24 hours, with pressure-dependent demand (0 m minimum and 20 m required pressure), the intact model's T1 level spans **1.413–4.478 m**, PU2 is on at 17 hourly report points, and estimated unmet demand is **26.16 m³** out of roughly 14,710 m³ requested. The source INP's 7-day simulation settings and hourly historical CSV were not forced to match this 24-hour PDD pilot. These numbers are a plausible model smoke check, **not** validation against BATADAL historical SCADA trajectories. WNTR emitted its harmless warning that some unused curves have unspecified types.

The hourly externalized PU2 rule produces a clean T1 span of **1.581–4.677 m**, **26.41 m³** unmet demand and 17 PU2-on hours. Its difference from the intact model is expected because the original two level rules act inside EPANET while the external supervisor changes PU2 at report-hour boundaries. The clean externalized run is the matched no-security-response baseline for every scenario below.

## Software pilot results

Each entry starts from the same INP initial state. The disturbance pattern is matched among the three policies. Tank violation is the sum of hourly endpoint excursions below 1 m or above 6.3 m, in m·h. Service loss is estimated unmet demand over the 24 hourly intervals, in m³. PU2-on hours are an intervention-cost proxy. These are separate objectives.

| Scenario | Policy | T1 minimum (m) | T1 band violation (m·h) | Unmet demand (m³) | PU2 on (h) | First alarm (h) |
|---|---|---:|---:|---:|---:|---:|
| Clean | Original externalized | 1.58 | 0 | 26.41 | 17 | — |
| Clean | Fixed on alarm | 1.58 | 0 | 26.41 | 17 | — |
| Clean | Feedback substitution | 1.58 | 0 | 26.41 | 17 | — |
| +3 m T1 bias, h10–20 | Original externalized | 0.00 | 5.43 | 28.52 | 13 | 10* |
| +3 m T1 bias, h10–20 | Fixed on alarm | 2.62 | 0 | 25.40 | 24 | 10 |
| +3 m T1 bias, h10–20 | Feedback substitution | 2.62 | 0 | 25.40 | 24 | 10 |
| T1 withheld, h10–14 | Original externalized | 1.58 | 0 | 26.41 | 17 | 10* |
| T1 withheld, h10–14 | Fixed on alarm | 1.58 | 0 | 26.41 | 17 | 10 |
| T1 withheld, h10–14 | Feedback substitution | 1.58 | 0 | 26.41 | 17 | 10 |
| +20% demand, h10–14 | Original externalized | 2.62 | 0 | 28.65 | 24 | — |
| +20% demand, h10–14 | Fixed on alarm | 2.62 | 0 | 28.65 | 24 | — |
| +20% demand, h10–14 | Feedback substitution | 2.62 | 0 | 28.65 | 24 | — |

\* The same monitor can flag the fault for comparison, but the `original` policy ignores it. Its `first_alarm_hour` field is a computed diagnostic, not a security response.

The abrupt bias produces an immediate 0.6 m/h rate alarm; the uncompensated decision closes PU2 early and T1 reaches the model's absolute 0 m minimum at hour 20. Fixed on alarm and substitution avoid the chosen band violation and reduce unmet demand by about **3.12 m³** against the attacked original policy, while commanding PU2 on **11 more hours**. That is a result for this one generated bias and selected model settings, not a general mitigation claim. The two response policies choose exactly the same PU2 actions here, so the pilot cannot rank them. Clean runs show **zero incremental PU2-on hours or switches** for either response; the demand disturbance also yields no alarm. The missing-delivery window did not change the pump decision in this state, so it is a communications/detection check, not evidence of averted physical damage.

The complete CSVs show source simulation seconds, PC wall-clock send and arrival times, true T1 and J269, received T1, alarm, command, post-decision state, unmet demand, and each board/command round trip. True state is written by the offline evaluator and is not passed into `detect()` or `command()`. The simulator is replayed to the current hour with previously chosen commands, then the newly echoed decision is inserted before advancing. This preserves the causal sequence but makes the timing measurements specific to this implementation and PC.

In the six completed board-relay episodes (clean and bias under all three policies), P1, P2 and P3 returned 432 telemetry echoes and P2 returned 144 command echoes through the Pi. There were **zero one-second echo deadline misses**. The largest P1 round trip was 45.7 ms, the largest command round trip was 44.3 ms, and the longest full simulation/relay/decision step was 260.0 ms. The board-relay clean and bias hydraulic summaries match the corresponding software runs. These measurements support feasibility of this short local MQTT loop; they do not validate telemetry against independent sensors, Wi-Fi reliability at scale, or a real actuation deadline.

## Prior work and research boundary

This architecture and simple alarm responses are established ideas. [Fawzi, Tabuada and Diggavi](https://arxiv.org/abs/1205.5073) study secure state estimation and output-feedback control under attacked sensors/actuators. [Housh and Ohar](https://pubmed.ncbi.nlm.nih.gov/29635150/) give model-based water-network attack detection using BATADAL data. [Fault-tolerant safe control for water networks](https://www.sciencedirect.com/science/article/pii/S2405896324003173) studies safety-guaranteed switching under process and actuator faults, while [safe supervisory control in water distribution](https://www.sciencedirect.com/science/article/pii/S2405896323020657) explicitly places a local safety controller below a global planner. [DHALSIM](https://cispa.de/en/research/publications/53391-co-simulating-physical-processes-and-network-data-for-high-fidelity-cyber-security-experiments) already combines WNTR, network emulation and C-Town for cyberattack experiments. A later [closed-loop water digital-twin study](https://www.sciencedirect.com/science/article/pii/S0043135426016313) reports causal EPANET/PLC/network attack experiments. Thus WNTR, C-Town, networked control, NodeMCU relay or a digital-twin label are not novel contributions here.

The pilot supports the **feasibility** of measuring downstream hydraulic harm, service loss, decision changes, and relay deadlines together. It does not establish that this particular alarm is robust, optimal, or publishably new. The observed failure is specific: a biased T1 can cause premature PU2 closure. A precise next comparison is a **slow, in-range T1 bias** capped below the 0.6 m/hour rate alarm, with the same matched initial state. Compare the current rate alarm and fixed-on response against a conventional model-based residual or bounded-state estimator using PU2 status and J269 pressure, then assess tank violation, unmet demand, false alarms and PU2 runtime. Only if those conventional approaches fail under a stated constraint should a more complex method be proposed. A single simulator source for T1, PU2 and J269 limits independence and attack identifiability; actual independent field sensors and plant calibration remain future work.

## Limits

The chosen 1–6.3 m warning band is a study limit, not a verified utility safety requirement. Unmet demand is a one-hour rectangle approximation to WNTR's pressure-dependent demand; water quality, intrahour transients, electrical energy, and real customer outcomes are outside this pilot. The board path is echo firmware, not authenticated industrial control or pump actuation. The original historical BATADAL attack data were obtained for provenance and future detection comparisons but were not replayed. HAI remains a separate recorded-data detection and communication benchmark; no C-Town hydraulic outcomes should be ascribed to HAI.
