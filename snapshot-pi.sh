#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
: "${PI_SSH_KEY:?Set PI_SSH_KEY to your Pi SSH private-key path}"
: "${PI_SSH_DEST:?Set PI_SSH_DEST to user@Pi-address}"
mkdir -p .lab
ssh -i "$PI_SSH_KEY" "$PI_SSH_DEST" 'cd ~/hai-gateway; .venv/bin/python - <<"PY"
import sqlite3
src = sqlite3.connect("hai.sqlite")
dst = sqlite3.connect("validation.sqlite")
src.backup(dst)
dst.close()
src.close()
PY'
scp -i "$PI_SSH_KEY" "$PI_SSH_DEST":hai-gateway/validation.sqlite .lab/pi-validation.sqlite
.venv/bin/python verify_hardware.py results/pi .lab/pi-validation.sqlite
