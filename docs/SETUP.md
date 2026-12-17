# Detailed installation and operation

This guide records the implementation commands and the original Ubuntu broker workflow. For the completed Raspberry Pi deployment, see [Pi deployment](../PI-DEPLOYMENT.md), [Pi results](../PI-RESULTS.md), and the [full report](../COMPLETE-REPORT.md). Run project commands from the repository root. Dataset files, model weights, credentials, build products, and virtual environments are acquired locally and are excluded from Git.

## What is installed on this Ubuntu PC

Ubuntu 26.04.1, Python 3.14.4, i9-13900K, 32 logical CPUs, 123 GiB RAM, Intel UHD 770, no detected NVIDIA GPU or nvidia-smi. The local CPU implementation uses two Torch threads. Run these in a normal Ubuntu terminal.

```bash
cd hai-three-nodemcu-twin
source env.sh
source .venv/bin/activate
arduino-cli version
arduino-cli core list
arduino-cli lib list
sha256sum -c SHA256SUMS
sha256sum -c MODEL.sha256
python -m unittest -v
python replay.py --file hai-train1.csv --count 60
python replay.py --file hai-test1.csv --start 1400 --count 500 --speed 10
python replay.py --config results/complete/config.json
```

The default mode is fake and paced at one recorded second per wall second. Speed 10 uses 0.1 wall seconds per row. Virtual fake mode advances the simulated clock without sleeping. Run the six 500-sample cases with `python experiments.py`. Run all labelled windows with `python windows.py && python summarize.py`. These scripts regenerate results. Each original execution remains under runs/RUN_ID. A saved config repeats the experiment with a new ID. Compare reports and states, not UUIDs. For a long run use one file per invocation, for example `python replay.py --virtual --file hai-test2.csv --count 230400`. Rows start at zero, count stops at EOF. No model history crosses files.

## Fresh installation on x86-64 Ubuntu

Use the same Python and platform for the pinned lock. Install Arduino CLI if missing. The script uses local .tools, .venv, .model and .data directories. Recreate these after moving the project. No external inference API or API credential is needed. Never send credentials in chat or commit .local, secrets.h, caches or firmware images.

```bash
sudo apt update
sudo apt install -y git git-lfs curl unzip python3-venv ca-certificates
git lfs install
mkdir -p .tools/bin
curl -fsSL https://downloads.arduino.cc/arduino-cli/arduino-cli_1.6.0_Linux_64bit.tar.gz -o .tools/cli.tgz
tar -xzf .tools/cli.tgz -C .tools/bin arduino-cli
export PATH="$PWD/.tools/bin:$PATH"
bash install.sh
source env.sh
source .venv/bin/activate
```

