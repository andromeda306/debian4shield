#!/usr/bin/env bash
# Configure a staged root, or explicitly the running Debian system via installer.
set -euo pipefail
source_dir=$(cd "$(dirname "$0")" && pwd)
target=$(realpath "${1:?target root required}")
admin=${2:?administrator required}
[[ -f $target/etc/debian_version && $admin =~ ^[a-z_][a-z0-9_-]{0,31}$ && $admin != root ]] || exit 1
[[ $target != / || ${SHIELD_SAMBA_LIVE:-} == yes ]] || exit 1
if [[ $target == / ]] && mountpoint -q /srv/media && [[ ! -f /etc/shield/media-underlay-protected ]]; then
  echo 'Install the media guard before mounting /srv/media; its underlying directory must be protected first.' >&2
  exit 1
fi
in_target() {
  if [[ $target == / ]]; then "$@"; else chroot "$target" "$@"; fi
}
in_target getent group media >/dev/null || in_target groupadd --system media
in_target usermod -a -G media "$admin"
if in_target id jellyfin >/dev/null 2>&1; then in_target usermod -a -G media jellyfin; fi
install -d -m 755 "$target/etc/samba" "$target/etc/shield" "$target/usr/local/lib/shield" "$target/usr/local/sbin"
if [[ -f $target/etc/samba/smb.conf && ! -e $target/etc/samba/smb.conf.pre-shield ]]; then
  cp -p "$target/etc/samba/smb.conf" "$target/etc/samba/smb.conf.pre-shield"
fi
sed "s/@ADMIN@/$admin/g" "$source_dir/samba/smb.conf.in" > "$target/etc/samba/smb.conf"
install -m 644 "$source_dir/overlay/usr/local/lib/shield/media_storage.py" "$target/usr/local/lib/shield/media_storage.py"
for name in shield-media-check shield-configure-media shield-samba-account; do
  install -m 755 "$source_dir/overlay/usr/local/sbin/$name" "$target/usr/local/sbin/$name"
done
install -D -m 644 "$source_dir/overlay/etc/systemd/system/shield-samba-account.service" "$target/etc/systemd/system/shield-samba-account.service"
install -D -m 644 "$source_dir/overlay/etc/systemd/system/smbd.service.d/20-shield-media.conf" "$target/etc/systemd/system/smbd.service.d/20-shield-media.conf"
install -D -m 644 "$source_dir/overlay/etc/systemd/journald.conf.d/10-bounded.conf" "$target/etc/systemd/journald.conf.d/10-bounded.conf"
mkdir -p "$target/srv/media"
# Under the mount, the OS directory must never be a writable fallback.
if [[ $target != / ]] || ! mountpoint -q /srv/media; then
  chown 0:0 "$target/srv/media"
  chmod 00000 "$target/srv/media"
  printf 'Underlying media mount directory has no access permissions.\n' > "$target/etc/shield/media-underlay-protected"
fi
in_target testparm -s >/dev/null
systemctl --root="$target" disable nmbd.service samba-ad-dc.service 2>/dev/null || true
systemctl --root="$target" disable shield-samba-account.service 2>/dev/null || true
# Registered media mounts already pull smbd, which requires account setup.
# A factory system with no media must not initialize a passdb or wait for DHCP.
if [[ -s $target/etc/shield/media-uuid ]]; then
  systemctl --root="$target" enable smbd.service
else
  systemctl --root="$target" disable smbd.service 2>/dev/null || true
fi
