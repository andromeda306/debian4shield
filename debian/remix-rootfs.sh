#!/usr/bin/env bash
# Apply a native APT-generated package layer to a clean archive, then configure
# the requested bring-up access policy. Uses regular build files only.
source "$(dirname "$0")/lib.sh"
need fakeroot python3 tar openssl
bash "$DEBIAN_DIR/prepare-runtime-helpers.sh"
layer=${1:?usage: debian/remix-rootfs.sh <package-layer-directory>}
layer=$(realpath "$layer")
[[ -f $layer/layer.tar && -f $layer/before.tsv && -f $layer/after.tsv ]] || die "incomplete package layer"
expected=$(cut -d' ' -f1 "$layer/SHA256SUMS")
printf '%s  %s\n' "$expected" "$layer/layer.tar" | sha256sum -c --status || die "package layer checksum mismatch"
out="$ROOT/build/debian"
[[ -f $out/rootfs.tar && ! -e $out/rootfs-bringup.tar ]] || die "need clean rootfs.tar and no existing rootfs-bringup.tar"
# Refuse mixing package databases from a different base image.
python3 - "$out/rootfs.tar" "$layer/before.tsv" <<'PY'
import sys, tarfile
def packages(data):
    return dict(line.split('\t', 1) for line in data.decode().splitlines() if '\t' in line)
with tarfile.open(sys.argv[1]) as archive:
    member = next(m for m in archive if m.name.removeprefix('./') == 'usr/share/shield-build/packages.tsv')
    before = packages(archive.extractfile(member).read())
if before != packages(open(sys.argv[2], 'rb').read()):
    raise SystemExit('APT layer base differs from the clean image; rebuild the layer against the matching image')
PY
export DEBIAN_REMIX_LAYER="$layer"
export DEBIAN_REMIX_ROOT="$ROOT"
fakeroot bash -euo pipefail -c '
  root=$DEBIAN_REMIX_ROOT
  layer=$DEBIAN_REMIX_LAYER
  stage=$(mktemp -d "$root/build/debian/remix.XXXXXX")
  trap '\''rm -rf "$stage"'\'' EXIT
  tar --numeric-owner -xpf "$root/build/debian/rootfs.tar" -C "$stage"
  tar --numeric-owner -xpf "$layer/layer.tar" -C "$stage"
  bash "$root/debian/stage-runtime.sh" "$stage"
  bash "$root/debian/configure-access.sh" "$stage"
  bash "$root/debian/configure-resources.sh" "$stage"
  install -m 644 "$root/debian/wifi.network" "$stage/etc/systemd/network/30-wifi.network"
  mkdir -p "$stage/etc/systemd/system/multi-user.target.wants"
  ln -sf /usr/lib/systemd/system/iwd.service "$stage/etc/systemd/system/multi-user.target.wants/iwd.service"
  ln -sf ../shield-capture-boot.service "$stage/etc/systemd/system/multi-user.target.wants/shield-capture-boot.service"
  install -d -m 755 "$stage/usr/share/shield-build"
  install -m 644 "$layer/after.tsv" "$stage/usr/share/shield-build/packages.tsv"
  printf "%s\n" "Wi-Fi userspace and generic BCM4354 firmware installed; Darcy NVRAM and actual radio test pending." > "$stage/etc/shield/wifi-status"
  tar --numeric-owner -C "$stage" -cpf "$root/build/debian/rootfs-bringup.tar.partial" .
  mv "$root/build/debian/rootfs-bringup.tar.partial" "$root/build/debian/rootfs-bringup.tar"
'
echo "Prepared build/debian/rootfs-bringup.tar; original archive unchanged."