[HAI](https://github.com/icsdataset/hai/tree/2a814cebc9a66b06c9e5cd545e2d72e65d383737) LFS exceeded its quota. The [authors' Kaggle mirror](https://www.kaggle.com/datasets/icsdataset/hai-security-dataset) supplied all ten matching objects. SHA256SUMS records the Git LFS OIDs. Keep .data/hai-23.05 intact. The original Windows project was unavailable. For integration copy the whole AdversarialDigitalTwin/hardware/industrial_cell_wifi directory, including sketch subdirectories, shared headers, Pi scripts, dependencies and templates, into a separate Ubuntu review directory. Remove credentials. This implementation stands alone.

## Pi 5 on an isolated lab LAN

Use a dedicated Pi with Raspberry Pi OS, a reserved LAN address, 2.4 GHz Wi-Fi for ESP8266 and SSH access. MQTT on port 1883 is unencrypted. Use only an isolated trusted network with unique disposable passwords. Keep it disconnected from production equipment and the public internet. The included broker fragment assumes the stock Debian main config includes conf.d with no other listener on 1883. Preserve any existing configuration. On Ubuntu supply the SSH destination.

```bash
read -rp 'Pi user@address: ' PI
ssh "$PI" 'mkdir -p ~/hai-gateway'
scp gateway.py mqtt_link.py pi.local.example mosquitto.conf.example hai.acl "$PI":hai-gateway/
ssh "$PI"
```

On the Pi, for a fresh dedicated broker, create five different credentials. Use the same password for each account in its matching client. The -c option initializes a new password file only.

```bash
cd ~/hai-gateway
sudo apt update
sudo apt install -y mosquitto mosquitto-clients python3-venv sqlite3
sudo test -e /etc/mosquitto/hai.passwd || sudo mosquitto_passwd -c /etc/mosquitto/hai.passwd pc
for u in gateway P1 P2 P3; do sudo mosquitto_passwd /etc/mosquitto/hai.passwd "$u"; done
sudo chown root:mosquitto /etc/mosquitto/hai.passwd
sudo chmod 640 /etc/mosquitto/hai.passwd
sudo install -m 644 hai.acl /etc/mosquitto/hai.acl
sudo install -m 644 mosquitto.conf.example /etc/mosquitto/conf.d/hai.conf
sudo systemctl enable mosquitto
sudo systemctl restart mosquitto
sudo systemctl status mosquitto --no-pager
python3 -m venv .venv
.venv/bin/pip install paho-mqtt==2.2.0
umask 077
cp -n pi.local.example pi.local
nano pi.local
.venv/bin/python gateway.py
```

Enter the gateway password in pi.local. Leave the gateway running. Check from a second Pi terminal with `sqlite3 ~/hai-gateway/hai.sqlite 'select topic,count(*),max(pi_epoch_ns) from packets group by topic;'`. It commits each received input and output before forwarding board responses. The SQLite WAL persists across process restarts. QoS 0 has no guaranteed delivery or backfill during downtime.

## Identify, configure and flash on Ubuntu

Close serial monitors. Only connect the intended CP210x boards for probing. A probe resets each matching board without writing flash. Check dialout with `id -nG`. If missing, run `sudo usermod -aG dialout "$USER"` and log out and in again. The observed bridges share serial 0001, so identify by physical path and chip ID. Recheck after any reconnection.

```bash
source env.sh
lsusb
ls -l /dev/serial/by-path/
./probe.sh
umask 077
cp -n pc.local.example pc.local
nano pc.local
for p in P1 P2 P3; do
  cp -n firmware/secrets.h.example "firmware/$p/secrets.h"
  nano "firmware/$p/secrets.h"
done
```

Enter the Pi IP, pc password and three distinct six-digit lowercase hex chip IDs in pc.local, dropping the leading 0x00 from esptool. Label the physical boards. Each secrets.h takes Wi-Fi SSID, Wi-Fi password, Pi IPv4 address and the matching P1, P2 or P3 broker password. Use valid C string escaping. Without secrets a one-argument build compiles placeholders only. To upload, choose the detected port that matches the role. The script checks the port and chip ID, uploads, then runs verify_flash. A mismatch or failed verification requires investigation before accepting a board.

```bash
for p in P1 P2 P3; do ./build.sh "$p" || break; done
for p in P1 P2 P3; do
  read -rp "Verified port path for $p: " port
  ./build.sh "$p" "$port" || break
done
source .venv/bin/activate
python replay.py --mode real --file hai-train1.csv --count 60
python replay.py --mode real --file hai-test1.csv --start 1400 --count 500
```

Check the printed run directory. For a clean 60-row transport check expect 180 accepted packets, no missing, late or invalid events, distinct chips in metadata and matching Pi logs. Inspect packets.jsonl per station. A completed script alone does not establish hardware success. USB provides power and flashing only. Keep the broker ACL in place. Chip IDs aid association but are not cryptographic proof of identity.

## Protocol and measurements

|Station and service|CSV measurement|Unit used|Absolute tolerance|
|---|---|---|---|
|P1 boiler heat-exchanger outlet temperature|P1_TIT01|°C|0.25|
|P2 turbine speed probe|P2_SIT01|rpm|25|
|P3 upper tank level|P3_LIT01|raw counts|200|

See the [HAI technical guide](https://github.com/icsdataset/hai/blob/master/hai_dataset_technical_details.pdf), tag entries 42, 58 and 73. The guide describes P3 level as 0–90 percent. HAI 23.05 test1 begins at 13539, so no unverified percent conversion is applied. Each CSV has 86 fields plus timestamp. All other fields including P4 HIL and x-prefixed internal variables stay offline on the PC. No P4 service is declared.

The PC publishes run UUID, sequence, source timestamp and one numeric measurement separated by pipes to hai/in/P1, P2 or P3 on the Pi. Each device stores 16 frames in volatile RAM and returns the six-digit chip ID plus a pipe and the exact cached frame on hai/out/STATION. The Pi logs then forwards to hai/rx/STATION. A 160-byte input plus 7-byte prefix and up to 17 bytes of MQTT framing and topic fits 256 bytes. No label is in a frame. Receiver checks station, chip, run, issued sequence and exact echo. It accepts the first valid packet only if newer than the held sequence. Old arrivals never refresh state. Duplicate and late counters can overlap. A packet unseen two recorded seconds after the final query is missing.

Live PC arrival uses monotonic callback time. Availability is the dequeue and validation phase at the receiver. All PC relative times use recorded seconds from a monotonic origin scaled by speed. Pi Unix nanoseconds and local monotonic nanoseconds are independent. Do not subtract clocks across hosts. Each query targets row time +0.5 s. Real scheduling can slip and states.jsonl records query and decision times. Fake timing assigns arrival at +0.05 and availability 0.01 later, with deterministic fault overrides. Fake decisions use query time and omit CPU latency even when paced. No sequence mixes absolute HAI dates and live clocks.

## State model and offline scoring

[Amazon Chronos-T5-Tiny](https://huggingface.co/amazon/chronos-t5-tiny/tree/29d808298f1a62493e7b9a5e08529d0d930fa189) uses 8,394,496 parameters. twin.py performs mean scaling, uniform numeric tokenization, EOS and deterministic one-step numeric median decoding with Transformers. Each channel uses up to 32 receiver readings independently with masked gaps. The baseline predicts the last observed value. Forecasts are next_state in P1/P2/P3 order. security separately compares current received values with the preceding forecast. Any absolute residual above the table limit triggers attack when all three comparisons exist. Otherwise the decision is no attack if all are within limits, or insufficient evidence if any comparison is missing. Eight initial decisions abstain. Limits are illustrative research settings, not calibrated operating bounds.

The model receives only numeric history. Labels are joined offline after replay. windows.py uses labels to choose evaluation slices externally. Input separation is enforced by code interfaces, not OS isolation. [dt-fidelity](https://github.com/CEISCA-VT/dt-fidelity/tree/2e58207d03a62f331ea00131779bc0535b07c1d1) 0.1.0 runs unchanged on accepted values and their availability. Each service compares the newest receiver-held measurement against the current offline record at query phase. Lost values remain unavailable. Maximum age is 0.75 recorded seconds. Package defaults require 95% observability and 80% satisfaction. Physical and freshness fractions use observable samples. Coverage uses all eligible samples. Null means no observable comparisons. This measures telemetry fidelity to recorded data, distinct from forecast MAE. HAI readings may themselves be affected by attacks. Labels describe intervals and do not establish independent physical truth. Replaying a fixed trajectory cannot demonstrate a physical mitigation effect.
