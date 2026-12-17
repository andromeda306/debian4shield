#!/usr/bin/env bash
# Runs only inside a disposable native ARM64 VM; never on the build host.
set -euo pipefail
[[ $(uname -m) == aarch64 && $(id -u) == 0 ]] || exit 1
mkdir -p /mnt/input /mnt/output
mountpoint -q /mnt/input || mount -t 9p -o trans=virtio,version=9p2000.L,ro input /mnt/input
mount -t 9p -o trans=virtio,version=9p2000.L output /mnt/output
finish() {
  local vm_status=$?
  echo "$vm_status" > /mnt/output/exit-status
  sync
  poweroff
}
trap finish EXIT
exec > >(tee /mnt/output/guest-build.log) 2>&1
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends mmdebstrap fakeroot kmod e2fsprogs \
  systemd-container curl openssh-client sshpass
cp -a /mnt/input /work
mkdir -p /work/build/debian
cd /work
[[ ! -f debian/build-profile.env ]] || source debian/build-profile.env
bash debian/build-rootfs.sh --build --native-root
cp --sparse=always /work/build/debian/rootfs.tar /work/build/debian/rootfs.img \
  /work/build/debian/SHA256SUMS /mnt/output/
source /work/debian/lib.sh

# Test an extracted copy; never personalize the reusable rootfs artifacts.
mkdir /work/testroot
tar --numeric-owner -xpf /mnt/output/rootfs.tar -C /work/testroot
test ! -e /work/testroot/home/shield/.ssh/authorized_keys
test ! -e /work/testroot/etc/shield/authorized_keys
test -z "$(find /work/testroot/etc/ssh -name 'ssh_host_*' -print -quit)"
test -z "$(chroot /work/testroot dpkg --audit)"
# Container shares the disposable VM network; avoid conflicting managers. These
# masks apply to the extracted test copy only, not the delivered tar/image.
for unit in systemd-networkd.service systemd-resolved.service \
  systemd-timesyncd.service darcy-thermal-guard.service \
  systemd-networkd-wait-online.service shield-capture-boot.service; do
  # Project units are regular files in /etc, which systemctl mask refuses to
  # replace. This is only the disposable extracted copy, never the artifact.
  ln -sf /dev/null "/work/testroot/etc/systemd/system/$unit"
done
systemctl stop ssh.service ssh.socket || true
systemd-nspawn --boot --directory=/work/testroot --machine=shield-test \
  > /mnt/output/container.log 2>&1 &
if [[ $DEBIAN_JELLYFIN == yes ]]; then
  for attempt in $(seq 180); do
    if curl -fsS http://127.0.0.1:8096/System/Info/Public > /mnt/output/jellyfin-public.json; then break; fi
    sleep 2
  done
  test -s /mnt/output/jellyfin-public.json
fi
ssh_options=(-F /dev/null -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/work/test-known-hosts)
if [[ $DEBIAN_ACCESS_MODE == key-only ]]; then
  if systemctl -M shield-test is-active --quiet ssh.service; then
    echo 'FAIL: SSH started without a deployment key' >&2
    exit 1
  fi
  ssh-keygen -q -t ed25519 -N '' -f /work/test-login-key
  cp /work/test-login-key.pub /work/testroot/etc/shield/authorized_keys
  systemctl -M shield-test start ssh.service
  ssh_command=(ssh -i /work/test-login-key -o BatchMode=yes)
else
  ssh_command=(sshpass -p "$DEBIAN_INITIAL_PASSWORD" ssh)
fi
"${ssh_command[@]}" "${ssh_options[@]}" "$DEBIAN_ADMIN@127.0.0.1" \
  'test "$(sudo -n id -u)" = 0 && uname -r' > /mnt/output/ssh-smoke.txt
systemctl -M shield-test status ssh --no-pager > /mnt/output/service-status.txt
systemctl -M shield-test poweroff
echo 'PASS: signed-package ARM64 rootfs built; configured access-mode SSH/sudo tested; Jellyfin HTTP checked when enabled.' \
  > /mnt/output/validation.txt
