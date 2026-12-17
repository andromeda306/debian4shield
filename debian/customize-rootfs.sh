#!/usr/bin/env bash
# mmdebstrap hook: runs as namespace root, with the target path as $1.
source "$(dirname "$0")/lib.sh"
target=${1:?mmdebstrap target required}
[[ $target != / && -f $target/etc/debian_version ]] || die "invalid bootstrap target"
in_target() { chroot "$target" /usr/bin/env DEBIAN_FRONTEND=noninteractive "$@"; }
cp -r --preserve=mode "$ROOT/rootfs/." "$target/"
bash "$DEBIAN_DIR/stage-runtime.sh" "$target"
# The overlay's deb822 file owns all Debian suites; avoid duplicate bootstrap lines.
truncate -s 0 "$target/etc/apt/sources.list"
if [[ $DEBIAN_WEB_CONSOLE == yes ]]; then
  bash "$DEBIAN_DIR/stage-web-console.sh" "$target"
fi
printf '%s\n' "$DEBIAN_HOSTNAME" > "$target/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 %s\n::1 localhost ip6-localhost ip6-loopback\n' "$DEBIAN_HOSTNAME" > "$target/etc/hosts"
printf 'PARTLABEL=darcy-root / ext4 defaults,noatime 0 1\n' > "$target/etc/fstab"
[[ -f $target/usr/share/zoneinfo/$DEBIAN_TIMEZONE ]] || die "unknown timezone"
ln -sf "/usr/share/zoneinfo/$DEBIAN_TIMEZONE" "$target/etc/localtime"
printf '%s\n' "$DEBIAN_TIMEZONE" > "$target/etc/timezone"
echo 'en_US.UTF-8 UTF-8' > "$target/etc/locale.gen"
in_target locale-gen
echo 'LANG=en_US.UTF-8' > "$target/etc/default/locale"
in_target useradd --create-home --shell /bin/bash --groups sudo "$DEBIAN_ADMIN"
in_target passwd -l root
install -d -m 755 "$target/etc/shield"
printf '%s\n' "$DEBIAN_ADMIN" > "$target/etc/shield/admin-user"
"$DEBIAN_DIR/configure-access.sh" "$target"
printf '%s ALL=(ALL:ALL) NOPASSWD: ALL\n' "$DEBIAN_ADMIN" > "$target/etc/sudoers.d/10-shield-admin"
chmod 440 "$target/etc/sudoers.d/10-shield-admin"
in_target visudo -cf /etc/sudoers
if [[ $DEBIAN_WIFI == yes ]]; then
  for entry in "${VENDOR_FIRMWARE[@]}"; do
    name=${entry%%|*} path=${entry##*|}
    src="$DEBIAN_WIFI_FIRMWARE_DIR/$name"
    [[ -s $src ]] || continue
    if [[ ! -e $target/usr/lib/firmware/$path && ! -L $target/usr/lib/firmware/$path ]]; then
      install -D -m 644 "$src" "$target/usr/lib/firmware/$path"
    fi
    install -D -m 644 "$src" "$target/usr/lib/firmware/${path%.*}.$BOARD_COMPATIBLE.${path##*.}"
  done
  install -m 644 "$DEBIAN_DIR/wifi.network" "$target/etc/systemd/network/30-wifi.network"
  systemctl --root="$target" enable iwd.service
  if [[ ! -s $DEBIAN_WIFI_FIRMWARE_DIR/nvram_darcy_a00.txt ]]; then
    echo 'Wi-Fi software installed; Darcy board NVRAM still required before hardware use.' > "$target/etc/shield/wifi-status"
  else
    echo 'Darcy firmware supplied; actual radio association untested.' > "$target/etc/shield/wifi-status"
    [[ ! -f $DEBIAN_WIFI_FIRMWARE_DIR/manifest.json ]] ||
      install -D -m 644 "$DEBIAN_WIFI_FIRMWARE_DIR/manifest.json" "$target/usr/share/shield-build/wifi-firmware-manifest.json"
  fi
fi
# Copy the pinned early firmware too, for firmware requests after root mount.
for entry in "${FIRMWARE[@]}"; do
  IFS='|' read -r repo path sum <<< "$entry"
  src="$ROOT/vendor/firmware/$repo/$path"
  echo "$sum  $src" | sha256sum -c --status || die "build payload first: missing/invalid $path"
  install -D -m 644 "$src" "$target/usr/lib/firmware/$path"
done
release=$(cat "$DEBIAN_ROOTFS_KERNEL_BUILD/include/config/kernel.release")
if [[ -f $DEBIAN_MODULES_STAGE/SHA256SUMS ]]; then
  python3 "$DEBIAN_DIR/check-module-stage.py" "$DEBIAN_MODULES_STAGE" "$DEBIAN_ROOTFS_KERNEL_BUILD"
  (cd "$DEBIAN_MODULES_STAGE" && sha256sum -c SHA256SUMS >/dev/null)
  [[ -d $DEBIAN_MODULES_STAGE/usr/lib/modules/$release ]] || die "staged module release mismatch"
  cp -r --preserve=mode "$DEBIAN_MODULES_STAGE/usr/." "$target/usr/"
else
  make -s -C "$DEBIAN_ROOTFS_KERNEL_SOURCE" O="$DEBIAN_ROOTFS_KERNEL_BUILD" ARCH=arm64 \
    CROSS_COMPILE=aarch64-linux-gnu- INSTALL_MOD_PATH="$target/usr" INSTALL_MOD_STRIP=1 modules_install
fi
rm -f "$target/usr/lib/modules/$release/build" "$target/usr/lib/modules/$release/source"
depmod -b "$target" "$release"
if [[ $DEBIAN_JELLYFIN == yes ]]; then
  # extrepo authenticates repository configuration through Debian's trust chain.
  in_target extrepo enable jellyfin
  in_target apt-get update
  in_target apt-get install -y --no-install-recommends jellyfin
  systemctl --root="$target" enable jellyfin.service
  install -d -m 2775 "$target/srv/media"
  in_target chown root:jellyfin /srv/media
fi
if [[ $DEBIAN_SAMBA == yes ]]; then
  bash "$DEBIAN_DIR/stage-samba.sh" "$target"
fi
bash "$DEBIAN_DIR/configure-resources.sh" "$target"
systemctl --root="$target" enable ssh.service systemd-networkd.service \
  systemd-resolved.service systemd-timesyncd.service darcy-thermal-guard.service \
  shield-capture-boot.service
systemctl --root="$target" set-default multi-user.target
ln -sf /run/systemd/resolve/stub-resolv.conf "$target/etc/resolv.conf"
# SSH host keys are generated on the actual Shield, never shared between images.
rm -f "$target"/etc/ssh/ssh_host_* "$target/usr/sbin/policy-rc.d"
truncate -s 0 "$target/etc/machine-id"
mkdir -p "$target/usr/share/shield-build"
in_target dpkg-query -W > "$target/usr/share/shield-build/packages.tsv"
printf '%s\n' "$release" > "$target/usr/share/shield-build/kernel-release"
in_target apt-get clean
