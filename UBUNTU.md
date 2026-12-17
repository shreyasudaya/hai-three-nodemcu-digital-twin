# Current Ubuntu hardware deployment

Mosquitto 2.0.22 and gateway.py run as transient user services on the Ubuntu PC. Ubuntu uses its Ethernet connection for normal traffic. The Wi-Fi profile HAI-Station has no default route and uses 192.168.79.1/24. P2 hosts the password-protected 2.4 GHz network on channel 6 and also echoes turbine data. P1 and P3 are Wi-Fi clients. This means physically unplugging P2 would disrupt all stations. The dropped-station experiment therefore suppresses P3 at the PC after it returns. The Pi is outside this path.

| Process | Chip ID | Address | Port when flashed |
|---|---|---|---|
| Boiler | ab274b | 192.168.79.11 | ttyUSB0 |
| Turbine and access point | ab2927 | 192.168.79.12 | ttyUSB1 |
| Water treatment | ab2999 | 192.168.79.13 | ttyUSB2 |

All three original 4 MiB flash backups are private under .lab/usb0.bak through usb2.bak, in the order above. Checksums are in .lab/backup.sha256. During diagnosis the P1 SDK parameter area was cleared after backup. Final firmware digests were verified by esptool. P3 was compiled before the optional LAB_HOST conditional was added and runs the client branch. NetworkManager holds local network settings. Firmware headers, PC and gateway passwords, broker hashes, builds and backups are excluded from the portable zip. Do not distribute them. Do not reuse credentials on public networks. The profile HAI-Local was an unsuccessful PC access-point experiment. Leave it inactive.

## Operate this installed copy

Keep all boards powered. From the outputs directory with Ethernet connected, run these commands after a reboot or logout. The private profile does not autoconnect. No sudo is required.

```bash
./start-ubuntu.sh
systemctl --user is-active hai-broker hai-gateway
iw dev wlo1 link
journalctl --user -u hai-broker -n 20 --no-pager
.venv/bin/python replay.py --mode real --file hai-train1.csv --count 60
```

Use the latest broker log to check for hai-P1, hai-P2 and hai-P3. A successful test should include 180 accepted replies. A missing board yields insufficient evidence. The gateway stores MQTT messages locally in .lab/ubuntu.sqlite. Its original pi_epoch_ns and pi_mono_ns columns describe the Ubuntu clock here. WAL synchronous=NORMAL retains committed transactions across process restarts but can lose recent commits in a power failure. The gateway never forwards a retained message.

To stop the Ubuntu experiment after runs finish, use the following.

```bash
systemctl --user stop hai-gateway hai-broker
nmcli connection down HAI-Station
```

## Reproduce the hardware suite

Copy results/ubuntu to a new directory before repeating, since the summary is regenerated. Each execution has new run IDs and timing.

```bash
.venv/bin/python hardware.py 25
.venv/bin/python hardware_report.py
.venv/bin/python verify_hardware.py
```

The speed factor of 25 gives 40 ms per recording second and a 20 ms nominal decision phase. Delays in decisions.csv are recorded seconds, including computation time, measured from the scheduled first labelled row. Divide by 25 for wall seconds. Transport medians and p95 in services.csv are wall milliseconds from publish return to PC callback. Arrival and receiver admission are separate. All non-complete cases act at the receiver after the physical board has echoed the frame. Delay adds 1.2 recorded seconds for P2. Reorder holds even P1 sequences for 1.25 recorded seconds. Drop withholds P3. Duplicate enqueues one extra copy per received frame. Gateway rows record actual traffic before these effects. One-hertz and speed-selection checks are separate from the accelerated suite.

For eventual Pi migration follow README.md using a separate working copy and Pi credentials. Reconfigure all boards for the Pi LAN without LAB_HOST or LOCAL_OCTET and point pc.local to the Pi. Do not overwrite this PC's active pi.local while the Ubuntu gateway is running.
