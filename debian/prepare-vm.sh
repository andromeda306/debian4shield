#!/usr/bin/env bash
# Prepares a cloud-init seed and a minimal input tree. No VM/device launch.
source "$(dirname "$0")/lib.sh"
need genisoimage qemu-img
bash "$DEBIAN_DIR/prepare-runtime-helpers.sh"
"$DEBIAN_DIR/check-kernel.sh"
vm=${DEBIAN_VM_DIR:-"$ROOT/build/debian-vm"}
[[ $vm == "$ROOT"/build/* && $(realpath -m "$vm") == "$vm" ]] || die "VM directory must be a real path inside build/"
[[ -f $vm/base.qcow2 && -f $DEBIAN_MODULES_STAGE/SHA256SUMS ]] || die "need verified VM base and staged modules for this profile"
python3 "$DEBIAN_DIR/check-module-stage.py" "$DEBIAN_MODULES_STAGE" "$DEBIAN_ROOTFS_KERNEL_BUILD"
[[ ! -e $vm/work.qcow2 ]] || die "VM work disk exists; preserve it before preparing another run"
input="$vm/input"
mkdir -p "$input/scripts" "$input/build/linux/include/config" "$input/vendor" "$vm/output" "$vm/seed"
cp "$ROOT/config.sh" "$input/"
cp "$ROOT/scripts/lib.sh" "$input/scripts/"
cp -a "$ROOT/debian" "$ROOT/rootfs" "$input/"
kernel_relative=${DEBIAN_ROOTFS_KERNEL_BUILD#"$ROOT/"}
[[ $kernel_relative == build/* && $kernel_relative != *..* ]] || die "kernel build must be inside build/"
mkdir -p "$input/$kernel_relative/include/config"
mkdir -p "$input/$kernel_relative/arch/arm64/boot"
cp "$DEBIAN_ROOTFS_KERNEL_BUILD/.config" "$input/$kernel_relative/"
cp "$DEBIAN_ROOTFS_KERNEL_BUILD/include/config/kernel.release" "$input/$kernel_relative/include/config/"
cp "$DEBIAN_ROOTFS_KERNEL_BUILD/arch/arm64/boot/Image.gz" "$input/$kernel_relative/arch/arm64/boot/"
cp -a "$DEBIAN_MODULES_STAGE" "$input/build/"
cp -a "$ROOT/build/runtime-helpers" "$input/build/"
if [[ $DEBIAN_WEB_CONSOLE == yes ]]; then
  [[ -s $ROOT/build/web-console/addon/usr/local/lib/shield-web-console/static/ghostty-vt.wasm ]] || die "prepare the console addon before VM staging"
  mkdir -p "$input/build/web-console"
  cp -a "$ROOT/build/web-console/addon" "$input/build/web-console/"
fi
printf 'export DEBIAN_BOOT_PROFILE=%q\n' "$DEBIAN_BOOT_PROFILE" > "$input/debian/build-profile.env"
printf 'export DEBIAN_ALLOW_BASELINE=%q\n' "${DEBIAN_ALLOW_BASELINE:-no}" >> "$input/debian/build-profile.env"
cp -a "$ROOT/vendor/firmware" "$input/vendor/"
if [[ $DEBIAN_WIFI == yes ]]; then
  mkdir -p "$input/device-info/wifi-firmware"
  for entry in "${VENDOR_FIRMWARE[@]}"; do
    name=${entry%%|*}
    [[ -s $DEBIAN_WIFI_FIRMWARE_DIR/$name ]] || die "missing Darcy firmware: $name"
    cp "$DEBIAN_WIFI_FIRMWARE_DIR/$name" "$input/device-info/wifi-firmware/"
  done
  [[ ! -f $DEBIAN_WIFI_FIRMWARE_DIR/manifest.json ]] || cp "$DEBIAN_WIFI_FIRMWARE_DIR/manifest.json" "$input/device-info/wifi-firmware/"
fi
python3 - "$input" <<'PY'
import hashlib, json, sys
from pathlib import Path
root = Path(sys.argv[1])
manifest = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and p.name != 'INPUT-SHA256.json'}
(root / 'INPUT-SHA256.json').write_text(json.dumps(manifest, indent=2) + '\n')
PY
qemu-img create -f qcow2 -F qcow2 -b "$vm/base.qcow2" "$vm/work.qcow2" 16G
printf 'instance-id: shield-debian-build-v1\nlocal-hostname: shield-build-vm\n' > "$vm/seed/meta-data"
cat > "$vm/seed/user-data" <<'EOF'
#cloud-config
runcmd:
  - [bash, -c, 'mkdir -p /mnt/input; mount -t 9p -o trans=virtio,version=9p2000.L,ro input /mnt/input; bash /mnt/input/debian/vm-guest.sh || poweroff']
EOF
genisoimage -quiet -output "$vm/seed.iso" -volid cidata -joliet -rock "$vm/seed/user-data" "$vm/seed/meta-data"
echo "Prepared disposable ARM64 VM input and cloud-init seed."
