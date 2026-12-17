#!/usr/bin/env bash
# Wrap the verified ext4 image in GPT, entirely in regular workspace files.
# This never discovers or writes a physical disk.
source "$(dirname "$0")/lib.sh"
need sfdisk dd truncate sha256sum python3
source_name=${1:-rootfs}
disk_name=${2:-usb-disk}
[[ $# -le 2 && $source_name =~ ^[a-z0-9][a-z0-9-]{0,63}$ && $disk_name =~ ^[a-z0-9][a-z0-9-]{0,63}$ ]] || die "invalid build image basename"
source_image="$DEBIAN_OUTPUT_DIR/$source_name.img"
out="$DEBIAN_OUTPUT_DIR/$disk_name.img"
[[ -f $source_image && ! -L $source_image ]] || die "need a regular rootfs.img"
[[ ! -e $out && ! -L $out && ! -e $out.partial && ! -L $out.partial ]] || die "USB image already exists"
[[ $(realpath "$DEBIAN_OUTPUT_DIR") == "$DEBIAN_OUTPUT_DIR" ]] || die "output directory must not use symlinks"
size=$(stat -c %s "$source_image")
((size % 512 == 0)) || die "root image must have whole sectors"
sectors=$((size / 512))
truncate -s "$((size + 16 * 1024 * 1024))" "$out.partial"
# Canonical metadata reservation (LBA2..33); root remains 1 MiB aligned. Avoid
# describing the entire alignment gap as reserved GPT space on Windows hosts.
printf 'label: gpt\nfirst-lba: 34\nstart=2048, size=%s, name=darcy-root, type=B921B045-1DF0-41C3-AF44-4C6F280D3FAE\n' "$sectors" |
  sfdisk -q "$out.partial"
dd if="$source_image" of="$out.partial" bs=1M seek=1 conv=notrunc,sparse status=none
python3 - "$source_image" "$out.partial" <<'PY'
import hashlib, json, subprocess, sys
from pathlib import Path
source, disk = map(Path, sys.argv[1:])
table = json.loads(subprocess.check_output(['sfdisk', '--json', str(disk)]))['partitiontable']
assert table['label'] == 'gpt' and table['sectorsize'] == 512
assert table['firstlba'] == 34
parts = table['partitions']
assert len(parts) == 1
part = parts[0]
assert part['name'] == 'darcy-root' and part['start'] == 2048
assert part['size'] * 512 == source.stat().st_size
with source.open('rb') as f:
    expected = hashlib.file_digest(f, 'sha256').hexdigest()
actual = hashlib.sha256()
with disk.open('rb') as f:
    f.seek(part['start'] * 512)
    remaining = part['size'] * 512
    while remaining:
        data = f.read(min(4 * 1024 * 1024, remaining))
        if not data:
            raise SystemExit('truncated partition')
        actual.update(data)
        remaining -= len(data)
assert actual.hexdigest() == expected, 'partition differs from verified rootfs'
print('PASS: GPT, partition label, layout and complete partition SHA-256')
PY
mv "$out.partial" "$out"
(cd "$(dirname "$out")" && sha256sum "$disk_name.img" > "$disk_name.img.sha256")
echo "Created $out (whole-disk image, not a Shield bootloader image)."
