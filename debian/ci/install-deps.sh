#!/usr/bin/env bash
# Debian 13 CI container only; host packages, no device discovery or disk writes.
set -euo pipefail
[[ $(id -u) == 0 ]] || { echo 'Run inside the root-owned Debian 13 CI container.' >&2; exit 1; }
source /etc/os-release
[[ $ID == debian && $VERSION_ID == 13 ]] || { echo 'Debian 13 required.' >&2; exit 1; }
export DEBIAN_FRONTEND=noninteractive
apt-get update --error-on=any
apt-get install -y --no-install-recommends \
  bash build-essential git ca-certificates curl gh openssl gnupg \
  gcc-aarch64-linux-gnu g++-aarch64-linux-gnu binutils-aarch64-linux-gnu \
  python3 python3-venv python3-aiohttp python3-yaml python3-pyelftools \
  libva-dev libdrm-dev fakeroot proot openssh-server sudo logrotate \
  e2fsprogs fdisk kmod cpio gzip xz-utils zstd shellcheck device-tree-compiler \
  qemu-user qemu-system-arm qemu-utils mmdebstrap debian-archive-keyring
# sshd -T validates the policy without launching a daemon. Debian's package
# does not guarantee that the runtime directory exists in a service-less container.
install -d -m 0755 /run/sshd
mkdir -p build/web-console build/decoder-research/sysroot/root/usr/include
# Tests use the public, architecture-independent VA definitions, not cached drivers.
cp -a /usr/include/va build/decoder-research/sysroot/root/usr/include/
python3 -m venv build/ci-tools
build/ci-tools/bin/pip install --require-hashes --only-binary=:all: --no-deps \
  -r debian/ci/requirements.txt
# Keep the existing bounded SMB VM helper's explicit import location.
mkdir -p build/samba-test/python
python3 - <<'PY'
import pathlib, shutil
for source in pathlib.Path('build/ci-tools/lib').glob('python*/site-packages/*'):
    if source.name not in ('__pycache__',):
        target = pathlib.Path('build/samba-test/python') / source.name
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        else:
            shutil.copy2(source, target)
PY

# Official actionlint release, pinned independently of mutable download tags.
curl -fsSL --retry 3 https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz -o build/actionlint_1.7.12_linux_amd64.tar.gz
(cd build && sha256sum -c ../debian/ci/actionlint.sha256)
tar -xzf build/actionlint_1.7.12_linux_amd64.tar.gz -C build/ci-tools/bin actionlint
