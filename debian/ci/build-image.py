#!/usr/bin/env python3
"""Rebuild packages + fresh Debian root and publish only after exact-image VM PASS."""
import argparse
import hashlib
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shield_build.ci_inputs import COMPONENTS, ROOT, check_sdk, digest
from shield_build.appliance_sbom import appliance_sbom


def publication(output, sdk, lock, vm, bootstrap):
    """Fixed allowlist: no private kit, builder image, recovery blobs or raw logs."""
    if vm.get('status') != 'PASS' or vm.get('qemu_exit') != 0:
        raise ValueError('Successful VM verification required before publication')
    image = output/'image/usb-disk-appliance.img'
    if vm['source_image_sha256'] != digest(image):
        raise ValueError('VM did not verify this image')
    target = output/'publish'
    target.mkdir(exist_ok=False)
    compressed = target/'usb-disk-appliance.img.xz'
    with image.open('rb') as src, lzma.open(compressed, 'wb', preset=1) as dst:
        shutil.copyfileobj(src, dst, 4*1024**2)
    # Independent decompression catches a truncated or damaged upload candidate.
    with lzma.open(compressed, 'rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != vm['source_image_sha256']:
            raise ValueError('Compressed image readback mismatch')
    (target/'usb-disk-appliance.img.sha256').write_text(vm['source_image_sha256']+'  usb-disk-appliance.img\n')
    for source, name in ((sdk/'payload/boot-hevc-server.img', 'boot-hevc-server.img'),
                         (ROOT/'debian/windows/Verify-Session.ps1', 'Verify-Session.ps1'),
                         (output/'image/OFFLINE-CHECK.json', 'OFFLINE-CHECK.json'),
                         (output/'vm-media/VM-CHECK.json', 'VM-CHECK.json'),
                         (output/'packages/BUILD.json', 'PACKAGES.json')):
        shutil.copy2(source, target/name)
    proof = dict(scope='CI package/OS build and generic ARM64 VM; Shield hardware acceptance separate',
                 source_commit=os.environ.get('GITHUB_SHA', 'local-validation'),
                 input_kit_sha256=lock['archive_sha256'], source_only_build=False,
                 hardware_and_media='Imported reviewed checksum-pinned inputs; not rebuilt by this workflow',
                 assembly_mode=bootstrap['assembly_mode'], kernel=vm['kernel'],
                 packages={k:v for k,v in bootstrap['packages'].items() if k.startswith('shield-')},
                 image_bytes=image.stat().st_size, image_sha256=vm['source_image_sha256'],
                 physical_usb_written=False, device_flashed=False, shutdown_durability='OPEN',
                 hdr_tonemapping=False, hardware_encoding=False)
    (target/'BUILD-PROVENANCE.json').write_text(json.dumps(proof, indent=2)+'\n')
    (target/'README.md').write_text('''# Debian Shield CI image

Extract usb-disk-appliance.img.xz, then image the whole external USB disk.
This is a fresh bring-up factory image (shield / shield), not a state migration.
Back up current settings/media first. No SSH login or host keys are embedded.
Jellyfin requires initial setup; web console8080, Jellyfin8096, SSH22.

boot-hevc-server.img is the reviewed a04 recovery-only HDMI-preserving payload.
An already installed matching payload does not require reflashing. Never flash
DTB/bootloader/internal userdata; do not use fastboot boot or relock.
Exact-image ARM64 VM tests are not Tegra/cboot/physical USB acceptance.
Shutdown write durability remains unresolved; keep backups and inspect logs.
HDR tone mapping/hardware encoding, production Wi-Fi identity and unattended
Linux re-entry are not certified. Stock Android recovery and the private CI
input kit are intentionally absent; establish matching recovery separately.
Verify with Verify-Session.ps1 -Directory . before reviewing deployment.
''')
    bom = appliance_sbom(bootstrap, vm['source_image_sha256'], digest(target/'boot-hevc-server.img'))
    (target/'SBOM.cdx.json').write_text(json.dumps(bom, indent=2)+'\n')
    entries = [dict(name=p.name, bytes=p.stat().st_size, sha256=digest(p)) for p in sorted(target.iterdir())]
    (target/'manifest.json').write_text(json.dumps(dict(scope=proof['scope'], artifacts=entries), indent=2)+'\n')
    (target/'SHA256SUMS').write_text(''.join(e['sha256']+'  '+e['name']+'\n' for e in entries))
    for entry in entries:
        if digest(target/entry['name']) != entry['sha256']:
            raise ValueError('Publication readback mismatch')
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', type=Path, required=True)
    parser.add_argument('--lock', type=Path, default=ROOT/'debian/ci/inputs.lock.json')
    parser.add_argument('--output', type=Path, default=ROOT/'build/ci-image')
    args = parser.parse_args()
    sdk = args.sdk.resolve(strict=True)
    output = args.output.resolve()
    if not sdk.is_relative_to(ROOT/'build') or not output.is_relative_to(ROOT/'build') or output.exists():
        parser.error('Explicit SDK and fresh output under build/ required')
    lock = json.loads(args.lock.read_text())
    check_sdk(sdk, lock)
    output.mkdir()
    env = dict(os.environ, PYTHONPATH=str(ROOT/'debian'))
    env.pop('DEBIAN_OUTPUT_DIR', None)
    env.pop('SHIELD_KERNEL_CONFIG', None)
    def run(label, command, extra_env=None):
        with (output/(label+'.log')).open('w') as log:
            subprocess.run(command, cwd=ROOT, env=dict(env, **(extra_env or {})), stdout=log, stderr=subprocess.STDOUT, check=True)
        print('PASS '+label, flush=True)
    run('kernel-config', ['bash', 'debian/check-kernel.sh'], {'SHIELD_KERNEL_CONFIG':str(sdk/'kernel/.config')})
    run('local-tests', ['bash', 'debian/test.sh'])
    command = ['python3', 'debian/build-appliance-packages.py', str(output/'packages'),
               '--manifest', 'debian/appliance/full.json']
    for name, relative in COMPONENTS.items():
        command += ['--input', name+'='+str(sdk/relative)]
    run('packages', command)
    run('bootstrap-input', ['python3', 'debian/prepare-appliance-bootstrap.py',
        '--packages', str(output/'packages'), '--modules', str(sdk/'modules'),
        '--kernel-build', str(sdk/'kernel'), '--firmware', str(sdk/'firmware'),
        '--decoder-firmware', str(sdk/'firmware'), '--wifi-firmware', str(sdk/'wifi'),
        '--output', str(output/'bootstrap-input')])
    def vm_args(image, evidence):
        return ['python3', 'debian/verify-prepared-vm.py', str(image), str(evidence),
                '--profile', 'vic', '--kernel-build', str(sdk/'kernel'),
                '--initramfs', str(sdk/'initramfs/firmware.cpio.gz')]
    run('bootstrap', vm_args(sdk/'builder/usb-disk.img', output/'bootstrap-native')+
        ['--bootstrap-appliance', str(output/'bootstrap-input')])
    image = output/'image'
    image.mkdir()
    shutil.copyfile(output/'bootstrap-native/exchange/rootfs.tar', image/'rootfs.tar')
    run('rootfs', ['bash', 'debian/make-rootfs-image.sh'], {'DEBIAN_OUTPUT_DIR':str(image)})
    run('offline', ['python3', 'debian/check-prepared-image.py', str(image)])
    run('usb-image', ['bash', 'debian/make-usb-image.sh', 'rootfs', 'usb-disk-appliance'], {'DEBIAN_OUTPUT_DIR':str(image)})
    run('vm-media', vm_args(image/'usb-disk-appliance.img', output/'vm-media')+['--media-test'])
    vm = json.loads((output/'vm-media/VM-CHECK.json').read_text())
    require = (vm.get('status') == 'PASS' and vm.get('qemu_exit') == 0 and
               vm.get('failed_units') == 0 and vm.get('jellyfin_http') == 200 and
               vm.get('web_http') in (200, 401) and vm.get('private_identity_generated') and
               vm.get('module_layout') == 'single-paired-kernel' and
               vm.get('smb_transfer', {}).get('wrong_password_refused') and
               vm.get('smb_missing', {}).get('share_unavailable') and
               all(vm.get('media_test', {}).get(k) for k in ('registered_media_activated',
                   'account_created_on_demand', 'mount_first_account_ordering', 'missing_media_root_fallback_absent')))
    if not require:
        raise ValueError('Fresh exact-image acceptance failed; no image publication')
    bootstrap = json.loads((output/'bootstrap-native/exchange/BOOTSTRAP-CHECK.json').read_text())
    if bootstrap['assembly_mode'] != 'mmdebstrap':
        raise ValueError('CI requires clean bootstrap, not factory refresh')
    print(publication(output, sdk, lock, vm, bootstrap), flush=True)


if __name__ == '__main__':
    main()
