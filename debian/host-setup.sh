#!/usr/bin/env bash
# Installs host tools only. Never connects to the Shield or writes a disk.
set -euo pipefail
[[ ${1:-} == --install ]] || {
  echo "Usage: debian/host-setup.sh --install (installs Debian host packages using sudo)"
  exit 0
}
sudo apt-get update
sudo apt-get install --no-install-recommends \
  build-essential git curl ca-certificates gnupg openssl debian-archive-keyring \
  gcc-aarch64-linux-gnu binutils-aarch64-linux-gnu bc flex bison \
  libssl-dev libelf-dev swig python3 python3-pyelftools python3-setuptools \
  device-tree-compiler u-boot-tools mkbootimg mmdebstrap qemu-user qemu-user-binfmt \
  uidmap fakeroot e2fsprogs kmod cpio gzip xz-utils zstd openssh-client \
  libarchive-tools android-sdk-libsparse-utils shellcheck
