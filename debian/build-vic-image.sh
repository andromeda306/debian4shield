#!/usr/bin/env bash
# Build a fresh experiment image from the clean consolidated factory archive.
# Never uses the damaged deployment backup or a physical block device.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/consolidated-20261114-final"
export DEBIAN_OUTPUT_DIR=${DEBIAN_OUTPUT_DIR:-"$root/build/vic-research/image"}
out=$DEBIAN_OUTPUT_DIR
[[ $out == "$root"/build/* && $(realpath -m "$out") == "$out" ]] || {
    echo 'Output must remain under repository build without symlinks' >&2; exit 1;
}
[[ ! -e $out && -f $root/build/debian-modules-vic/BUILD-METADATA.json ]] || {
    echo 'Need fresh image output and staged VIC modules' >&2; exit 1;
}
echo "7508d521b8a93eaa74f5dc07e30cab9cbfad8f71bcfd45db03047804927ea5b9  $base/rootfs.tar" | sha256sum --check --status
python3 "$root/debian/prepare-web-console.py"
mkdir "$out"
cp "$base/decoder-payload-manifest.json" "$out/"
FAKEROOTDONTTRYCHOWN=1 fakeroot bash -euo pipefail -c '
 root=$1; base=$2; out=$3
 stage="$out/stage"; mkdir "$stage"
 tar --numeric-owner -xpf "$base/rootfs.tar" -C "$stage"
 bash "$root/debian/stage-runtime.sh" "$stage"
 bash "$root/debian/stage-shutdown.sh" "$stage"
 cp -a "$root/build/debian-modules-vic/usr/lib/modules/7.3.3-shield-vic-test" "$stage/usr/lib/modules/"
 chown -R 0:0 "$stage/usr/lib/modules/7.3.3-shield-vic-test"
 bash "$root/debian/stage-web-console.sh" "$stage"
 install -D -m 644 "$root/debian/VIC_CLOCK_TEST.md" "$stage/usr/share/doc/shield-vic-test/README.md"
 tar --numeric-owner -C "$stage" -cpf "$out/rootfs.tar" .
' bash "$root" "$base" "$out"
bash "$root/debian/make-rootfs-image.sh"
bash "$root/debian/make-usb-image.sh" rootfs usb-disk-vic-test
python3 "$root/debian/check-prepared-image.py" "$out"
