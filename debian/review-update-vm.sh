#!/usr/bin/env bash
# Run ONLY in the disposable image-test VM. Never a physical-disk updater.
set -euo pipefail
[[ $(id -u) == 0 && $(uname -m) == aarch64 && -f /etc/shield/admin-user ]] || exit 1
grep -aq 'linux,dummy-virt' /proc/device-tree/compatible || { echo 'Disposable QEMU virt only' >&2; exit 1; }
[[ -f /tmp/debian.sources && -f /tmp/shield-web-console-addon.tar.gz ]] || exit 1
mkdir -p /var/tmp/shield-update-review /tmp/shield-web-console
LC_ALL=C dpkg-query -W | LC_ALL=C sort > /var/tmp/shield-update-review/before.tsv
install -m 644 /tmp/debian.sources /etc/apt/sources.list.d/debian.sources
install -m 644 /tmp/80-shield-minimal /etc/apt/apt.conf.d/80-shield-minimal
truncate -s 0 /etc/apt/sources.list
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get -y --no-remove -o Dpkg::Options::=--force-confold full-upgrade
tar -xzf /tmp/shield-web-console-addon.tar.gz -C /tmp/shield-web-console
bash /tmp/shield-web-console/install-web-console.sh --install
apt-mark manual python3
# Remove ONLY the old console's Debian framework packages in this isolated VM.
# Dependencies of unrelated applications must not be removed by this experiment.
old=(python3-aiohttp python3-aiohappyeyeballs python3-aiosignal python3-async-timeout
     python3-attr python3-frozenlist python3-idna python3-multidict python3-propcache python3-yarl)
apt-get -s purge "${old[@]}" > /var/tmp/shield-update-review/purge-plan.txt
python3 - "${old[@]}" <<'PY'
from pathlib import Path
import sys
allowed = set(sys.argv[1:])
for line in Path('/var/tmp/shield-update-review/purge-plan.txt').read_text().splitlines():
    fields = line.split()
    if fields and fields[0] in {'Remv', 'Purg'}:
        assert fields[1] in allowed, 'Unexpected removal: ' + line
PY
apt-get -y --no-auto-remove purge "${old[@]}"
PYTHONPATH=/usr/local/lib/shield-web-console/python python3 -c 'import aiohttp; print(aiohttp.__version__, aiohttp.__file__)'
systemctl restart shield-web-console
systemctl is-enabled shield-web-console
systemctl show shield-web-console -p User -p ActiveState -p NRestarts -p MemoryCurrent
apt-get -s --no-remove full-upgrade > /var/tmp/shield-update-review/remaining-updates.txt
dpkg --audit
df -h /
