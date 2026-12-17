#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
cfg=${SHIELD_KERNEL_CONFIG:-"$DEBIAN_ROOTFS_KERNEL_BUILD/.config"}
[[ -f $cfg ]] || die "build the kernel first"
# No userspace /init loads modules before the kernel mounts the USB root.
for opt in ARM64 ARCH_TEGRA ARCH_TEGRA_210_SOC BLK_DEV_INITRD RD_GZIP \
  DEVTMPFS DEVTMPFS_MOUNT USB USB_XHCI_HCD USB_XHCI_TEGRA USB_STORAGE \
  SCSI BLK_DEV_SD EXT4_FS EFI_PARTITION PHY_TEGRA_XUSB PINCTRL_TEGRA_XUSB \
  PINCTRL_TEGRA210 GPIO_TEGRA I2C_TEGRA MFD_MAX77620 REGULATOR_MAX77620 \
  REGULATOR_FIXED_VOLTAGE PCI_TEGRA TMPFS PROC_FS SYSFS \
  CGROUPS INOTIFY_USER SIGNALFD TIMERFD EPOLL UNIX R8169 TEGRA_WATCHDOG; do
  grep -qx "CONFIG_$opt=y" "$cfg" || die "CONFIG_$opt must be built in"
done
if [[ $DEBIAN_WIFI == yes ]]; then
  for opt in BRCMFMAC CFG80211 RFKILL CRYPTO_USER_API_HASH CRYPTO_USER_API_SKCIPHER \
    CRYPTO_AES CRYPTO_DES CRYPTO_CBC CRYPTO_ECB CRYPTO_CMAC CRYPTO_HMAC CRYPTO_MD5 \
    CRYPTO_SHA1 CRYPTO_SHA256 CRYPTO_SHA512; do
    grep -qx "CONFIG_$opt=y" "$cfg" || die "CONFIG_$opt must be built in for Wi-Fi"
  done
fi
echo "USB-root and basic systemd kernel configuration checks passed."
