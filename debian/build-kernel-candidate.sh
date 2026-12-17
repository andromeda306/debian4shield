#!/usr/bin/env bash
# Compile a separately verified supported-kernel experiment; never replace baseline.
source "$(dirname "$0")/lib.sh"
need patch make aarch64-linux-gnu-gcc
review="$ROOT/build/update-review/kernel"
src="$DEBIAN_CANDIDATE_SOURCE"
out="$DEBIAN_CANDIDATE_BUILD"
xz -cd "$review/linux-$DEBIAN_CANDIDATE_VERSION.tar.xz" | gpg --homedir "$review/gnupg" --status-fd=1 \
  --verify "$review/linux-$DEBIAN_CANDIDATE_VERSION.tar.sign" - > "$review/signature-status.txt"
grep -q '^\[GNUPG:\] VALIDSIG 647F28654894E3BD457199BE38DBBDC86092693E ' "$review/signature-status.txt" ||
  die "verify kernel.org developer signature before building this candidate"
[[ ! -e $src && ! -e $out ]] || die "candidate source/output exists; preserve it before rebuilding"
tar -xf "$review/linux-$DEBIAN_CANDIDATE_VERSION.tar.xz" -C "$review"
for patch_file in "$ROOT"/patches/linux/*.patch; do
  if [[ $(basename "$patch_file") == 0006-* ]]; then
    # 7.3 replaced this API in the surrounding context; keep the dirty-range fix.
    python3 - "$patch_file" "$review/nouveau-cache-7.3.patch" <<'PY'
from pathlib import Path
import sys
text = Path(sys.argv[1]).read_text()
old = 'prot = vm_get_page_prot(vma->vm_flags);'
assert text.count(old) == 1, 'Re-review nouveau cache patch before porting'
Path(sys.argv[2]).write_text(text.replace(old, 'prot = vma_get_page_prot(vma);'))
PY
    patch_file="$review/nouveau-cache-7.3.patch"
  fi
  patch -d "$src" -p1 --fuzz=0 --batch --dry-run -i "$patch_file"
  patch -d "$src" -p1 --fuzz=0 --batch -i "$patch_file"
done
mkdir -p "$out"
kmake=(make -C "$src" O="$out" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-)
if [[ -f $ROOT/build/linux/.config ]]; then
  cp "$ROOT/build/linux/.config" "$out/.config"
else
  "${kmake[@]}" -s defconfig
fi
{
  grep -oE '^config ARCH_[A-Z0-9_]+' "$src/arch/arm64/Kconfig.platforms" |
    awk '$2 != "ARCH_TEGRA" { print "# CONFIG_" $2 " is not set" }'
  cat "$ROOT/kernel/darcy.config"
} > "$out/darcy.fragment"
"$src/scripts/kconfig/merge_config.sh" -m -O "$out" "$out/.config" "$out/darcy.fragment" > /dev/null
"$src/scripts/config" --file "$out/.config" --set-str LOCALVERSION -shield-candidate --disable LOCALVERSION_AUTO
"${kmake[@]}" -s olddefconfig
jobs=$(nproc)
((jobs <= 8)) || jobs=8
"${kmake[@]}" -s -j"$jobs" Image.gz modules
"${kmake[@]}" -s kernelrelease > "$out/CANDIDATE-RELEASE"
echo 'Compile only. No payload, module installation, device write or Shield validation.'
