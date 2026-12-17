#!/usr/bin/env bash
# Repack the sanitized disposable-VM export. Regular local build files only.
source "$(dirname "$0")/lib.sh"
source_dir=$(realpath "${1:?usage: finalize-refreshed-image.sh <initial-image-directory>}")
out=$DEBIAN_OUTPUT_DIR
[[ $source_dir == "$ROOT"/build/* && $out != "$source_dir" && $out != "$ROOT/build/debian" && ! -e $out ]] || die 'Need source and fresh isolated output'
exchange="$source_dir/package-refresh-final/exchange"
python3 - "$source_dir" <<'PY'
from pathlib import Path
import json,sys
p=Path(sys.argv[1]);vm=json.loads((p/'package-refresh-final/VM-CHECK.json').read_text());r=json.loads((p/'package-refresh-final/exchange/PACKAGE-UPDATES.json').read_text())
if vm.get('status')!='PASS' or vm.get('qemu_exit')!=0 or not vm.get('factory_archive_exported') or r.get('status')!='PASS' or r.get('remaining_updates')!=0:
    raise ValueError('Successful signed package refresh/export required')
PY
mkdir -p "$out"
cp "$exchange/PACKAGE-UPDATES.json" "$out/"
cp "$source_dir/UPSTREAM-CHECK.json" "$out/UPSTREAM-CHECK.json"
FAKEROOTDONTTRYCHOWN=1 fakeroot bash -euo pipefail -c '
 root=$1; out=$2; source_dir=$3; exchange=$4
 stage="$out/stage"
 mkdir "$stage"
 tar --numeric-owner -xpf "$exchange/rootfs.tar" -C "$stage"
 bash "$root/debian/stage-runtime.sh" "$stage"
 bash "$root/debian/stage-shutdown.sh" "$stage"
 bash "$root/debian/stage-web-console.sh" "$stage"
 python3 "$root/debian/stage-decoder-checkpoint.py" "$stage" "$source_dir/decoder-payload-manifest.json" "$out/decoder-payload-manifest.json"
 python3 - "$stage" "$out" <<"PY"
from pathlib import Path
import json,sys
stage,out=map(Path,sys.argv[1:])
if (stage/"etc/machine-id").read_bytes().strip() or list((stage/"etc/ssh").glob("ssh_host_*")):
    raise ValueError("VM identity leaked into factory export")
if list((stage/"var/lib/jellyfin").rglob("*.db")):
    raise ValueError("Factory Jellyfin database present")
for directory in ("home/shield/.ssh","root/.ssh"):
    if (stage/directory).exists() and any((stage/directory).iterdir()):
        raise ValueError("Factory login keys present")
p=stage/"etc/shield/prepared-build.json"
r=json.loads(p.read_text());r.update(decoder_hardware_verified=False,
    decoder_checkpoint_hardware_verified="bounded MPEG2/H264 only",
    package_refresh="Signed APT full-upgrade; zero pending upgrades")
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"DECODER-CHECKPOINT.json").write_bytes((stage/"usr/share/doc/shield-decoder-checkpoint/checkpoint.json").read_bytes())
PY
 tar --numeric-owner -C "$stage" -cpf "$out/rootfs.tar.partial" .
 mv "$out/rootfs.tar.partial" "$out/rootfs.tar"
' bash "$ROOT" "$out" "$source_dir" "$exchange"
bash "$DEBIAN_DIR/make-rootfs-image.sh"
bash "$DEBIAN_DIR/make-usb-image.sh" rootfs usb-disk-prepared
python3 "$DEBIAN_DIR/check-prepared-image.py" "$out"
