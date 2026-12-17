#!/usr/bin/env bash
# Stage host-built ARM64 modules for a native ARM64 bootstrap/test VM.
source "$(dirname "$0")/lib.sh"
"$DEBIAN_DIR/check-kernel.sh"
stage="$DEBIAN_MODULES_STAGE"
[[ ! -e $stage ]] || die "module staging cache exists; preserve it before restaging this profile"
release=$(cat "$DEBIAN_ROOTFS_KERNEL_BUILD/include/config/kernel.release")
make -s -C "$DEBIAN_ROOTFS_KERNEL_SOURCE" O="$DEBIAN_ROOTFS_KERNEL_BUILD" ARCH=arm64 \
  CROSS_COMPILE=aarch64-linux-gnu- INSTALL_MOD_PATH="$stage/usr" \
  INSTALL_MOD_STRIP=1 modules_install
rm -f "$stage/usr/lib/modules/$release/build" "$stage/usr/lib/modules/$release/source"
python3 - "$DEBIAN_ROOTFS_KERNEL_BUILD" "$stage" <<'PY'
import hashlib, json, sys
from pathlib import Path
build, stage = map(Path, sys.argv[1:])
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
metadata = {'kernel_release': (build / 'include/config/kernel.release').read_text().strip(),
            'config_sha256': digest(build / '.config'),
            'kernel_image_sha256': digest(build / 'arch/arm64/boot/Image.gz')}
(stage / 'BUILD-METADATA.json').write_text(json.dumps(metadata, indent=2) + '\n')
PY
(cd "$stage" && { find usr -type f -print0; printf '%s\0' BUILD-METADATA.json; } | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
