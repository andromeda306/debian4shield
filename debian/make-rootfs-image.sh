#!/usr/bin/env bash
# Populate ext4 without mounting an image or writing a block device.
source "$(dirname "$0")/lib.sh"
need fakeroot tar mke2fs e2fsck
out="$DEBIAN_OUTPUT_DIR"
[[ $(realpath "$out") == "$out" ]] || die "output directory must not use symlinks"
image_name=${1:-rootfs}
[[ $# -le 1 && $image_name =~ ^[a-z0-9][a-z0-9-]{0,63}$ ]] || die "usage: make-rootfs-image.sh [archive-basename]"
[[ -f $out/$image_name.tar && ! -L $out/$image_name.tar && ! -e $out/$image_name.img && ! -L $out/$image_name.img && ! -e $out/$image_name.img.partial && ! -L $out/$image_name.img.partial ]] ||
  die "need regular $image_name.tar and no existing image/partial output"
headroom=512
[[ $DEBIAN_JELLYFIN == no ]] || headroom=2560
FAKEROOTDONTTRYCHOWN=1 fakeroot bash -euo pipefail -c '
  out=$1
  minimum=$2
  headroom=$3
  name=$4
  stage=$(mktemp -d "$out/image-stage.XXXXXX")
  trap '\''rm -rf "$stage"'\'' EXIT
  tar --numeric-owner -xpf "$out/$name.tar" -C "$stage"
  used=$(du -sm "$stage" | cut -f1)
  size=$(( (used + headroom) * 100 / 95 + 64 ))
  ((size >= minimum)) || size=$minimum
  mke2fs -q -t ext4 -L darcy-root -d "$stage" "$out/$name.img.partial" "${size}M"
  e2fsck -fn "$out/$name.img.partial"
  mv "$out/$name.img.partial" "$out/$name.img"
' bash "$out" "$DEBIAN_IMAGE_MIN_MIB" "$headroom" "$image_name"
sumfile=SHA256SUMS
[[ $image_name == rootfs ]] || sumfile="$image_name.SHA256SUMS"
(cd "$out" && sha256sum "$image_name.tar" "$image_name.img" > "$sumfile")
echo "Built $out/$image_name.img. No physical disk has been written."
