# Raspberry Pi deployment

**Verified on 17 December 2026.** Raspberry Pi 5 runs Raspberry Pi OS 64-bit based on Debian 13 and is reachable over Ethernet as `shreyasudaya@192.168.137.200`. Ubuntu uses `192.168.137.1` on that link. The Pi joins the private `HAI-Lab-ab274b` 2.4 GHz Wi-Fi network hosted by the P2 NodeMCU. The Pi Wi-Fi address is `192.168.79.1`. P1, P2 and P3 use `192.168.79.11`, `.12` and `.13` respectively. Board identities are validated by their six-digit ESP8266 chip IDs. USB port numbers changed after reconnecting, so any future flash must repeat `./probe.sh` before upload.

Mosquitto 2.0.21 runs on the Pi as the enabled `hai-broker.service` user unit. The Python MQTT gateway runs as enabled `hai-gateway.service`. `loginctl` shows lingering enabled so these user services can run after logout. The gateway commits received MQTT inputs and outputs to `~/hai-gateway/hai.sqlite` before forwarding outputs to the PC. Broker accounts and ACLs restrict each board to its own topics. Credentials and the Wi-Fi secret remain in private local files outside the portable archive. The broker listens on TCP 1883 across the Pi's interfaces on this isolated lab link.

The PC's `outputs/pc.local` points to the Pi Ethernet address. Its replay program sends measurements through the Pi broker to P1, P2 and P3. All 75 replies in a 25-row one-second replay returned from the correct physical boards. The Pi SQLite log held 25 input and 25 output packets per station. The median PC publish-to-return times were 43.23 ms for P1, 43.1 ms for P2 and 43.26 ms for P3. The Pi broker, gateway, Wi-Fi, and all three NodeMCUs were involved in that run. The original HAI trajectories remain fixed, so this checks communications and model processing rather than physical process changes.

Run these commands from Ubuntu's `outputs` directory to inspect the deployment.

```bash
ssh -i /path/to/your/pi_ssh_key shreyasudaya@192.168.137.200 'systemctl --user is-active hai-broker hai-gateway; nmcli -t -f NAME,DEVICE con show --active'
.venv/bin/python replay.py --mode real --file hai-train1.csv --count 60
```

The Pi's administrator password is required only for future Wi-Fi profile changes. The installed broker itself runs under the `shreyasudaya` account. Keep the Pi powered and connected by Ethernet while using this setup. If P2 is unpowered, its Wi-Fi access point disappears and all three stations lose their Pi path.

The accelerated Pi study is complete. See [PI-RESULTS.md](PI-RESULTS.md), `results/pi/totals.txt`, and the individual run directories. The 53,136 board returns were matched to the Pi log. The broker and gateway were restarted after the study, then returned all 36 packets in a fresh 12-row check. The older `results/ubuntu` study contains 35 completed attack windows before the Ubuntu Wi-Fi connection dropped and must be treated as partial.

## Recreate the Pi user services

For this installed copy, the broker and gateway are enabled user units under `~/.config/systemd/user`. The Pi has `loginctl` lingering enabled for `shreyasudaya`. The broker binary and its dependencies were extracted from official Debian arm64 packages into `~/hai-gateway/root`, then the gateway was installed in `~/hai-gateway/.venv`. This was done with the following commands on the Pi after SSH access was established. Password hashes, Wi-Fi password, and `pi.local` were transferred privately from Ubuntu and are omitted from the portable archive.

```bash
mkdir -p ~/hai-gateway/debs ~/hai-gateway/root
cd ~/hai-gateway/debs
apt download mosquitto libmosquitto1 libcjson1 libdlt2 libwebsockets19t64
for package in *.deb; do dpkg-deb -x "$package" ../root; done
cd ~/hai-gateway
python3 -m venv .venv
.venv/bin/pip install paho-mqtt==2.2.0
loginctl show-user "$USER" -p Linger
systemctl --user is-enabled hai-broker hai-gateway
```

The user units in [`pi/`](pi/) start `root/usr/sbin/mosquitto` with the extracted libraries and `.venv/bin/python gateway.py`. The broker configuration template there requires the local Pi username and new credentials. The Pi's private Wi-Fi client profile `HAI-Pi-Client` has automatic connection enabled. The superseded `HAI-Pi-Lab` access-point profile has automatic connection disabled. A portable copy needs a new SSH key and local credentials before deployment.
