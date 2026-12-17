#!/bin/bash
set -eu
cd "$(dirname "$0")"
nmcli -t -f NAME con show --active | grep -qx HAI-Station || nmcli con up HAI-Station
systemctl --user is-active --quiet hai-broker || systemd-run --user --collect --unit=hai-broker --working-directory="$PWD" --setenv="LD_LIBRARY_PATH=$PWD/.lab/broker/usr/lib/x86_64-linux-gnu" "$PWD/.lab/broker/usr/sbin/mosquitto" -c "$PWD/.lab/broker.conf"
sleep 1
systemctl --user is-active --quiet hai-gateway || systemd-run --user --collect --unit=hai-gateway --working-directory="$PWD" --property=Restart=on-failure --property=RestartSec=3 "$PWD/.venv/bin/python" gateway.py
