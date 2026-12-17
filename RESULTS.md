# HAI 23.05 validation report

## Scope

This is the earlier simulated study. See [completed Pi-backed physical results](PI-RESULTS.md) for the subsequent three-board deployment. The original mocked publisher and the separate Ubuntu loopback Mosquitto test validated 180 software responses and SQLite persistence before hardware testing.

Arduino CLI 1.6.0, ESP8266 core 3.1.2 and PubSubClient 2.8 compiled P1, P2 and P3 for esp8266:esp8266:nodemcuv2 using placeholders. Each binary contained its own input and output topics. Each used 30,916 bytes RAM, 59,747 bytes instruction RAM and 249,400 bytes flash by the compiler report. The core emitted Python escape syntax warnings. Seven automated tests passed. A ten-row paced fake run returned 30 packets. A repeat of the complete 500-row Chronos run from saved config produced an identical report.

## Attack windows with complete simulated delivery

The unit of analysis is a contiguous label-1 interval. Test1 has 14 and test2 has 38. Test2's summary header says 40, but its detailed list and labels agree on 38. Test2 labels omit seconds. Verified equal row counts, minute strings by position and all 76 detailed start/end timestamps against the second-resolution measurement rows. Test1 matched at full resolution. Training and test files stayed separate.

Each independent run starts 64 samples before an interval and ends on its last labelled row. All 52 intervals are included. The clean context is selected and short. These results do not estimate a continuous deployment false alarm rate. False alarms count individual clean seconds flagged, including all clean rows in the denominator. First-hit delay includes the simulated half-second query phase. No extra time after an interval counts as detection.

|Measure|Chronos-T5-Tiny|Persistence|
|---|---:|---:|
|Intervals with at least one alarm|43/52|41/52|
|Missed intervals|9|11|
|Median delay among detected intervals|40.5 s|45.5 s|
|False alarm samples in clean context|45/3,328|34/3,328|
|Insufficient evidence, all in warm-up|416|416|
|No attack during labelled samples|11,123/11,384|11,197/11,384|
|Attack during labelled samples|261/11,384|187/11,384|

[Window-level results](results/by-window.csv) give first-hit delay, misses, abstentions and errors. [Study records](results/windows/study.json) include each configuration and service result. All three services had 100% observability, physical agreement and freshness in these complete-delivery slices. The replay forwards recorded values exactly, so this is a transport consistency check. It cannot validate a latent physical state. An alarm anywhere inside a window can be coincidental. Both models frequently failed to flag labelled seconds. Neither decision rule is suitable as a safety assurance.

## Separate fault experiment

Clean uses train1 rows 0–499. All other cases use test1 rows 1400–1899 including the first full 238-sample attack. Times are virtual. Each case sends 1,500 frames. See results/<case>/report.json for every service and both detectors.

|Case|Packet observations|Affected service|Physical pass|Fresh pass|Observable|Chronos insufficient|
|---|---|---|---:|---:|---:|---:|
|clean|1,500 accepted|all|100%|100%|100%|8|
|complete|1,500 accepted|all|100%|100%|100%|8|
|delay|500 late, +1.2 s arrival|P2|100%|0%|99.8%|500|
|drop|500 missing|P3|undefined|undefined|0%|500|
|reorder|250 late older frames rejected|P1|100%|50.1%|99.8%|500|
|duplicate|1,500 extra copies rejected|all|100%|100%|100%|8|

Unaffected services passed all checks. In the delayed case stale turbine readings stayed within the chosen rpm tolerance. In the reordered case even P1 frames arrived at +1.25 s after their successors. Both detectors abstained on every decision for delay, drop and reorder, missing the attack. A current observation and preceding forecast for all stations are required. This conservative rule sacrifices availability.

Complete and duplicate cases each yielded a first alarm at 39.5 s for both models. Chronos made 7 false alarms and 233 unjustified no-attack decisions. Persistence made 4 and 234. On the separate clean slice Chronos had 7 false alarms versus 6 for persistence. Clean next-step mean absolute errors in °C, rpm and raw level counts were 0.0997, 2.322 and 40.94 for Chronos versus 0.0096, 0.778 and 32.45 for persistence. Persistence forecast better on this clean slice. No mitigation was applied or evaluated.
