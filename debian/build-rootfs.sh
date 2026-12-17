#!/usr/bin/env bash
# Produces a root-owned tar archive and ext4 image in build/debian only.
# mmdebstrap needs functioning user namespaces + uidmap + ARM64 binfmt.
source "$(dirname "$0")/lib.sh"
need mmdebstrap depmod
[[ ${1:-} == --build ]] || die "usage: debian/build-rootfs.sh --build [--native-root]"
bash "$DEBIAN_DIR/prepare-runtime-helpers.sh"
if [[ $DEBIAN_WIFI == yes ]]; then
  for entry in "${VENDOR_FIRMWARE[@]}"; do
    [[ -s $DEBIAN_WIFI_FIRMWARE_DIR/${entry%%|*} ]] || die "missing Darcy Wi-Fi firmware; prepare it or explicitly select DEBIAN_WIFI=no"
  done
fi
if [[ $DEBIAN_WEB_CONSOLE == yes ]]; then
  [[ -s $ROOT/build/web-console/addon/usr/local/lib/shield-web-console/static/ghostty-vt.wasm ]] ||
    die "run python3 debian/prepare-web-console.py before building a web-console image"
fi
"$DEBIAN_DIR/check-kernel.sh"
[[ $DEBIAN_ROOTFS_KERNEL_BUILD == "$DEBIAN_CANDIDATE_BUILD" || ${DEBIAN_ALLOW_BASELINE:-no} == yes ]] ||
  die "baseline kernel is comparison-only; export DEBIAN_BOOT_PROFILE=supported-terminal (or explicitly DEBIAN_ALLOW_BASELINE=yes for a comparison)"
mode=unshare
if [[ ${2:-} == --native-root ]]; then
  [[ $(id -u) == 0 && $(dpkg --print-architecture) == arm64 ]] ||
    die "--native-root requires an ARM64 root environment, such as the test VM"
  mode=root
else
  [[ $# == 1 ]] || die "unknown rootfs build option"
  [[ -e /proc/sys/fs/binfmt_misc/qemu-aarch64 ]] ||
    die "ARM64 binfmt is not registered; configure qemu-user-binfmt in an ordinary WSL terminal"
  unshare --map-auto --map-root-user true ||
    die "subordinate UID/GID mapping unavailable; run from a configured ordinary WSL terminal"
fi
out="$DEBIAN_OUTPUT_DIR"
mkdir -p "$out"
[[ ! -e $out/rootfs.tar && ! -e $out/rootfs.img ]] || die "outputs already exist; archive them before rebuilding"
packages=systemd-sysv,systemd-timesyncd,systemd-resolved,udev,dbus,openssh-server,sudo,ca-certificates,locales,tzdata,iproute2,iputils-ping,ethtool,e2fsprogs,kmod,less,nftables,mount,util-linux,logrotate
[[ $DEBIAN_WIFI == no ]] || packages+=,iwd,iw,firmware-brcm80211
[[ $DEBIAN_JELLYFIN == no ]] || packages+=,extrepo
[[ $DEBIAN_WEB_CONSOLE == no ]] || packages+=,python3
[[ $DEBIAN_SAMBA == no ]] || packages+=,samba,samba-common-bin,python3
# policy-rc.d is installed before package configuration, so services never run
# in the build chroot. APT's normal signature verification remains enabled.
mmdebstrap --mode="$mode" --architectures=arm64 --variant=minbase --components=main,non-free-firmware \
  --include="$packages" \
  --essential-hook='mkdir -p "$1/usr/sbin"; printf "#!/bin/sh\nexit 101\n" > "$1/usr/sbin/policy-rc.d"; chmod 755 "$1/usr/sbin/policy-rc.d"' \
  --customize-hook="$DEBIAN_DIR/customize-rootfs.sh" \
  --format=tar "$DEBIAN_SUITE" "$out/rootfs.tar.partial" \
  "deb https://deb.debian.org/debian trixie main non-free-firmware" \
  "deb https://deb.debian.org/debian trixie-updates main non-free-firmware" \
  "deb https://security.debian.org/debian-security trixie-security main non-free-firmware"
mv "$out/rootfs.tar.partial" "$out/rootfs.tar"
"$DEBIAN_DIR/make-rootfs-image.sh"
