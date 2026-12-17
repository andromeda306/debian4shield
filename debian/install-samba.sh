#!/usr/bin/env bash
# Manual live Debian add-on installer. Never formats or writes a boot partition.
set -euo pipefail
[[ ${1:-} == --install && $(id -u) == 0 && -f /etc/shield/admin-user ]] || {
  echo 'Run sudo bash install-samba.sh --install inside Debian Shield or the test VM.' >&2
  exit 1
}
source_dir=$(cd "$(dirname "$0")" && pwd)
if [[ -f $source_dir/SOURCE-SHA256SUMS ]]; then
  (cd "$source_dir" && sha256sum -c SOURCE-SHA256SUMS)
fi
admin=$(cat /etc/shield/admin-user)
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends samba samba-common-bin python3
SHIELD_SAMBA_LIVE=yes bash "$source_dir/configure-samba-root.sh" / "$admin"
systemctl disable --now nmbd.service samba-ad-dc.service 2>/dev/null || true
if [[ ! -f /var/lib/shield/samba-account.ready ]]; then
  read -r -s -p "Choose a Samba password for $admin: " password
  echo
  [[ -n $password ]] || exit 1
  (umask 077; printf '%s\n' "$password" > /etc/shield/samba-initial-password)
fi
systemctl daemon-reload
systemctl start shield-samba-account.service
systemctl restart systemd-journald.service
if systemctl is-active --quiet jellyfin.service; then systemctl restart jellyfin.service; fi
if systemctl is-active --quiet shield-web-console.service; then systemctl restart shield-web-console.service; fi
if /usr/local/sbin/shield-media-check; then
  systemctl restart smbd.service
else
  systemctl stop smbd.service
  echo 'Samba installed; Media remains unavailable until its separate ext4 filesystem is mounted and registered.'
fi
