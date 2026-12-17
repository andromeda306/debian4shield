#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
missing=0
for cmd in git curl make gcc aarch64-linux-gnu-gcc bc flex bison dtc fdtget \
  mkimage mkbootimg unpack_bootimg mmdebstrap qemu-aarch64 depmod mke2fs \
  e2fsck debugfs ssh-keygen unshare newuidmap; do
  if ! command -v "$cmd" >/dev/null; then
    echo "MISSING: $cmd"
    missing=1
  fi
done
echo "Profile: Debian $DEBIAN_SUITE arm64; root=$SYSTEM_ROOT; Wi-Fi=$DEBIAN_WIFI; Jellyfin=$DEBIAN_JELLYFIN"
echo "This workflow builds files only. Windows handles future Fastboot operations."
if [[ ! -e /proc/sys/fs/binfmt_misc/qemu-aarch64 ]]; then
  echo "NOTICE: ARM64 binfmt handler absent; foreign bootstrap must be configured before rootfs build."
fi
exit "$missing"
