#!/usr/bin/env bash
# Sourced after shared hardware config.sh and config.local.sh by the Debian workflow.
# Deliberately supports external storage only.
SYSTEM_ROOT=PARTLABEL=darcy-root
# Actual device revision and authenticated matching stock recovery header.
BOARD_COMPATIBLE=nvidia,p2894-0050-a04
SYSTEM_DTS_SOURCE="$ROOT/debian/dts/darcy-a04-system.dts"
UBOOT_EXTRA_PATCH_DIR="$ROOT/debian/patches/u-boot"
DEBIAN_BOOT_PROFILE=${DEBIAN_BOOT_PROFILE:-supported-poweroff-test}
BOOTIMG_ARGS=(
  --header_version 1 --pagesize 2048
  --os_version 11.0.0 --os_patch_level 2026-01
  --base 0 --kernel_offset 0x00991680 --ramdisk_offset 0x01989680 --tags_offset 0x00989780
)
WIFI_COUNTRY=PL
DEBIAN_SUITE=trixie
DEBIAN_HOSTNAME=shield
DEBIAN_ADMIN=shield
DEBIAN_TIMEZONE=${DEBIAN_TIMEZONE:-UTC}
DEBIAN_ACCESS_MODE=bringup
DEBIAN_INITIAL_PASSWORD=shield
# Wi-Fi defaults on and requires the inspected Darcy firmware triplet.
# DEBIAN_WIFI=no selects a wired-only build without that dependency.
DEBIAN_WIFI=yes
DEBIAN_WIFI_FIRMWARE_DIR="$ROOT/device-info/wifi-firmware"
DEBIAN_JELLYFIN=yes
# Optional built HEVC sidecar. No download or driver activation is implicit.
DEBIAN_HEVC_RUNTIME_ADDON=${DEBIAN_HEVC_RUNTIME_ADDON:-}
DEBIAN_HEVC_USE_FOR_JELLYFIN=${DEBIAN_HEVC_USE_FOR_JELLYFIN:-no}
DEBIAN_SAMBA=yes
DEBIAN_IMAGE_MIN_MIB=4096
DEBIAN_OUTPUT_DIR=${DEBIAN_OUTPUT_DIR:-"$ROOT/build/debian"}
# Supported-kernel experiment: one version pin for source, build and payload.
DEBIAN_CANDIDATE_VERSION=7.3.3
if [[ -f $ROOT/debian/config.local.sh ]]; then
  source "$ROOT/debian/config.local.sh"
