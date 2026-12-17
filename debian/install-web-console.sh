#!/usr/bin/env bash
# Manual add-on installer for an already running Debian Shield or disposable VM.
# No boot image, block device or partition changes. Dependencies use signed APT.
set -euo pipefail
[[ ${1:-} == --install && $(id -u) == 0 && -f /etc/shield/admin-user ]] || {
  echo 'Run sudo bash ./install-web-console.sh --install inside Debian Shield/VM.' >&2
  exit 1
}
source_dir=$(cd "$(dirname "$0")" && pwd)
admin=$(cat /etc/shield/admin-user)
[[ $admin =~ ^[a-z_][a-z0-9_-]{0,31}$ && $admin != root ]] || exit 1
getent passwd "$admin" >/dev/null
[[ -s $source_dir/usr/local/lib/shield-web-console/static/ghostty-vt.wasm ]] || exit 1
export DEBIAN_FRONTEND=noninteractive
case ${SHIELD_CONSOLE_SKIP_APT:-no} in
  no) apt-get update; apt-get install -y --no-install-recommends python3 ;;
  yes) command -v python3 >/dev/null ;;
  *) echo 'SHIELD_CONSOLE_SKIP_APT must be yes or no' >&2; exit 1 ;;
esac
destination=/usr/local/lib/shield-web-console
previous=/usr/local/lib/shield-web-console.previous
[[ ! -L $destination && ! -L $previous ]] || { echo 'Unexpected deployment symlink' >&2; exit 1; }
next=$(mktemp -d /usr/local/lib/.shield-web-console.XXXXXX)
trap '[[ ! -d $next ]] || rm -rf "$next"' EXIT
cp -r "$source_dir/usr/local/lib/shield-web-console/." "$next/"
chown -R root:root "$next"
chmod 755 "$next"
python3 "$next/runtime_check.py"
# Keep one complete previous code tree, avoiding stale modules after updates.
rm -rf "$previous"
[[ ! -d $destination ]] || mv "$destination" "$previous"
mv "$next" "$destination"
sed "s/@ADMIN@/$admin/g" "$source_dir/shield-web-console.service.in" > /etc/systemd/system/shield-web-console.service
if [[ ! -f /etc/shield/web-console.env ]]; then
  read -r -s -p 'Choose a web console password: ' password
  echo
  [[ -n $password ]] || { echo 'Password cannot be empty' >&2; exit 1; }
  SHIELD_WEB_PASSWORD="$password" python3 /usr/local/lib/shield-web-console/credentials.py \
    --file /etc/shield/web-console.env --user "$admin"
fi
systemctl daemon-reload
systemctl enable shield-web-console.service
if ! systemctl restart shield-web-console.service; then
  if [[ -d $previous ]]; then
    mv "$destination" "$next"
    mv "$previous" "$destination"
    systemctl restart shield-web-console.service || true
  fi
  exit 1
fi
echo 'Web console: http://<Shield-IP>:8080 (console user, chosen web password)'
