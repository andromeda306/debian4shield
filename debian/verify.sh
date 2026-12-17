#!/usr/bin/env bash
# Local validation only. No network, VM launch, live SSH or device operations.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
bash debian/test.sh
python3 -m compileall -q debian/shield_build debian/web-console
if [[ ${1:-} == --payloads ]]; then
  python3 debian/check-headless-payload.py
  python3 -O debian/check-gpu-payload.py
  python3 -O debian/check-decoder-payload.py
  python3 -O debian/check-poweroff-payload.py
elif [[ $# != 0 ]]; then
  echo 'usage: debian/verify.sh [--payloads]' >&2
  exit 64
fi
