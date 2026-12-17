#!/usr/bin/env bash
# Boot-test a disposable overlay on QEMU's virtual ARM64 board. Defaults to
# the actual target kernel; a generic Debian kernel is available for comparison.
# All disk writes target regular files under build/debian-smoke.
source "$(dirname "$0")/lib.sh"
name=${DEBIAN_SMOKE_NAME:-debian-smoke}
[[ $name =~ ^[a-z0-9-]+$ ]] || die "invalid smoke test name"
out="$ROOT/build/$name"
case ${1:-} in
  --prepare)
    need sfdisk qemu-img ssh-keygen mke2fs dd truncate
    source_image=${DEBIAN_SMOKE_ROOTFS:-$ROOT/build/debian/rootfs.img}
    [[ -f $source_image && ! -L $source_image && $(realpath "$source_image") == "$ROOT/build/"* ]] || die "need regular rootfs image under build/"
    [[ ! -e $out/disk.raw ]] || die "smoke VM disk already exists"
    mkdir -p "$out/provision"
    sectors=$(( $(stat -c %s "$source_image") / 512 ))
    truncate -s "$(( (sectors + 32768) * 512 ))" "$out/disk.raw"
    printf 'label: gpt\nstart=2048, size=%s, name=darcy-root, type=B921B045-1DF0-41C3-AF44-4C6F280D3FAE\n' "$sectors" |
      sfdisk -q "$out/disk.raw"
    dd if="$source_image" of="$out/disk.raw" bs=1M seek=1 conv=notrunc,sparse status=none
    qemu-img create -f qcow2 -F raw -b "$out/disk.raw" "$out/overlay.qcow2"
    ssh-keygen -q -t ed25519 -N '' -C disposable-vm-test -f "$out/login-key"
    cp "$out/login-key.pub" "$out/provision/authorized_keys"
    mke2fs -q -t ext4 -L SHIELDSETUP -d "$out/provision" "$out/provision.img" 32M
    echo "Prepared disposable image overlay and separate provisioning media."
    ;;
  --run)
    need qemu-system-aarch64
    [[ -f $out/overlay.qcow2 ]] || die "run --prepare first"
    default_kernel=shield
    [[ $DEBIAN_BOOT_PROFILE != supported-* ]] || default_kernel=candidate
    case ${DEBIAN_SMOKE_KERNEL:-$default_kernel} in
      shield)
        kernel="$ROOT/build/linux/arch/arm64/boot/Image"
        initrd="$ROOT/build/system/initramfs.cpio.gz"
        ;;
      generic)
        kernel="$ROOT/build/debian-vm/vmlinuz"
        initrd="$ROOT/build/debian-vm/initrd"
        ;;
      candidate)
        kernel="$DEBIAN_CANDIDATE_BUILD/arch/arm64/boot/Image"
        initrd="$ROOT/build/system/initramfs.cpio.gz"
        ;;
      *) die "DEBIAN_SMOKE_KERNEL must be shield, generic or candidate" ;;
    esac
    [[ -f $kernel && -f $initrd ]] || die "selected kernel/initramfs not available"
    provision=()
    skip_provision=${DEBIAN_SMOKE_SKIP_PROVISION:-}
    if [[ -z $skip_provision ]]; then
      if [[ $DEBIAN_ACCESS_MODE == bringup ]]; then skip_provision=yes; else skip_provision=no; fi
    fi
    case $skip_provision in
      no) provision=(-drive "file=$out/provision.img,if=virtio,format=raw,readonly=on") ;;
      yes) ;;
      *) die "DEBIAN_SMOKE_SKIP_PROVISION must be yes or no" ;;
    esac
    media_drive=()
    if [[ -n ${DEBIAN_SMOKE_MEDIA_IMAGE:-} ]]; then
      [[ -f $DEBIAN_SMOKE_MEDIA_IMAGE && ! -L $DEBIAN_SMOKE_MEDIA_IMAGE && $(realpath "$DEBIAN_SMOKE_MEDIA_IMAGE") == "$ROOT/build/"* ]] || die "media test image must be a regular build/ file"
      media_drive=(-drive "file=$DEBIAN_SMOKE_MEDIA_IMAGE,if=virtio,format=raw")
    fi
    exec qemu-system-aarch64 -machine virt -cpu cortex-a72 -smp 4 -m 3072 \
      -nodefaults -display none -serial stdio \
      -monitor "unix:$out/monitor.sock,server=on,wait=off" \
      -kernel "$kernel" -initrd "$initrd" \
      -append "console=ttyAMA0 root=PARTLABEL=darcy-root rootwait rw panic=10 ${DEBIAN_SMOKE_EXTRA_ARGS:-}" \
      -drive "file=$out/overlay.qcow2,if=virtio,format=qcow2" \
      "${provision[@]}" \
      "${media_drive[@]}" \
      -netdev user,id=net0,hostfwd=tcp:127.0.0.1:22222-:22,hostfwd=tcp:127.0.0.1:18096-:8096,hostfwd=tcp:127.0.0.1:18080-:8080,hostfwd=tcp:127.0.0.1:1445-:445 \
      -device virtio-net-pci,netdev=net0,romfile= -no-reboot
    ;;
  *) die "usage: debian/smoke-vm.sh --prepare|--run" ;;
esac
