# HAI 23.05 digital twin with three ESP8266 stations

A reproducible research setup that replays selected measurements from the [HAI 23.05 industrial security dataset](https://github.com/icsdataset/hai) through three physical NodeMCU boards. An Ubuntu PC runs replay, forecasting, receiver validation, and offline scoring. A Raspberry Pi 5 runs the MQTT broker and a SQLite logging gateway. The boards return one measurement each over a private Wi-Fi network.

This repository contains the code, firmware, experiment configuration, saved packet and state traces, aggregate results, and the full research report. It excludes Wi-Fi and MQTT credentials, SSH keys, original flash backups, the HAI dataset, model weights, and installed toolchains. The source data and weights have pinned hashes and acquisition instructions.

## Start here

|Document or directory|What it answers|
|---|---|
|[Complete report](COMPLETE-REPORT.md)|Architecture, protocol, data mapping, methodology, results, and limitations|
|[Pi deployment](PI-DEPLOYMENT.md)|The tested network topology, services, and hardware operating commands|
|[Pi results](PI-RESULTS.md)|Concise tables for the completed physical study|
|[C-Town closed-loop pilot](ctown/README.md)|Separate WNTR hydraulic extension, baseline policies, simulated outcomes, and three-board relay evidence|
|[Detailed setup](docs/SETUP.md)|Ubuntu environment, dataset/model installation, flashing, and replay commands|
|[Research problem audit and pilots](research/README.md)|Evidence audit, primary literature, candidate problems, reproducible pilots, and seven-week plan|
|[Source](replay.py), [twin](twin.py), [firmware](firmware/), [gateway](gateway.py)|Replay and receiver, forecasting, board endpoint, and Pi logging code|
|[Pi study](results/pi/study.json), [decisions](results/pi/decisions.csv), [services](results/pi/services.csv)|Machine-readable study summary and per-window measurements|
|[Runs](runs/)|Configuration, metadata, packets, receiver states, and report for each selected experiment|

## Architecture

```mermaid
flowchart LR
    D[HAI CSVs on Ubuntu] --> R[Ubuntu replay and receiver]
    R -->|Ethernet / MQTT| M[Pi 5 Mosquitto and SQLite gateway]
    M <-->|Wi-Fi / MQTT| P1[P1 NodeMCU: temperature]
    M <-->|Wi-Fi / MQTT| P2[P2 NodeMCU: speed and access point]
    M <-->|Wi-Fi / MQTT| P3[P3 NodeMCU: level]
    R --> T[Chronos and persistence forecasts]
    R --> F[dt-fidelity and offline scoring]
```

The PC sends `run_uuid|sequence|dataset_timestamp|value` on `hai/in/P1`, `hai/in/P2`, or `hai/in/P3`. Each board echoes its chip ID and exact frame on `hai/out/STATION`. The Pi logs inputs and outputs, then forwards replies to `hai/rx/STATION`. The PC accepts only a matching, newer return. Dataset labels and full records remain offline. P1 uses `P1_TIT01` in °C, P2 uses `P2_SIT01` in rpm, and P3 uses `P3_LIT01` as raw counts. P4 variables are not mapped to a board.

## What was measured

The completed Pi-backed study contains six communication cases and 52 independently replayed HAI attack windows. Across 58 runs and 17,712 replayed records, **53,136 scheduled station frames matched 53,136 physical returns and the same numbers of Pi input and output log entries**. A fresh 12-row replay after restarting Pi services returned 36/36 packets.

The Chronos residual rule raised at least one alarm in 43/52 attack windows; persistence did so in 41/52. Chronos nevertheless returned *no attack* for 10,837/11,384 attack-labelled samples. These figures describe a research baseline, not reliable attack detection. The original HAI measurement is the fidelity reference and is not independent physical truth during an attack. See the [complete report](COMPLETE-REPORT.md) for definitions, denominators, transport timing, and limitations.

## Reproduce

1. Clone the repository and follow [detailed setup](docs/SETUP.md) to install Python and Arduino tooling, retrieve HAI 23.05 and the pinned Chronos checkpoint, and verify `SHA256SUMS` and `MODEL.sha256`.
2. Create `pc.local`, `pi.local`, and `firmware/P{1,2,3}/secrets.h` from the `.example` files with new local credentials. Identify each board with `./probe.sh` before flashing.
3. Configure a Pi broker and gateway as described in [Pi deployment](PI-DEPLOYMENT.md). P2 hosts the tested private Wi-Fi network; this is a single point of failure.
4. Run `python -m unittest -v` in the installed virtual environment. For a real-board smoke test run `.venv/bin/python replay.py --mode real --file hai-train1.csv --count 60` from the repository root. Confirm accepted packet and Pi log counts; process completion alone is not a hardware check.
5. Inspect `results/pi` and `runs/` to audit the published study. `PI_SSH_KEY=/path/to/key PI_SSH_DEST=user@Pi-address ./snapshot-pi.sh` compares a current Pi SQLite snapshot with the saved runs when the original Pi is reachable.

The setup uses MQTT QoS 0 on a private lab network. The Pi study was tested with Raspberry Pi OS 64-bit, Mosquitto 2.0.21, ESP8266 core 3.1.2, and PubSubClient 2.8. The HAI study is a record of replay and detection, not a physical industrial process. The separate C-Town extension has an active **simulated** mitigation controller; no real water plant is connected.

## Repository layout

- `firmware/`: three role-specific sketches and shared endpoint logic.
- `replay.py`, `mqtt_link.py`, `hardware.py`: replay, MQTT transport, and physical-run support.
- `twin.py`, `evaluate.py`, `hardware_report.py`: state forecast and offline analysis.
- `gateway.py`, `hai.acl`, `mosquitto.conf.example`: Pi-side broker routing and log configuration.
- `results/`: aggregate studies, Pi gateway snapshot, case reports, and test/build logs.
- `runs/`: selected saved run-level evidence. UUIDs identify independent executions.
- `docs/SETUP.md` and root reports: setup detail, current deployment, and interpretation.
- `ctown/`: official BATADAL C-Town sources, WNTR closed-loop pilot, per-hour results, and its standalone report.

No license is granted by this repository for the separately obtained HAI dataset, pretrained model, or third-party packages. Their own terms apply.
