# HAI 23.05 three-NodeMCU digital-twin research setup

**System, protocol, validation, and results**  
**Observation period:** 16–17 December 2026  
**Primary result:** completed Raspberry Pi study with three physical ESP8266 boards

## 1. Executive summary

This system replays recorded industrial-process measurements from HAI 23.05 on an Ubuntu PC. A Raspberry Pi 5 brokers and logs MQTT messages. Three ESP8266 NodeMCU boards each handle one process station: the P1 boiler, P2 turbine, and P3 water-treatment system. Each board receives one selected measurement per HAI record, retains its most recent 16 frames in RAM, and returns the measurement over Wi-Fi. The PC admits a value to the AI twin only after receiving and validating that board's reply. USB is used for power and flashing. Experimental telemetry uses Wi-Fi and MQTT.

The completed Pi study contained six communication cases and 52 labelled attack-window replays. It scheduled **53,136 board measurements**. The saved PC runs, physical-board replies, and Pi SQLite log matched all 53,136 inputs and outputs. A separate one-second 25-row replay returned all 75 expected replies. After the Pi services were restarted, a 12-row replay returned all 36 expected replies. These counts establish operation through the Pi and all three boards for the tested runs. They do not establish physical plant-state truth.

The AI component predicts the next value of the three selected process measurements from receiver-available history. A separate residual rule returns *attack*, *no attack*, or *insufficient evidence*. In the 52-window study, Chronos raised at least one alarm in 43 windows, while a persistence forecast did so in 41. Chronos also returned *no attack* for 10,837 of 11,384 attack-labelled samples. The window-hit figure therefore gives a much more favorable impression than the sample-level result. The current rule is a research baseline and is unsuitable as a safety assurance.

## 2. Architecture and responsibilities

```mermaid
flowchart LR
    H[HAI 23.05 CSVs and labels\nUbuntu offline store] --> R[Ubuntu replay runner]
    R -->|HAI measurement frames\nPi Ethernet link| B[Mosquitto on Raspberry Pi 5]
    B -->|Wi-Fi / MQTT| P1[P1 NodeMCU\nboiler]
    B -->|Wi-Fi / MQTT| P2[P2 NodeMCU\nturbine and Wi-Fi access point]
    B -->|Wi-Fi / MQTT| P3[P3 NodeMCU\nwater treatment]
    P1 -->|echo| B
    P2 -->|echo| B
    P3 -->|echo| B
    B --> G[Pi gateway\nSQLite arrival log]
    G -->|validated route back| T[Ubuntu receiver\nChronos, baseline, dt-fidelity]
    H -.->|labels and original records\noffline evaluation only| E[Offline scoring]
    T --> E
```

|Host or device|Work performed|Relevant observation|
|---|---|---|
|Ubuntu PC|HAI reading and replay, MQTT sender/receiver, state forecasting, attack decision, offline fidelity and performance scoring|13th-generation Intel Core i9-13900K, 123 GiB RAM, Intel UHD 770, no detected NVIDIA GPU|
|Raspberry Pi 5|Authenticated Mosquitto broker, gateway, persistent SQLite message log|Raspberry Pi OS 64-bit based on Debian 13, reachable at `192.168.137.200` over the direct Ethernet link|
|P1 ESP8266|Boiler endpoint|Chip ID `ab274b`, Wi-Fi address `192.168.79.11`|
|P2 ESP8266|Turbine endpoint and private 2.4 GHz Wi-Fi access point|Chip ID `ab2927`, address `192.168.79.12`|
|P3 ESP8266|Water-treatment endpoint|Chip ID `ab2999`, address `192.168.79.13`|

The PC uses `192.168.137.1` on the direct Ethernet link. The Pi joins P2's private Wi-Fi network at `192.168.79.1`. The PC sends MQTT to the Pi over Ethernet. The Pi communicates with all boards over Wi-Fi. P2 hosting the network is an implementation choice made after P1 repeatedly failed to detect the Pi's access point. This makes P2 a network dependency for all three stations. Removing P2 or its power disconnects the entire board network.

The Pi broker uses the official Debian arm64 Mosquitto 2.0.21 package extracted into the user's directory. The broker and Python gateway run as enabled `systemd --user` services. Linger is enabled, allowing the services to run after logout. The gateway uses SQLite in WAL mode and records Pi Unix epoch nanoseconds and Pi monotonic nanoseconds for each received MQTT message. SQLite `synchronous=NORMAL` protects committed transactions across process restarts, while a sudden power failure can still lose recent writes. The broker uses MQTT without TLS on the isolated lab links. Five authenticated accounts and topic ACLs limit the PC, gateway, and each board to their intended topics. Secrets remain in private local files and are omitted from the portable archive.

