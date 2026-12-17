# HAI digital-twin setup status

**Date:** 17 December 2026

The Raspberry Pi 5 now runs the authenticated MQTT broker and persistent gateway. Ubuntu replays HAI 23.05, runs the Chronos digital twin and baseline, and evaluates `dt-fidelity`. Three flashed ESP8266 boards return P1 boiler, P2 turbine, and P3 water-treatment measurements over Wi-Fi. P2 hosts the private Wi-Fi network. Pi service restart and all seven automated tests passed.

The complete Pi study covered six communication cases and all 52 labelled attack windows. The Pi log and PC run records matched **53,136 physical board returns** to 53,136 sent frames. Chronos raised at least one alarm in 43 windows, missed 9, and had a median first-alarm delay of 40.59 recorded seconds among detected windows. It made 44 false-alarm decisions in 3,328 selected clean-context samples and 10,837 unjustified no-attack decisions in 11,384 attack-labelled samples. The baseline raised at least one alarm in 41 windows and missed 11.

[Full Pi results](PI-RESULTS.md) report packet faults, detection, physical discrepancy, freshness, and observability separately. The earlier Ubuntu-broker hardware study stopped after 35 windows because its lab Wi-Fi failed. Those partial results remain available and are not counted as the complete Pi result. HAI records are fixed trajectories, so these tests do not prove a mitigation command changed a physical process.
