#!/usr/bin/env bash
# Run as root ONLY inside the disposable native ARM64 image-test VM.
# Exports an APT-generated package delta; no device/host package operations.
set -euo pipefail
[[ $(id -u) == 0 && $(uname -m) == aarch64 && -f /etc/shield/admin-user ]] || exit 1
out=/var/tmp/shield-wifi-layer
mkdir -p "$out"
if [[ ! -f $out/before.tsv ]]; then
  LC_ALL=C dpkg-query -W | LC_ALL=C sort > "$out/before.tsv"
fi
LC_ALL=C sort -o "$out/before.tsv" "$out/before.tsv"
if [[ -f /etc/apt/sources.list ]]; then
  sed -i '/^deb /{/non-free-firmware/!s/ main$/ main non-free-firmware/;}' /etc/apt/sources.list
fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends iwd iw firmware-brcm80211
test -z "$(dpkg --audit)"
LC_ALL=C dpkg-query -W | LC_ALL=C sort > "$out/after.tsv"
LC_ALL=C comm -13 "$out/before.tsv" "$out/after.tsv" | cut -f1 > "$out/changed-packages.txt"
{
  while read -r package; do dpkg-query -L "$package"; done < "$out/changed-packages.txt"
  echo /var/lib/dpkg/status
  find /var/lib/dpkg/info /var/lib/dpkg/triggers -type f -o -type l
  echo /etc/apt/sources.list
} | sed 's|^/||; s|/\.$||' | sort -u > "$out/files.txt"
tar --no-recursion --ignore-failed-read --numeric-owner -C / -cf "$out/layer.tar" -T "$out/files.txt"
sha256sum "$out/layer.tar" > "$out/SHA256SUMS"
echo 'APT layer prepared at /var/tmp/shield-wifi-layer'
