#!/usr/bin/env bash
# Add files/config to a regular staging tree. Never starts a service.
source "$(dirname "$0")/lib.sh"
target=${1:?staged Debian root required}
[[ $target != / && -f $target/etc/debian_version ]] || die "invalid staged root"
[[ $DEBIAN_WEB_CONSOLE == yes ]] || exit 0
assets="$ROOT/build/web-console/addon/usr/local/lib/shield-web-console"
[[ -s $assets/static/ghostty-vt.wasm ]] || die "run python3 debian/prepare-web-console.py first"
password=${DEBIAN_WEB_PASSWORD:-}
if [[ -z $password && $DEBIAN_ACCESS_MODE == bringup ]]; then password=$DEBIAN_INITIAL_PASSWORD; fi
[[ -n $password ]] || die "web console requires an explicit password outside bring-up mode"
install -d -m 755 "$target/usr/local/lib/shield-web-console" "$target/etc/shield"
cp -r --preserve=mode "$assets/." "$target/usr/local/lib/shield-web-console/"
sed "s/@ADMIN@/$DEBIAN_ADMIN/g" "$DEBIAN_DIR/web-console/shield-web-console.service" > "$target/etc/systemd/system/shield-web-console.service"
SHIELD_WEB_PASSWORD="$password" python3 "$DEBIAN_DIR/web-console/credentials.py" \
  --file "$target/etc/shield/web-console.env" --user "$DEBIAN_ADMIN"
install -d -m 755 "$target/etc/systemd/system/multi-user.target.wants"
ln -sf /etc/systemd/system/shield-web-console.service "$target/etc/systemd/system/multi-user.target.wants/shield-web-console.service"
