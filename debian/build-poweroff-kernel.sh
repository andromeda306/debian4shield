#!/usr/bin/env bash
# Isolated host candidate. Never install modules or exercise a real PMIC.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
source_base="$root/build/update-review/kernel/linux-7.3.3"
build_base="$root/build/linux-candidate-7.3.3"
output="$root/build/shutdown-research/kernel-candidate"
[[ -f $build_base/vmlinux && ! -e $output ]] || { echo 'Need preserved baseline and fresh output' >&2; exit 1; }
mkdir -p "$output/source" "$output/build"
cp -a --reflink=auto "$source_base/." "$output/source/"
cp -a --reflink=auto "$build_base/." "$output/build/"
# Relocate dependency/command paths only in the byte-identical copied cache.
# Apply source/config changes afterwards; Kbuild then rebuilds affected objects.
python3 - "$source_base" "$build_base" "$output" <<'PY'
from pathlib import Path
import sys, json
source, build, output = map(Path,sys.argv[1:])
count = 0
for path in (output/'build').rglob('*.cmd'):
    text = path.read_text()
    new = text.replace(str(source),str(output/'source')).replace(str(build),str(output/'build'))
    if new != text:
        path.write_text(new)
        count += 1
(output/'CACHE-RELOCATION.json').write_text(json.dumps({'copied_identical_trees_before_patching':True,
    'command_dependency_files_relocated':count,'baseline_mutated':False},indent=2)+'\n')
PY
patch -d "$output/source" -p1 --batch --fuzz=0 -i "$root/debian/patches/poweroff-kernel/0001-darcy-pmic-poweroff.patch"
"$output/source/scripts/config" --file "$output/build/.config" --set-str LOCALVERSION -shield-poweroff --disable LOCALVERSION_AUTO
kmake=(make -C "$output/source" O="$output/build" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-)
"${kmake[@]}" -s olddefconfig
jobs=$(nproc); ((jobs <= 8)) || jobs=8
"${kmake[@]}" -s -j"$jobs" Image.gz modules
"${kmake[@]}" -s kernelrelease > "$output/KERNEL-RELEASE"
python3 - "$output" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1])
names=['build/.config','build/arch/arm64/boot/Image.gz','build/drivers/mfd/max77620.o','KERNEL-RELEASE']
(p/'BUILD.json').write_text(json.dumps({'scope':'experimental poweroff kernel compile only; not Shield tested',
    'files':{n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in names},
    'release':(p/'KERNEL-RELEASE').read_text().strip(),'installed_or_flashed':False},indent=2)+'\n')
PY
