#!/usr/bin/env python3
"""Package the prepared external-root image and separate boot experiments."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import zipfile
from shield_build.integrity import digest

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image_directory', type=Path)
    parser.add_argument('--consolidated', action='store_true')
    args = parser.parse_args()
    source = args.image_directory.resolve(strict=True)
    if not source.is_relative_to(ROOT/'build'):
        parser.error('image directory must remain under build/')
    subprocess.run(['python3', str(ROOT/'debian/check-prepared-image.py'), str(source)], check=True)
    disk = source/'usb-disk-prepared.img'
    if digest(disk) != (source/'usb-disk-prepared.img.sha256').read_text().split()[0]:
        raise ValueError('Disk image checksum mismatch')
    receipts = {}
    for name, directory in [('headless', 'vm-headless-final'), ('decoder', 'vm-decoder-final'), ('poweroff', 'vm-poweroff-final')]:
        receipt = json.loads((source/directory/'VM-CHECK.json').read_text())
        if receipt['status'] != 'PASS' or receipt['jellyfin_http'] != 200 or receipt['qemu_exit'] != 0:
            raise ValueError('VM validation failed: '+name)
        receipts[name] = receipt
    for script in ('check-headless-payload.py', 'check-decoder-payload.py', 'check-poweroff-payload.py'):
        subprocess.run(['python3', str(ROOT/'debian'/script)], check=True)
    tests = source/'local-tests.log'
    if not re.search(r'\nOK(?: \(skipped=\d+\))?\s*\Z', tests.read_text()):
        raise ValueError('Available local tests did not pass')
    stock = ROOT/'build/ota-analysis/stock-9.2.4/recovery.img'
    if digest(stock) != 'ebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d':
        raise ValueError('Stock recovery checksum mismatch')
    prefix = 'shield-consolidated-' if args.consolidated else 'shield-prepared-'
    output = ROOT/'build/releases'/datetime.now(timezone.utc).strftime(prefix+'%Y%m%dT%H%M%SZ')
    output.mkdir(exist_ok=False)
    files = {
        ('usb-disk-consolidated.img' if args.consolidated else 'usb-disk-prepared.img'): disk,
        'boot-server.img': ROOT/'build/boot-uboot-darcy-supported-poweroff-test.img',
        'SHUTDOWN_TEST.md': ROOT/'debian/SHUTDOWN_TEST.md',
        'FILESYSTEM_RECOVERY.md': ROOT/'debian/FILESYSTEM_RECOVERY.md',
        'boot-working-headless.img': ROOT/'build/boot-uboot-darcy-supported-headless.img',
        'boot-decoder-test.img': ROOT/'build/boot-uboot-darcy-supported-decoder-test.img',
        'boot-poweroff-test.img': ROOT/'build/boot-uboot-darcy-supported-poweroff-test.img',
        'stock-9.2.4-recovery.img': stock,
        'Verify-Session.ps1': ROOT/'debian/windows/Verify-Session.ps1',
        'DECODER_SESSION.md': ROOT/'debian/DECODER_SESSION.md',
        'RESOURCE_POLICY.md': ROOT/'debian/RESOURCE_POLICY.md',
        'WEB_CONSOLE.md': ROOT/'debian/WEB_CONSOLE.md',
        'STOCK_RECOVERY.md': ROOT/'debian/STOCK_RECOVERY.md',
        'local-tests-available.log': tests,
        'OFFLINE-CHECK.json': source/'OFFLINE-CHECK.json',
        'DECODER-PAYLOAD-CHECK.json': ROOT/'build/decoder-research/DECODER-PAYLOAD-CHECK.json',
        'POWEROFF-PAYLOAD-CHECK.json': ROOT/'build/shutdown-research/POWEROFF-PAYLOAD-CHECK.json',
    }
    if args.consolidated:
        update = json.loads((source/'PACKAGE-UPDATES.json').read_text())
        if update.get('status')!='PASS' or update.get('remaining_updates')!=0:
            raise ValueError('Fresh signed package update check required')
        files.update({
            'PACKAGE-UPDATES.json':source/'PACKAGE-UPDATES.json',
            'UPSTREAM-CHECK.json':source/'UPSTREAM-CHECK.json',
            'H264_STATUS.md':ROOT/'debian/H264_STATUS.md',
            'DECODER-CHECKPOINT.json':source/'DECODER-CHECKPOINT.json',
            'dependencies.lock.json':ROOT/'debian/web-console/dependencies.lock.json',
            'Inspect-UsbImage.ps1':ROOT/'debian/windows/Inspect-UsbImage.ps1',
            'Backup-UsbRoot.ps1':ROOT/'debian/windows/Backup-UsbRoot.ps1',
            'GPU_ROADMAP.md':ROOT/'debian/GPU_ROADMAP.md',
        })
    for name, path in files.items():
        subprocess.run(['cp', '--reflink=auto', '--sparse=always', '--', str(path), str(output/name)], check=True)
    (output/'VM-CHECKS.json').write_text(json.dumps(receipts, indent=2)+'\n')
    (output/'README.md').write_text('''# Prepared Debian 13 ARM64 USB image

Use usb-disk-prepared.img as a whole-disk image for external USB storage.
Writing it replaces the target drive's partitions and contents. Preserve anything
you need from the old USB first. Never send this file to Fastboot.

Start with boot-server.img in the recovery slot. It starts the normal
server with GPU/video drivers disabled. Its initial root mount is read-only so
Debian can check ext4 before the normal read-write remount. This updated payload
requires its own hardware boot validation. The USB image already includes matching
modules for this kernel, the decoder kernel and the separate poweroff kernel.
The initial Linux and web-console login is shield / shield. Change it after
bring-up. Console: http://<Shield-IP>:8080; Jellyfin: http://<Shield-IP>:8096.
Jellyfin starts with a fresh setup wizard; old accounts/media/settings are not
copied. Machine ID and SSH host keys are created uniquely at first boot.

## Flash once, reuse the installed image

A recovery flash persists. For later boots of that same image select Boot
recovery kernel in the Shield bootloader; do not reflash it each time. Booting
stock Android can restore stock recovery, requiring another Linux recovery flash.
Changing to a different bundled kernel also requires replacing the recovery
image. This release does not add USB kernel loading or automatic cold-start
selection, and leaves Android's normal boot slot unchanged.

## Separate attended experiments

boot-decoder-test.img uses 7.3.3-shield-decoder. Jellyfin is intentionally masked
for this experiment. 3D/display ownership is isolated; tegra_drm has a manual
load guard. Firmware, private VA-API libraries and the tiny MPEG2 fixture are
already staged, so skip the addon installation in DECODER_SESSION.md. Read its
attended acceptance gates before loading any engine. Hardware decode is unproven.

boot-poweroff-test.img uses 7.3.3-shield-poweroff with the isolated a04 PMIC
handler and device-tree opt-in. It retains the normal headless server policy.
Its generic VM poweroff result does not exercise the Shield PMIC. Physical
shutdown passed one attended Shield test on 2026-11-13; repeated cycles and
final filesystem checks remain pending. boot-server.img is the same poweroff
payload under the normal server entry name. The USB includes bounded diagnostics and
a late console marker; neither guarantees that the final unmount was recorded.
Keep boot-working-headless.img as Linux fallback. The decoder and poweroff
patches are intentionally separate experiments; no combined result is claimed.

## Verification and deployment scope

Run Verify-Session.ps1 locally against this directory to check file integrity.
VM-CHECKS.json records exact image boots with all three kernels, guest HTTP
readiness, root-fsck execution and clean QEMU exits. Tegra hardware, cboot and
physical poweroff are not emulated. local-tests-available.log records this build
validation run.

This image uses a clean factory filesystem rather than the damaged deployment.
A verified backup of that deployment was repaired only on a host working copy:
journal replay and one inode link-count correction passed a second fsck, but the
unexpected capture/journal alias remained. The cause of write loss is unresolved.
Initial read-only root enables Debian root-fsck; it is not a guarantee against
USB hardware failures or unsafe power loss. Keep the original backup privately.
The current GPT inspection passed; no physical disk repair was performed.

The user deploys using native Windows tools. No device or physical disk was
written by the build. Keep recovery-slot writes separate from USB imaging.
Do not flash Android boot/DTB, low firmware, partition tables or userdata, use
fastboot boot, run flash-all or relock. The authenticated stock 9.2.4 recovery
is a recovery-only Android rollback, not the Linux fallback. This private kit
includes stock firmware material; preserve it privately.
''')
    if args.consolidated:
        (output/'README.md').write_text((ROOT/'debian/CONSOLIDATED_RELEASE.md').read_text())
    entries = [{'name': path.name, 'bytes': path.stat().st_size, 'sha256': digest(path)}
               for path in sorted(output.iterdir()) if path.is_file()]
    (output/'manifest.json').write_text(json.dumps({
        'scope': 'host filesystem and ARM64 virt VM verified; new hardware experiments pending',
        'physical_usb_written': False, 'device_flashed': False,
        'automatic_linux_cold_start': False, 'usb_kernel_loading': False,
        'artifacts': entries}, indent=2)+'\n')
    (output/'SHA256SUMS').write_text(''.join(f"{item['sha256']}  {item['name']}\n" for item in entries))
    archive = output.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=1) as packed:
        for path in sorted(output.iterdir()):
            packed.write(path, output.name+'/'+path.name)
    with zipfile.ZipFile(archive) as packed:
        if packed.testzip() is not None:
            raise ValueError('Release archive verification failed')
    archive.with_suffix('.zip.sha256').write_text(digest(archive)+'  '+archive.name+'\n')
    (source/'RELEASE.txt').write_text(str(output)+'\n')
    print(output, flush=True)
    print(archive, flush=True)


if __name__ == '__main__':
    main()