fi
[[ $SYSTEM_ROOT == PARTLABEL=darcy-root ]] || die "Debian supports external USB root only"
[[ $DEBIAN_OUTPUT_DIR == "$ROOT"/build/* && $(realpath -m "$DEBIAN_OUTPUT_DIR") == "$DEBIAN_OUTPUT_DIR" ]] || die "artifact output must be a real directory inside build/"
[[ $DEBIAN_SUITE == trixie ]] || die "this profile supports Debian 13 (trixie) only"
[[ $DEBIAN_CANDIDATE_VERSION =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "candidate kernel must be a stable x.y.z release"
DEBIAN_CANDIDATE_SOURCE="$ROOT/build/update-review/kernel/linux-$DEBIAN_CANDIDATE_VERSION"
DEBIAN_CANDIDATE_BUILD="$ROOT/build/linux-candidate-$DEBIAN_CANDIDATE_VERSION"
[[ $DEBIAN_ADMIN =~ ^[a-z_][a-z0-9_-]{0,31}$ && $DEBIAN_ADMIN != root ]] || die "invalid Debian administrator"
[[ $DEBIAN_HOSTNAME =~ ^[a-z0-9][a-z0-9-]{0,62}$ ]] || die "invalid hostname"
[[ $DEBIAN_TIMEZONE =~ ^[A-Za-z_+-]+(/[A-Za-z0-9_+-]+)*$ ]] || die "invalid timezone"
[[ $WIFI_COUNTRY =~ ^[A-Z]{2}$ ]] || die "invalid Wi-Fi country"
for option in "$DEBIAN_WIFI" "$DEBIAN_JELLYFIN" "$DEBIAN_SAMBA" "$DEBIAN_HEVC_USE_FOR_JELLYFIN"; do
  [[ $option == yes || $option == no ]] || die "feature switches must be yes or no"
done
[[ $DEBIAN_HEVC_USE_FOR_JELLYFIN == no || -n $DEBIAN_HEVC_RUNTIME_ADDON ]] || die "selecting the HEVC adapter requires its built addon"
[[ $DEBIAN_ACCESS_MODE == bringup || $DEBIAN_ACCESS_MODE == key-only ]] || die "access mode must be bringup or key-only"
DEBIAN_WEB_CONSOLE=${DEBIAN_WEB_CONSOLE:-$([[ $DEBIAN_ACCESS_MODE == bringup ]] && echo yes || echo no)}
[[ $DEBIAN_WEB_CONSOLE == yes || $DEBIAN_WEB_CONSOLE == no ]] || die "web console switch must be yes or no"
[[ -n $DEBIAN_INITIAL_PASSWORD && $DEBIAN_INITIAL_PASSWORD != *:* && $DEBIAN_INITIAL_PASSWORD != *$'\n'* ]] || die "invalid initial password"
[[ $DEBIAN_IMAGE_MIN_MIB =~ ^[1-9][0-9]{0,5}$ ]] || die "invalid minimum image size"
if [[ $DEBIAN_JELLYFIN == yes ]]; then
  ((DEBIAN_IMAGE_MIN_MIB >= 4096)) || die "Jellyfin images need at least 4096 MiB"
fi
if [[ $DEBIAN_WIFI == no ]]; then
  VENDOR_FIRMWARE=()
else
  VENDOR_FIRMWARE=(
    "fw_bcmdhd.bin|brcm/brcmfmac4354-sdio.bin"
    "nvram_darcy_a00.txt|brcm/brcmfmac4354-sdio.txt"
    "bcmdhd_clm_darcy.blob|brcm/brcmfmac4354-sdio.clm_blob"
  )
fi
VENDOR_FIRMWARE_DIR="$DEBIAN_WIFI_FIRMWARE_DIR"
# One table owns DT variant and kernel family. Derive all paired paths below.
family=legacy
case $DEBIAN_BOOT_PROFILE in
  system) variant=system; suffix= ;;
  diagnostic) variant=debug; suffix=debug ;;
  terminal) variant=terminal; suffix=terminal ;;
  supported-terminal) variant=terminal; suffix=$DEBIAN_BOOT_PROFILE; family=candidate ;;
  supported-headless) variant=headless; suffix=$DEBIAN_BOOT_PROFILE; family=candidate ;;
  supported-gpu-test) variant=gpu-test; suffix=$DEBIAN_BOOT_PROFILE; family=candidate ;;
  supported-decoder-test) variant=decoder-test; suffix=$DEBIAN_BOOT_PROFILE; family=decoder ;;
  supported-poweroff-test) variant=poweroff-test; suffix=$DEBIAN_BOOT_PROFILE; family=poweroff ;;
  supported-vic-test) variant=vic-test; suffix=$DEBIAN_BOOT_PROFILE; family=vic ;;
  supported-vic-server) variant=vic-server; suffix=$DEBIAN_BOOT_PROFILE; family=vic ;;
  supported-vic-bootfb-test) variant=vic-bootfb-test; suffix=$DEBIAN_BOOT_PROFILE; family=vic ;;
  *) die "unknown Debian boot profile: $DEBIAN_BOOT_PROFILE" ;;
esac
SYSTEM_DTS_SOURCE="$ROOT/debian/dts/darcy-a04-$variant.dts"
if [[ -n $suffix ]]; then
  SYSTEM_PAYLOAD_OUTPUT_DIR="$ROOT/build/system-$suffix"
  SYSTEM_PAYLOAD_FIT_NAME="darcy-$suffix.itb"
fi
SYSTEM_BOOTARGS_APPEND=
if [[ $variant == terminal ]]; then
  SYSTEM_BOOTARGS_APPEND=$(python3 "$ROOT/debian/terminal-bootargs.py")
fi
case $family in
  legacy)
    DEBIAN_KERNEL_BUILDER="$ROOT/scripts/11-build-kernel.sh"
    DEBIAN_MODULES_STAGE="$ROOT/build/debian-modules"
    ;;
  candidate)
    SYSTEM_KERNEL_SOURCE="$DEBIAN_CANDIDATE_SOURCE"
    SYSTEM_KERNEL_BUILD="$DEBIAN_CANDIDATE_BUILD"
    DEBIAN_KERNEL_BUILDER="$ROOT/debian/build-kernel-candidate.sh"
    DEBIAN_MODULES_STAGE="$ROOT/build/debian-modules-supported"
    ;;
  decoder|poweroff|vic)
    research=decoder-research
    [[ $family != poweroff ]] || research=shutdown-research
    [[ $family != vic ]] || research=vic-research
    SYSTEM_KERNEL_SOURCE="$ROOT/build/$research/kernel-candidate/source"
    SYSTEM_KERNEL_BUILD="$ROOT/build/$research/kernel-candidate/build"
    DEBIAN_KERNEL_BUILDER="$ROOT/debian/build-$family-kernel.sh"
    DEBIAN_MODULES_STAGE="$ROOT/build/debian-modules-$family"
    ;;
esac
# Rootfs modules and boot payload always use the same selected build.
DEBIAN_ROOTFS_KERNEL_SOURCE=${SYSTEM_KERNEL_SOURCE:-$ROOT/vendor/linux}
DEBIAN_ROOTFS_KERNEL_BUILD=${SYSTEM_KERNEL_BUILD:-$ROOT/build/linux}
