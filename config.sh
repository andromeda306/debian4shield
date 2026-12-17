# Pinned inputs for every script in scripts/. Bump a pin here and nowhere else.
# Sourced by scripts/lib.sh; not meant to be run.

# Target: NVIDIA Shield TV 2017, board P2894.
SHIELD_PRODUCT=darcy

# Matching stock recovery provenance and restoration limits: debian/STOCK_RECOVERY.md.
RECOVERY_VERSION=9.2.4

# Debian profile supplies the authenticated matching Android boot header.
BOOTIMG_ARGS=(
  --header_version 1 --pagesize 2048
  --os_version 11.0.0 --os_patch_level 2026-01
  --base 0 --kernel_offset 0x00991680 --ramdisk_offset 0x01989680 --tags_offset 0x00989780
)

# What cboot accepts (fastboot getvar on darcy, bootloader 32.00.2019.50):
# "fastboot boot" downloads at most 32 MiB, and the boot and recovery
# partitions hold 0x1980000 bytes (25.5 MiB). Every boot image must fit the
# partition, so U-Boot + FIT payload stay under 25.5 MiB.
FASTBOOT_MAX_DOWNLOAD=$((0x2000000))
BOOTIMG_MAX_SIZE=$((0x1980000))

# Size of the dummy ramdisk in a probe boot image (scripts/06 --probe). The
# default is about the largest FIT payload that still fits BOOTIMG_MAX_SIZE;
# override it in the environment to probe cboot with a smaller ramdisk.
PROBE_RAMDISK_SIZE=${PROBE_RAMDISK_SIZE:-$((24 * 1024 * 1024))}

# Third-party sources, fetched into vendor/<name> by scripts/03-fetch-sources.sh.
# Format: name|git url|commit
SOURCES=(
  # NVIDIA's downstream darcy device trees (hardware reference), as mirrored by LineageOS
  "lineage-t210-foster|https://github.com/LineageOS/android_hardware_nvidia_platform_t210_foster|df8bb6647ef9535f5fedf89f9c1850deaf433465"
  "lineage-t210-common|https://github.com/LineageOS/android_hardware_nvidia_platform_t210_common|66dbf4e2fd9689217c94e713b2cec004a02af759"
  # LineageOS SHIELD boot chain: cboot -> this U-Boot -> kernel, plus the device configs that build it
  "lineage-u-boot|https://github.com/LineageOS/android_hardware_nvidia_u-boot|0b3cd412eadc0c7ec321eb410d8701fa19854839"
  "lineage-device-foster|https://github.com/LineageOS/android_device_nvidia_foster|aa1bf701c00a4febfd64a91ddc82b4a5af600b53"
  "lineage-device-t210-common|https://github.com/LineageOS/android_device_nvidia_t210-common|c2c9cd3f3c3971af110a2a4d2cd7878b74fdec6d"
  # Legacy Linux hardware baseline (v7.2.11); Debian profiles select newer kernels.
  "linux|https://github.com/gregkh/linux|a2de78ee6ed8bf8cd99d177c74865a6e8c3cb6ea"
)

# Firmware the payload's kernel loads, from upstream repositories at pinned
# commits. scripts/12 fetches each file into vendor/firmware/<repo>/, checks
# its sha256 and puts it in the initramfs under /lib/firmware.
# Format: name|git url|commit
FIRMWARE_REPOS=(
  "linux-firmware|https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git|2627913c0f298b6b2f4206e3bdabec5ed90c9a52"
  "wireless-regdb|https://git.kernel.org/pub/scm/linux/kernel/git/wens/wireless-regdb.git|389b9b702cf9018e9a9078ccc4fa8eaae2e054e3"
)
# Format: repo|path|sha256
FIRMWARE=(
  # Microcode of the XUSB (USB host) controller
  "linux-firmware|nvidia/tegra210/xusb.bin|941873a6a70993b5c40a608cedc4608c281458c11949092d4bce125b96a92025"
  # PHY patch for the RTL8168g Ethernet chip (r8169, XID 4c0)
  "linux-firmware|rtl_nic/rtl8168g-2.fw|f878ec719f78e0b104bc73362a9862611858bec893f58a1b3b289a0a57d71d25"
  # Wi-Fi regulatory database (cfg80211) and its signature
  "wireless-regdb|regulatory.db|7e236caecd939c8ec98be4870bf30422f28ffef2565a38aaaa2d9ddabd0c2641"
  "wireless-regdb|regulatory.db.p7s|50332f0db09b8bcc719235ec4985c27377f2cc2f42abb7b5dcf951866c5a888a"
)

# Debian profile supplies the reviewed Wi-Fi firmware list and source directory.
VENDOR_FIRMWARE=()

# Debian supports external USB root only.
SYSTEM_ROOT=PARTLABEL=darcy-root

# The Wi-Fi regulatory domain (ISO 3166 country code), set by the kernel
# itself (cfg80211.ieee80211_regdom); the image has no iw for a userspace helper
WIFI_COUNTRY=PL

# Target board revision.
BOARD_COMPATIBLE=nvidia,p2894-0050-a04
