#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
source env.sh
p=${1:?P1 P2 or P3}
[[ $p =~ ^P[123]$ ]] || exit 2
inc="$base/$p"
mkdir -p "$inc"
cp firmware/node.h "$inc/"
if [[ -e firmware/$p/secrets.h ]]; then
  cp firmware/$p/secrets.h "$inc/"
else
  [[ $# == 1 ]] || { echo 'Missing secrets.h'; exit 2; }
  cp firmware/secrets.h.example "$inc/secrets.h"
  echo "Compile only with placeholders"
fi
fqbn=esp8266:esp8266:nodemcuv2
arduino-cli compile --jobs 6 --fqbn "$fqbn" --build-property "compiler.cpp.extra_flags=-I$inc" --build-path "$inc/build" firmware/"$p"
if [[ $# == 2 ]]; then
  [[ -c "$2" ]] && arduino-cli board list --format json | python3 -c 'import sys,json,os; assert any(os.path.realpath(d["port"]["address"])==os.path.realpath(sys.argv[1]) for d in json.load(sys.stdin)["detected_ports"])' "$2" || exit 3
  if grep -q REPLACE "$inc/secrets.h"; then echo 'Set credentials first'; exit 4; fi
  tools="$base/data/packages/esp8266/hardware/esp8266/3.1.2/tools"
  esp=(python3 "$tools/esptool/esptool.py" --chip esp8266 --port "$2")
  export PYTHONPATH="$tools/pyserial"
  chip=$("${esp[@]}" chip_id | sed -n 's/^Chip ID: 0x00\([a-f0-9]\{6\}\)$/\1/p')
  expected=$(python3 -c 'import json,sys;print(json.load(open("pc.local"))["chips"][sys.argv[1]])' "$p")
  [[ -n "$chip" && "$chip" == "$expected" ]] || { echo "Chip mismatch for $p"; exit 5; }
  arduino-cli upload -p "$(realpath "$2")" --fqbn "$fqbn" --input-dir "$inc/build" firmware/"$p"
  "${esp[@]}" verify_flash 0x0 "$inc/build/$p.ino.bin"
fi
