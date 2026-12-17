#!/usr/bin/env bash
# Build artifacts only; no adb, fastboot, mount, or block-device writes.
case ${1:-} in
  diagnostic|terminal|supported-terminal|supported-headless|supported-gpu-test|supported-decoder-test|supported-poweroff-test|supported-vic-test|supported-vic-server|supported-vic-bootfb-test)
    export DEBIAN_BOOT_PROFILE=$1 ;;
esac
source "$(dirname "$0")/lib.sh"
case ${1:-} in
  uboot) bash "$ROOT/scripts/05-build-u-boot.sh"; bash "$ROOT/scripts/06-make-bootimg.sh" --probe ;;
  kernel)
    bash "$DEBIAN_KERNEL_BUILDER"
    ;;
  payload|diagnostic|terminal|supported-terminal|supported-headless|supported-gpu-test|supported-decoder-test|supported-poweroff-test|supported-vic-test|supported-vic-server|supported-vic-bootfb-test)
    if [[ -n ${SYSTEM_KERNEL_BUILD:-} ]]; then export SHIELD_KERNEL_CONFIG="$SYSTEM_KERNEL_BUILD/.config"; fi
    "$DEBIAN_DIR/check-kernel.sh"
    bash "$ROOT/scripts/12-make-payload.sh" --system
    ;;
  *) die "usage: debian/build-boot.sh uboot|kernel|payload|diagnostic|terminal|supported-terminal|supported-headless|supported-gpu-test|supported-decoder-test|supported-poweroff-test|supported-vic-test|supported-vic-server|supported-vic-bootfb-test" ;;
esac
