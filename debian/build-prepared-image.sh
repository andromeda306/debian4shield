#!/usr/bin/env bash
# Assemble a clean updated USB image with all three matching module trees.
# No live identity, disk access, driver loading or physical writes.
source "$(dirname "$0")/lib.sh"
need fakeroot tar python3
out="$DEBIAN_OUTPUT_DIR"
base="$ROOT/build/refactor/factory/rootfs.tar"
decoder=${1:?usage: build-prepared-image.sh <reviewed-decoder-session-directory>}
decoder=$(realpath "$decoder")
[[ $out != "$ROOT/build/debian" && ! -e $out/rootfs.tar && -f $base &&
   $decoder == "$ROOT"/build/releases/* && -f $decoder/payload-manifest.json ]] || die 'Need fresh isolated output and decoder kit'
python3 "$DEBIAN_DIR/check-module-stage.py" "$ROOT/build/debian-modules-poweroff" "$ROOT/build/shutdown-research/kernel-candidate/build"
python3 "$DEBIAN_DIR/check-module-stage.py" "$ROOT/build/debian-modules-decoder" "$ROOT/build/decoder-research/kernel-candidate/build"
echo 'a1ce87fd1ac1d55a193d2f63634e7f8cfb7c000a96a2dd27fbab0c23e1e51e96  '"$base" | sha256sum -c --status
python3 - "$decoder" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1])
for name, entry in json.loads((p/'payload-manifest.json').read_text())['files'].items():
    if hashlib.sha256((p/'payload'/name).read_bytes()).hexdigest()!=entry['sha256']:
        raise ValueError('Decoder payload changed')
PY
mkdir -p "$out"
install -m 644 "$decoder/payload-manifest.json" "$out/decoder-payload-manifest.json"
FAKEROOTDONTTRYCHOWN=1 fakeroot bash -euo pipefail -c '
  root=$1; out=$2; base=$3; decoder=$4
  stage="$out/stage"
  [[ ! -e $stage ]] || exit 1
  mkdir "$stage"
  tar --numeric-owner -xpf "$base" -C "$stage"
  bash "$root/debian/stage-runtime.sh" "$stage"
  bash "$root/debian/stage-shutdown.sh" "$stage"
  bash "$root/debian/stage-web-console.sh" "$stage"
  # Factory already owns the media accounts; refresh configuration offline.
  sed "s/@ADMIN@/shield/g" "$root/debian/samba/smb.conf.in" > "$stage/etc/samba/smb.conf"
  cp -r --preserve=mode "$decoder/payload/." "$stage/"
  (cd "$root/build/debian-modules-poweroff" && sha256sum -c SHA256SUMS >/dev/null)
  cp -r --preserve=mode "$root/build/debian-modules-poweroff/usr/." "$stage/usr/"
  python3 "$root/debian/stage-decoder-checkpoint.py" "$stage" "$decoder/payload-manifest.json" "$out/decoder-payload-manifest.json"
  mkdir -p "$stage/etc/modprobe.d"
  printf "blacklist tegra_drm\ninstall tegra_drm /bin/false\n" > "$stage/etc/modprobe.d/91-shield-decoder-manual.conf"
  printf "blacklist nouveau\ninstall nouveau /bin/false\n" > "$stage/etc/modprobe.d/90-shield-gpu-manual.conf"
  python3 - "$stage" <<"PY"
from pathlib import Path
import json,sys
from datetime import datetime,timezone
p=Path(sys.argv[1])
if (p/"etc/machine-id").read_bytes().strip() or list((p/"etc/ssh").glob("ssh_host_*")):
    raise ValueError("Factory identities must be absent")
if list((p/"var/lib/jellyfin").rglob("*.db")):
    raise ValueError("Factory image must not contain a live Jellyfin database")
(p/"etc/shield/prepared-build.json").write_text(json.dumps({
    "profiles":["working-headless","decoder-test","poweroff-test"],
    "default_boot_profile":"supported-poweroff-test",
    "default_hardware_acceleration":False,"shutdown_hardware_verified":True,
    "shutdown_verification":"one attended physical poweroff reported 2026-11-13; repeated cycles and final filesystem evidence pending",
    "decoder_hardware_verified":False,
    "decoder_checkpoint_hardware_verified":"bounded MPEG2/H264 only",
    "source_date":datetime.now(timezone.utc).date().isoformat()},indent=2)+"\n")
PY
  tar --numeric-owner -C "$stage" -cpf "$out/rootfs.tar.partial" .
  mv "$out/rootfs.tar.partial" "$out/rootfs.tar"
' bash "$ROOT" "$out" "$base" "$decoder"
bash "$DEBIAN_DIR/make-rootfs-image.sh"
bash "$DEBIAN_DIR/make-usb-image.sh" rootfs usb-disk-prepared

python3 "$DEBIAN_DIR/check-prepared-image.py" "$out"
