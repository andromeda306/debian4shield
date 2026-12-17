#!/usr/bin/env bash
# Emulates a disposable ARM64 Debian VM. Only its virtual disks/output are writable.
source "$(dirname "$0")/lib.sh"
need qemu-system-aarch64
vm=${DEBIAN_VM_DIR:-"$ROOT/build/debian-vm"}
[[ $vm == "$ROOT"/build/* && $(realpath -m "$vm") == "$vm" ]] || die "VM directory must be a real path inside build/"
[[ -f $vm/work.qcow2 && -f $vm/seed.iso ]] || die "prepare the VM first"
tools="$ROOT/build/host-tools/root/usr/share"
firmware=${DEBIAN_VM_FIRMWARE:-$tools/AAVMF/AAVMF_CODE.fd}
[[ -f $firmware ]] || die "set DEBIAN_VM_FIRMWARE to AAVMF_CODE.fd"
exec qemu-system-aarch64 -machine virt -cpu cortex-a72 -smp 4 -m 4096 \
  -nodefaults -display none -serial stdio -monitor "unix:$vm/monitor.sock,server=on,wait=off" -bios "$firmware" \
  -drive "file=$vm/work.qcow2,if=virtio,format=qcow2" \
  -drive "file=$vm/seed.iso,if=virtio,format=raw,readonly=on" \
  -netdev user,id=net0 -device virtio-net-pci,netdev=net0,romfile= \
  -virtfs "local,path=$vm/input,mount_tag=input,security_model=none,readonly=on" \
  -virtfs "local,path=$vm/output,mount_tag=output,security_model=none" \
  -no-reboot
