#!/usr/bin/env bash
# Configure a staged root tree only. Never modifies the running host account.
source "$(dirname "$0")/lib.sh"
target=$(realpath "${1:?staged root directory required}")
[[ $target != / && -f $target/etc/debian_version && -f $target/etc/shadow ]] || die "invalid staged Debian root"
need openssl python3
hash='!'
if [[ $DEBIAN_ACCESS_MODE == bringup ]]; then
  hash=$(printf '%s' "$DEBIAN_INITIAL_PASSWORD" | openssl passwd -6 -stdin)
fi
python3 - "$target/etc/shadow" "$DEBIAN_ADMIN" "$hash" <<'PY'
from pathlib import Path
import sys
path, user, password_hash = sys.argv[1:]
p = Path(path)
lines = p.read_text().splitlines()
found = False
for index, line in enumerate(lines):
    fields = line.split(':')
    if fields[0] == user:
        fields[1] = password_hash
        lines[index] = ':'.join(fields)
        found = True
if not found:
    raise SystemExit('administrator missing from staged passwd database')
p.write_text('\n'.join(lines) + '\n')
PY
mkdir -p "$target/etc/shield" "$target/etc/ssh/sshd_config.d" "$target/etc/systemd/system/ssh.service.d"
printf '%s\n' "$DEBIAN_ACCESS_MODE" > "$target/etc/shield/access-mode"
cat > "$target/etc/ssh/sshd_config.d/10-shield.conf" <<EOF
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication $([[ $DEBIAN_ACCESS_MODE == bringup ]] && echo yes || echo no)
KbdInteractiveAuthentication no
EOF
if [[ $DEBIAN_ACCESS_MODE == key-only ]]; then
  cat > "$target/etc/systemd/system/ssh.service.d/20-key-provision.conf" <<'EOF'
[Unit]
Requires=shield-provision-ssh.service
After=shield-provision-ssh.service
EOF
else
  rm -f "$target/etc/systemd/system/ssh.service.d/20-key-provision.conf"
fi
