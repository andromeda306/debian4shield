#!/usr/bin/env bash
# Stage bounded shutdown evidence in an offline root only.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
target=$(realpath "${1:?offline root required}")
[[ $target == "$root"/build/* && -f $target/etc/debian_version ]] || {
    echo 'Need an offline Debian root under build/' >&2; exit 1;
}
install -D -m 755 "$root/debian/shutdown/shield-shutdown-capture" "$target/usr/local/sbin/shield-shutdown-capture"
install -D -m 644 "$root/debian/overlay/usr/local/lib/shield/fsync_evidence.py" "$target/usr/local/lib/shield/fsync_evidence.py"
install -D -m 755 "$root/debian/shutdown/90-shield-shutdown-marker" "$target/usr/lib/systemd/system-shutdown/90-shield-shutdown-marker"
install -D -m 644 "$root/debian/shutdown/shield-shutdown-capture.service" "$target/etc/systemd/system/shield-shutdown-capture.service"
mkdir -p "$target/etc/systemd/system/multi-user.target.wants"
ln -sf ../shield-shutdown-capture.service "$target/etc/systemd/system/multi-user.target.wants/shield-shutdown-capture.service"
