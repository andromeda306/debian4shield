#!/usr/bin/env bash
# mmdebstrap hook helper. No running-host accounts/services or disks are changed.
source "$(dirname "$0")/lib.sh"
target=$(realpath "${1:?staged root required}")
[[ $target != / && -f $target/etc/debian_version ]] || die "invalid staged root"
[[ $DEBIAN_SAMBA == yes ]] || exit 0
bash "$DEBIAN_DIR/configure-samba-root.sh" "$target" "$DEBIAN_ADMIN"
password=${DEBIAN_SAMBA_PASSWORD:-}
if [[ -z $password && $DEBIAN_ACCESS_MODE == bringup ]]; then password=$DEBIAN_INITIAL_PASSWORD; fi
if [[ -n $password ]]; then
  [[ $password != *$'\n'* ]] || die "Samba password must be one line"
  (umask 077; printf '%s\n' "$password" > "$target/etc/shield/samba-initial-password")
fi
# Reusable images must generate their own local SID/passdb on first boot.
find "$target/var/lib/samba" -type f \( -name '*.tdb' -o -name '*.ldb' -o -name '*.keytab' \) -delete
find "$target/var/cache/samba" -type f -delete
rm -f "$target/var/lib/shield/samba-account.ready"
