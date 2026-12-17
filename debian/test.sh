#!/usr/bin/env bash
# Behavioral tests use temporary files, fakeroot, and optionally PRoot. No device.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
mkdir -p build/web-console
export PYTHONPATH="$root/debian${PYTHONPATH:+:$PYTHONPATH}"
if [[ -d $root/build/web-console/python/aiohttp ]]; then
  export PYTHONPATH="$root/build/web-console/python${PYTHONPATH:+:$PYTHONPATH}"
fi
local_tools="$root/build/host-tools/root/usr"
if [[ -d $local_tools ]]; then
  export PATH="$local_tools/bin:$local_tools/sbin:$PATH"
  export LD_LIBRARY_PATH="$local_tools/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
if command -v shellcheck >/dev/null; then
  # Dynamic profile sourcing and hook strings are intentional.
  shellcheck -e SC1091,SC2034,SC2016 debian/*.sh debian/overlay/usr/local/sbin/*
fi
for script in debian/*.sh debian/overlay/usr/local/sbin/*; do bash -n "$script"; done
python3 -m unittest discover -s debian/tests -v
