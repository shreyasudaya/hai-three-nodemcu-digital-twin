#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
source env.sh
arduino-cli version
if [[ ! -f "$ARDUINO_CONFIG_FILE" ]]; then
  arduino-cli config init --dest-file "$ARDUINO_CONFIG_FILE"
fi
url=https://arduino.esp8266.com/stable/package_esp8266com_index.json
if ! arduino-cli config dump | grep -Fq "$url"; then
  arduino-cli config add board_manager.additional_urls "$url"
fi
arduino-cli core update-index
arduino-cli core install esp8266:esp8266@3.1.2
arduino-cli lib install PubSubClient@2.8.0
arduino-cli core list
arduino-cli lib list
python3 -m venv .venv
.venv/bin/pip install torch==2.16.0+cpu --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r requirements.txt
mkdir -p .model .data
for f in config.json generation_config.json model.safetensors; do
  curl -fLsS --retry 3 "https://huggingface.co/amazon/chronos-t5-tiny/resolve/29d808298f1a62493e7b9a5e08529d0d930fa189/$f" -o ".model/$f"
done
sha256sum -c MODEL.sha256
if ! sha256sum -c SHA256SUMS; then
  tmp=$(mktemp -d)
  GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/icsdataset/hai.git "$tmp/hai"
  GIT_LFS_SKIP_SMUDGE=1 git -C "$tmp/hai" checkout 2a814cebc9a66b06c9e5cd545e2d72e65d383737
  if git -C "$tmp/hai" lfs pull -I 'hai-23.05/*'; then
    cp -r "$tmp/hai/hai-23.05" .data/
  else
    curl -fLsS --retry 3 https://www.kaggle.com/api/v1/datasets/download/icsdataset/hai-security-dataset -o "$tmp/hai.zip"
    unzip -oq "$tmp/hai.zip" 'hai-23.05/*' -d .data
  fi
fi
sha256sum -c SHA256SUMS
for p in P1 P2 P3; do ./build.sh "$p"; done
.venv/bin/python -m unittest -v
