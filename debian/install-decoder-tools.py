#!/usr/bin/env python3
"""Install a verified inert decoder addon; never load drivers or change boot files."""
import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile
import stage_files

GUARD = b'blacklist tegra_drm\ninstall tegra_drm /bin/false\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true', help='otherwise check only')
    args = parser.parse_args()
    kit = Path(__file__).resolve().parent
    manifest = json.loads((kit/'payload-manifest.json').read_text())
    release = manifest['kernel_release']
    if release != '7.3.3-shield-decoder':
        raise ValueError('Unreviewed kernel release')
    stage_files.PREFIXES = ('opt/shield-decoder-test/', f'usr/lib/modules/{release}/',
        'usr/lib/firmware/nvidia/tegra210/', 'usr/share/doc/shield-decoder-firmware/')
    entries = stage_files.checked_files(kit/'payload', manifest)
    if os.uname().machine != 'aarch64' or b'P2894-0050-a04' not in Path('/proc/device-tree/model').read_bytes():
        raise ValueError('Expected ARM64 Shield a04')
    if Path('/sys/module/tegra_drm').exists():
        raise ValueError('Stage before tegra_drm activation')
    if os.uname().release not in ('7.3.3-shield-candidate', release):
        raise ValueError('Unexpected running kernel')
    guard = Path('/etc/modprobe.d/91-shield-decoder-manual.conf')
    if guard.is_symlink() or guard.parent.is_symlink() or (guard.exists() and guard.read_bytes() != GUARD):
        raise ValueError('Refusing different/symlink driver guard')
    needed = sum(source.stat().st_size for source, target, _ in entries if not target.exists())
    if shutil.disk_usage('/').free-needed < 2*1024**3:
        raise ValueError('Would leave less than2GiB free for Jellyfin fallback')
    print(f'PASS: {len(entries)} files checked; new files require {needed} bytes.')
    if not args.install:
        print('Check only. No writes or driver loads.')
        return
    if os.geteuid() != 0:
        raise ValueError('Installation requires root')
    # Guard first; only the new release tree is copied. Existing modules remain.
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary)/'guard'
        source.write_bytes(GUARD)
        stage_files.atomic_copy(source, guard, 0o644)
    for source, target, mode in entries:
        stage_files.atomic_copy(source, target, mode)
    print('Installed matching modules, private VA-API dependencies and firmware.')
    print('No driver activation, service/boot change, ldconfig, depmod or reboot.')


if __name__ == '__main__':
    main()
