#!/usr/bin/env bash
# One staging path for runtime policy; never operates on the running host.
source "$(dirname "$0")/lib.sh"
target=$(realpath "${1:?staged root required}")
[[ $target != / && -f $target/etc/debian_version ]] || die "invalid staged root"
bash "$DEBIAN_DIR/prepare-runtime-helpers.sh"
cp -r --preserve=mode "$DEBIAN_DIR/overlay/." "$target/"
# Older factory exports enabled account initialization independently of media.
rm -f "$target/etc/systemd/system/multi-user.target.wants/shield-samba-account.service"
if [[ ! -s $target/etc/shield/media-uuid ]]; then
  rm -f "$target/etc/systemd/system/multi-user.target.wants/smbd.service"
fi
(cd "$ROOT/build/runtime-helpers" && sha256sum -c SHA256SUMS >/dev/null)
install -D -m 755 "$ROOT/build/runtime-helpers/shield-without-thp" "$target/usr/local/libexec/shield-without-thp"
bash "$DEBIAN_DIR/configure-resources.sh" "$target"

if [[ -n $DEBIAN_HEVC_RUNTIME_ADDON ]]; then
  hevc_arguments=(--root "$target" --archive "$DEBIAN_HEVC_RUNTIME_ADDON")
  if [[ $DEBIAN_HEVC_USE_FOR_JELLYFIN == yes ]]; then
    hevc_arguments+=(--select-jellyfin)
  fi
  python3 "$DEBIAN_DIR/stage-hevc-runtime.py" "${hevc_arguments[@]}"
fi