## 3. Data provenance and process mapping

The source is the [official HAI repository](https://github.com/icsdataset/hai) at Git commit `2a814cebc9a66b06c9e5cd545e2d72e65d383737`, using HAI 23.05. The checkout's Git LFS download failed because the repository exceeded its LFS budget. All ten HAI 23.05 objects were obtained from the dataset authors' [Kaggle mirror](https://www.kaggle.com/datasets/icsdataset/hai-security-dataset). Every object's SHA-256 matched the hash in the official LFS pointer. `SHA256SUMS` preserves that verification. These are real CSV and text files, rather than LFS pointer files.

The six measurement files are `hai-train1.csv` through `hai-train4.csv` and `hai-test1.csv` through `hai-test2.csv`. The two label files and two attack summaries stay offline. The actual CSV header contains a timestamp and 86 measurement fields. Each source file is read independently in timestamp order, and a replay slice must advance one recorded second per row. Training files are not mixed with test files. The original complete records remain in `.data/hai-23.05` on Ubuntu. No attack label or unselected field enters a board frame or the live twin interface.

|Station and declared service|Selected CSV tag|Meaning and documented unit|Unit used for this study|Illustrative absolute tolerance|
|---|---|---|---|---:|
|P1 boiler temperature|`P1_TIT01`|Heat-exchanger outlet temperature, °C|°C|0.25|
|P2 turbine speed|`P2_SIT01`|Speed-probe measurement, revolutions per minute|rpm|25|
|P3 upper reservoir level|`P3_LIT01`|Upper water-tank level, described as a percentage in the [HAI technical guide](https://github.com/icsdataset/hai/blob/master/hai_dataset_technical_details.pdf)|Raw CSV counts|200|

The P3 CSV starts with values such as `13539`, which cannot be interpreted as a 0–90% level without a verified conversion. This study therefore retains the raw value and labels it as counts. The tolerances are declared research settings, not calibrated operating or safety limits. The setup transports only three selected fields. It does not imply that the other 83 measurements are measured by, or physically implemented on, the boards.

HAI's P4 variables represent the hardware-in-the-loop simulation. They remain in the full PC-side records and are **not** relabelled as P1, P2, or P3. The selected three-channel model does not require a P4 input, and no P4 fidelity service was declared. HAI's `x...` internal-output fields likewise remain offline.

Test1 labels contain 14 contiguous attack windows. Test2's summary heading says 40 attacks, while its detailed start/end list and actual labels agree on **38 contiguous windows**. Test2's label timestamp strings omit seconds. The measurement and label files have matching row counts, and all detailed attack boundaries were checked against second-resolution measurement rows before offline scoring.

## 4. Message protocol and event time

For each record the PC publishes one ASCII frame per station to `hai/in/P1`, `hai/in/P2`, or `hai/in/P3`. A frame contains the run UUID, sequence number, original dataset timestamp, and one numeric value, separated by pipes:

```text
run_uuid|sequence|dataset_timestamp|value
```

Each NodeMCU stores the frame in a volatile 16-entry ring and publishes its six-digit chip ID, another pipe, and the exact frame to `hai/out/STATION`. The Pi gateway first logs the received input or output message, then forwards board outputs to `hai/rx/STATION`. The PC checks the station, chip ID, run ID, issued sequence, and exact echo before accepting a measurement. It keeps the newest accepted sequence for each station. Duplicate or older arrivals are recorded but cannot replace that state. Labels, full records, future rows, and reference values are absent from these messages. A frame is limited to 160 bytes, and the board's PubSubClient buffer is 256 bytes. The tested framing avoids sending all 86 HAI measurements at once.

Six distinct notions of time are preserved:

|Time or identifier|Purpose|
|---|---|
|HAI timestamp|Date and time in the recorded dataset|
|Run UUID and sequence|Disambiguate runs and order frames within a run|
|PC send time|Monotonic elapsed wall time when a frame is published|
|Pi arrival times|Pi Unix epoch and Pi monotonic nanoseconds when the gateway receives a packet|
|PC packet arrival|Monotonic callback time for the MQTT reply|
|Receiver availability and decision times|When the PC dequeues and validates the reply, and when the twin makes its decision|

Host clocks are not subtracted from one another. The replay expresses PC times in recorded-second equivalents by multiplying monotonic wall elapsed time by its speed factor. A nominal query occurs at sequence time plus 0.5 recorded seconds. At 8× speed, that is a **62.5 ms wall-time deadline** after a row is scheduled. A packet is marked late if its receiver availability exceeds that deadline. A packet absent after the run's final grace period is marked missing. Late, duplicate, and out-of-order categories can overlap, so their counts should not be added as mutually exclusive outcomes.

## 5. Digital twin, baseline, and fidelity service

The PC has CPU capacity and memory for the openly available [Amazon Chronos-T5-Tiny checkpoint](https://huggingface.co/amazon/chronos-t5-tiny/tree/29d808298f1a62493e7b9a5e08529d0d930fa189). The checkpoint is pinned to Hugging Face revision `29d808298f1a62493e7b9a5e08529d0d930fa189`. Its downloaded `model.safetensors` SHA-256 is `eed458758bd8165d80f496a90bcd2cfed9f1bf7d7b08677acd64e0f7d72bdcf2`. The implementation runs the T5 weights on CPU with two Torch threads. It applies per-channel mean scaling and numeric tokenization, then takes the median of the first-step numeric-token distribution. The checkpoint was not fine-tuned on HAI. This is a custom one-step decoder using the pretrained weights, not a claim to reproduce every feature of the upstream Chronos inference package.

The receiver supplies at most 32 recent readings per station to the forecast. An absent current reply becomes a missing value in that station's history and is not backfilled with a future row. The model's state output is the next estimated P1 temperature, P2 speed, and P3 raw level. This is a **three-channel process-state forecast**, not a complete model of all 86 HAI variables or the physical plant. The conventional baseline predicts the previous observed value.

A separate security rule compares a received value with the forecast made before that value arrived. If all three comparisons exist and any absolute residual exceeds the tabled tolerance, it says *attack*. If all exist and none exceeds its tolerance, it says *no attack*. If any comparison is unavailable, it says *insufficient evidence*. The first eight decisions are warm-up abstentions. Labels are joined only by the offline evaluation module after replay. Tests inspect the exact model inputs to confirm they contain only available historical measurements, with no label, future value, or offline reference field.

The [published `dt-fidelity` package](https://github.com/CEISCA-VT/dt-fidelity) 0.1.0, Git commit `2e58207d03a62f331ea00131779bc0535b07c1d1`, is installed without modified outcomes. One service is declared for each selected tag. Its adapter compares the newest receiver-held **telemetry value** with the corresponding original HAI record at each query. It separately reports absolute physical discrepancy, freshness against a 0.75-recorded-second maximum age, and observability. Its default qualification thresholds are 80% satisfaction and 95% observability. Model forecast error is reported separately. As the HAI record can itself reflect an attack, its value is a **reference stream**, not independent physical truth during every attack.

## 6. Implementation and validation record

On Ubuntu, Arduino CLI 1.6.0 installed ESP8266 core 3.1.2 and PubSubClient 2.8. All three role-specific sketches compiled for `esp8266:esp8266:nodemcuv2`. Before each upload, the script checks the live serial port and chip ID. After upload, `esptool` verifies the flash digest. Complete 4 MiB flash backups of the three boards were saved privately before writing. USB port numbers later changed when devices were reconnected, so a port name must never be treated as a permanent board identity.

Seven automated tests passed. They cover dataset checksums and actual tag headers, label alignment and attack boundaries, MQTT payload size and 16-entry board history, rejection of duplicate and older packets, separation of model inputs from labels and future values, saved-configuration reproduction, and Pi gateway SQLite callback behavior. A local Mosquitto loopback test also validated 180 software-board replies and the database write path. The full Pi study then supplied the independent physical-board and persistent-log check.

Each run saves `config.json`, `metadata.json`, `packets.jsonl`, `states.jsonl`, and `report.json`. Metadata records dataset version and file hashes, tag mapping and tolerances, code hashes, model checkpoint, board chip IDs, timing phase and grace period, and outputs. The complete Pi study comprises **58 runs and 17,712 replayed records**. The verifier found 53,136 issued station frames, 53,136 matching returned frames, and the same number of Pi input and output log entries. A post-restart 12-row run returned 36 of 36 replies. These validations were completed after the earlier Ubuntu-broker hardware study stopped at 35 of 52 windows because its Wi-Fi connection failed. The full Pi study was run afresh.

## 7. Physical-board communication results through the Pi

The complete Pi study used 8× replay speed. Its six 500-record cases used `hai-train1.csv` rows 0–499 for clean data and `hai-test1.csv` rows 1400–1899 for the labelled attack. Faults were applied at the PC receiver **after the replies had actually travelled through the board and Pi**. The Pi thus has evidence of the physical return even in the intentionally dropped-station case.

|Case|Accepted replies|Late events|Missing events|Other observation|Affected service result|
|---|---:|---:|---:|---|---|
|Clean|1,500|9|0|No injected fault|All services observable and 99.4% fresh|
|Labelled attack, complete delivery|1,500|17|0|No injected fault|All services at least 98.8% fresh|
|Delayed P2|1,500|514|0|P2 replies held by 1.2 recorded seconds|P2 freshness 0%, observability 99.6%|
|Dropped P3|1,000|11|500|All P3 replies withheld after reaching PC|P3 observability 0%|
|Reordered P1|1,251|263|0|249 older P1 replies rejected|P1 freshness 49.5%, observability 99.8%|
|Duplicated replies|1,500|28|0|1,500 added copies rejected|All services at least 99.6% fresh|

The clean case's median time from PC publish return to PC callback was 43.32 ms for P1, 43.06 ms for P2, and 43.25 ms for P3. The corresponding 95th percentiles were 45.14, 44.89, and 45.07 ms. These are **wall-clock** transport measurements for this network, not the original HAI plant's latency. The communication cases show that an older packet cannot replace a newer receiver-held reading. In the delayed, dropped, and reordered cases, both security rules abstained on all 500 decisions and missed the attack window. This conservative response avoids unjustified *no attack* assertions when a required station is unavailable, at the cost of detection availability.

## 8. Detection and service results across 52 attack windows

Each labelled window was replayed independently with up to 64 clean records before its start. Test1 contributed 14 windows and test2 contributed 38. The study reset model history and run IDs between windows. The same clean context can be selected for different windows, so the 3,328 clean samples in the table are **study-context samples**, not a measured continuous deployment false-alarm rate. First-alarm delay is measured in recorded seconds from attack-window start to the actual PC decision time. Divide by eight to approximate wall time for this accelerated study.

|Detection measure|Chronos-T5-Tiny|Persistence baseline|
|---|---:|---:|
|Windows with at least one alarm|43/52 (82.7%)|41/52 (78.8%)|
|Missed windows|9|11|
|Median first-alarm delay among detected windows|40.59 recorded s|45.59 recorded s|
|False alarms in selected clean context|44/3,328 samples|34/3,328 samples|
|Unjustified *no attack* decisions during attacks|10,837/11,384 samples|10,909/11,384 samples|
|*Insufficient evidence* during attacks|295/11,384 samples|295/11,384 samples|
|*Attack* decisions during attacks|252/11,384 samples|180/11,384 samples|
|Total *insufficient evidence* decisions, including clean context|799|799|

Test1 yielded 10/14 window hits for each method. Test2 yielded 33/38 for Chronos and 31/38 for persistence. An isolated alarm within a window may be incidental. The residual rule may never identify the targeted variable and, in this study, usually returned *no attack* during labelled attack seconds. The 52-window hit rate should therefore never be presented as overall attack detection accuracy. On the separate 500-row clean run, Chronos one-step mean absolute errors were 0.0997 °C, 2.326 rpm, and 41.30 raw P3 counts. Persistence errors were lower at 0.00964 °C, 0.778 rpm, and 32.65 raw counts. The pretrained model did not outperform this simple baseline on that clean slice.

Across the 52 windows, sample-weighted service results were:

|Declared service|Physical agreement with HAI reference|Freshness among observable samples|Observability among eligible queries|
|---|---:|---:|---:|
|P1 boiler outlet temperature|100%|98.67%|99.65%|
|P2 turbine speed|100%|99.32%|100%|
|P3 upper-tank level in raw counts|99.99%|98.67%|99.65%|

These high physical-agreement figures reflect echoing the recorded values and accepting recent packets. They do **not** demonstrate that Chronos reconstructed hidden physical state accurately. Freshness and observability provide separate evidence of whether the receiver had timely data. Details for every window are in `results/pi/decisions.csv`; each service and latency result is in `results/pi/services.csv`.

## 9. Interpretation, limitations, and next research steps

1. **Scope of the twin.** It forecasts three selected measurements. Extending it to process coupling or P4 HIL dynamics would require explicit PC-side inputs and a new service definition. No P4 variable has been attributed to a NodeMCU.
2. **Reference quality.** HAI provides the recorded measurement stream and attack labels. During an attack, that stream may itself be manipulated. It is not independent ground truth for every physical quantity.
3. **Detection quality.** The residual thresholds were chosen as illustrative values without HAI-specific calibration. Persistence forecasted the clean slice more accurately. The large count of unjustified *no attack* decisions is the primary limitation of the current security rule.
4. **Experiment design.** Each window is a separate replay with a clean prefix. The study measures the selected contexts and does not yield a deployment-wide false-alarm rate. The communication faults are controlled receiver-side injections following genuine board traffic, rather than naturally observed radio faults.
5. **Hardware topology.** P2 is both a measurement endpoint and the private Wi-Fi access point. A P2 power or radio failure removes all three board paths. The Pi service restart was tested; a full Pi power-cycle recovery test was not performed.
6. **Transport and storage.** MQTT uses QoS 0. Board history is volatile, with no retransmission or backfill. The Pi gateway's SQLite log is persistent across normal restarts, while its WAL `NORMAL` setting does not promise survival of every recent write after sudden power loss. The private lab MQTT link is authenticated but not encrypted with TLS.
7. **Fixed trajectories.** Replay cannot demonstrate that an intervention or mitigation command changed a physical process. No such claim is made.

The most valuable next research improvements are a better-calibrated multivariate state model, separate tests of physical state against independent sensors, per-window evaluation on uninterrupted timelines, a higher-capacity board-network design, and a measured power-cycle recovery test. Those improvements should keep original HAI labels outside the live model input and retain the distinct timestamps and availability checks.

## 10. Reproduction and artifact guide

The installed workspace contains the HAI files, model weights, Pi SSH configuration, local secrets, and original board flash backups. The portable archive deliberately omits secrets, private keys, original flash images, dataset files, and model weights. Its install script and checksum manifests describe how to obtain the latter two. Rebuilding requires entering fresh Wi-Fi and MQTT credentials locally.

|Artifact|Contents|
|---|---|
|`README.md`|Ubuntu setup, flashing, Pi installation, replay commands, and dataset mapping|
|`PI-DEPLOYMENT.md`|Current addresses, Pi services, board network, and operating commands|
|`PI-RESULTS.md`|Compact Pi results and qualifications|
|`STATUS-REPORT.md`|Short current-status summary|
|`firmware/` and `build.sh`|P1, P2, P3 ESP8266 sketches and guarded upload with chip-ID and flash verification|
|`replay.py`, `twin.py`, `evaluate.py`|Replay, receiver validation, state forecasting, security decision, offline evaluation|
|`mqtt_link.py`, `gateway.py`|MQTT client routing and Pi SQLite arrival log|
|`hardware.py`, `hardware_report.py`, `verify_hardware.py`, `snapshot-pi.sh`|Real-board experiment, reports, and PC-to-Pi log verification|
|`test_setup.py`|Seven automated tests|
|`results/pi/study.json`|Complete 58-run Pi configuration, results, and transport summaries|
|`results/pi/decisions.csv` and `services.csv`|Per-window security and per-service fidelity/latency tables|
|`results/pi/gateway.csv`|Snapshot of Pi input and output records for the 58 runs|
|`runs/RUN_ID/`|Configuration, hashes, per-packet events, receiver states, and report for each selected run|
|`SHA256SUMS`, `MODEL.sha256`, `requirements.txt`|Data and model integrity plus Python dependency versions|

From the repository root, `./probe.sh` re-identifies the currently attached boards, `ssh -i /path/to/your/pi_ssh_key shreyasudaya@192.168.137.200 'systemctl --user is-active hai-broker hai-gateway'` checks the Pi services, and `.venv/bin/python replay.py --mode real --file hai-train1.csv --count 60` starts a new one-second replay. `./snapshot-pi.sh` takes a consistent Pi database snapshot and checks the saved 58-run study against it. The per-run JSON files permit report and model-output comparison when replaying a saved configuration. The detailed setup commands are in `docs/SETUP.md` and `PI-DEPLOYMENT.md`.
