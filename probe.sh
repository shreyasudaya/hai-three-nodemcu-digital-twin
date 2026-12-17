#!/bin/bash
set -eu
cd "$(dirname "$0")"
source env.sh
arduino-cli board list
tools="$base/data/packages/esp8266/hardware/esp8266/3.1.2/tools"
shopt -s nullglob
for port in /dev/ttyUSB*; do
  info=$(udevadm info --query=property --name="$port")
  grep -qx 'ID_VENDOR_ID=10c4' <<< "$info" || continue
  grep -qx 'ID_MODEL_ID=ea60' <<< "$info" || continue
  echo "$port"
  grep '^ID_PATH=' <<< "$info"
  PYTHONPATH="$tools/pyserial" python3 "$tools/esptool/esptool.py" --chip esp8266 --port "$port" chip_id
done
