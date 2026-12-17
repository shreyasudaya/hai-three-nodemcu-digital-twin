# Three-board HAI 23.05 study through Raspberry Pi 5

**Date:** 17 December 2026

## Verified system

The Ubuntu PC replayed HAI 23.05 measurements through the Raspberry Pi 5's authenticated Mosquitto broker. The Pi gateway committed arrivals to SQLite, and P1 boiler, P2 turbine, and P3 water-treatment ESP8266 boards echoed their assigned values over Wi-Fi. P2 hosted the private 2.4 GHz network. Ubuntu reached the Pi over Ethernet. USB supplied board power and was used for firmware flashing. After restarting the Pi broker and gateway services, a one-second 12-row replay returned all 36 board packets.

A 25-row one-second check returned all 75 board packets. The subsequent 8× study completed six communication cases and all 52 labelled attack windows. The Pi SQLite snapshot was compared against the PC's saved runs. **53,136 scheduled measurements had 53,136 matching physical board returns, 53,136 matching Pi input records, and 53,136 matching Pi output records.** The complete data checks are in [gateway.csv](results/pi/gateway.csv) and the run metadata in [study.json](results/pi/study.json). The old Ubuntu broker is stopped.

## Physical communication cases

Each case uses 500 records and schedules 1,500 station frames. Clean uses training data. The others use test1 rows 1400–1899, covering its first labelled attack. Delay, drop, reorder, and duplicate conditions were introduced at the PC receiver **after actual Wi-Fi echoes**, so the Pi still logged the physical traffic. More than one event category can apply to a packet.

|Case|Accepted by receiver|Late|Missing|Other observation|Affected service freshness or observability|
|---|---:|---:|---:|---|---|
|Clean|1,500|9|0|Three stations|99.4% freshness for each|
|Labelled attack, complete delivery|1,500|17|0|Three stations|P1 98.8%, P2 99.2%, P3 99.0% freshness|
|Delayed P2|1,500|514|0|P2 held 1.2 recorded seconds|P2 freshness 0%, observability 99.6%|
|Dropped P3|1,000|11|500|P3 withheld after return|P3 observability 0%|
|Reordered P1|1,251|263|0|249 older P1 packets rejected|P1 freshness 49.5%, observability 99.8%|
|Duplicated packets|1,500|28|0|1,500 copies rejected|At least 99.6% freshness for each|

All accepted values in these six cases agreed with their same-sequence HAI reference values. The drop case has no physical-agreement fraction for P3 because it has no observable P3 sample. A stale value may agree numerically while failing the freshness requirement. The [case reports](results/pi/study.json) retain physical agreement, freshness, and observability separately.

The clean case's median PC publish-to-return times were 43.32 ms for P1, 43.06 ms for P2, and 43.25 ms for P3. The respective 95th percentiles were 45.14, 44.89, and 45.07 ms. At 8× speed, the decision query occurs 62.5 ms after a row is scheduled. This is an accelerated communication test, not a measurement of the original HAI plant's wall-clock behavior.

## Attack-window detection

Each of the 52 labelled windows was run independently with 64 preceding clean samples when available. First-alarm delay is measured in recorded seconds from the window start to the model decision. The denominator of clean samples comes from these selected contexts and is not a continuous deployment false-alarm rate. An alarm within a window need not identify the attacked tag.

|Metric|Chronos-T5-Tiny|Persistence baseline|
|---|---:|---:|
|Windows with at least one alarm|43/52|41/52|
|Missed windows|9|11|
|Median first-alarm delay among detected windows|40.59 recorded s|45.59 recorded s|
|False-alarm samples in clean context|44/3,328|34/3,328|
|Unjustified no-attack decisions in labelled samples|10,837/11,384|10,909/11,384|
|Insufficient-evidence decisions in labelled samples|295/11,384|295/11,384|
|Insufficient-evidence decisions across all samples|799|799|

The first-alarm metric should be read alongside the many unjustified no-attack decisions. This decision rule is not suitable for a safety claim. The model's process-state forecasts remain separate from these security decisions. [decisions.csv](results/pi/decisions.csv) gives each window's detection result and run ID.

Across the 52 windows, receiver comparison with HAI records yielded the following weighted service measurements. Physical agreement uses only observable samples. The original HAI stream is a reference and may itself contain attack effects. There is no independent physical ground truth for every attack.

|Service|Physical agreement|Freshness|Observability|
|---|---:|---:|---:|
|P1 boiler temperature|100%|98.67%|99.65%|
|P2 turbine speed|100%|99.32%|100%|
|P3 upper tank level, raw counts|99.99%|98.67%|99.65%|

[services.csv](results/pi/services.csv) gives these measurements and transport latency per run. A fixed dataset replay cannot show that a mitigation command changed the physical process.

## Reproduction and limits

The study uses [Amazon Chronos-T5-Tiny](https://huggingface.co/amazon/chronos-t5-tiny/tree/29d808298f1a62493e7b9a5e08529d0d930fa189) on CPU with a 32-reading receiver history, plus a persistence forecast. The service evaluation uses unmodified `dt-fidelity` 0.1.0. Each saved run includes HAI file hashes, code hashes, tag mapping, model checkpoint, timing configuration, packet events, receiver states, and outputs. Labels and complete original records stay offline. P4 HIL variables are not mapped to any of the three boards.

The original Windows `AdversarialDigitalTwin/hardware/industrial_cell_wifi` project was unavailable, so the implementation is standalone. The Pi broker and gateway run under the `shreyasudaya` user account with systemd lingering enabled. This setup depends on P2 for the private Wi-Fi network. Credentials and original flash backups are stored privately on their respective machines and are omitted from the portable archive. See [PI-DEPLOYMENT.md](PI-DEPLOYMENT.md) for the current network and service details.
