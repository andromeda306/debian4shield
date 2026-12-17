#!/usr/bin/env python3
"""Stage verified, inert GPU dependencies. Never loads drivers or updates boot files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

GUARD = b'blacklist nouveau\ninstall nouveau /bin/false\n'
PREFIXES = ('opt/shield-gpu-test/', 'usr/lib/firmware/nvidia/gm20b/',
            'usr/share/doc/shield-gm20b-firmware/', 'usr/share/shield-build/')


def checked_files(payload, manifest, destination=Path('/')):
    entries = []
    for name, item in manifest['files'].items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts or not name.startswith(PREFIXES):
            raise ValueError('Disallowed payload path: ' + name)
        source, target = payload / relative, destination / relative
        if source.is_symlink() or not source.is_file():
            raise ValueError('Payload must contain ordinary files: ' + name)
        source.resolve().relative_to(payload.resolve())
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != item['sha256'] or item['mode'] not in (0o644, 0o755):
            raise ValueError('Invalid payload checksum/mode: ' + name)
        # Refuse destination symlinks, including any parent directory.
        for part in (target, *target.parents):
            if part.is_symlink():
                raise ValueError('Destination symlink: ' + str(part))
            if part == destination:
                break
        if target.exists() and (not target.is_file() or target.read_bytes() != data):
            raise ValueError('Existing different destination: ' + str(target))
        entries.append((source, target, item['mode']))
    if not entries:
        raise ValueError('Empty payload')
    return entries


def atomic_copy(source, target, mode):
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.gpu-stage-', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as out, source.open('rb') as inp:
            shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
            os.fchmod(out.fileno(), mode)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true', help='otherwise check only')
    args = parser.parse_args()
    kit = Path(__file__).resolve().parent
    manifest = json.loads((kit / 'payload-manifest.json').read_text())
    entries = checked_files(kit / 'payload', manifest)
    model = Path('/proc/device-tree/model').read_bytes()
    if b'P2894-0050-a04' not in model or os.uname().machine != 'aarch64':
        raise ValueError('Expected the ARM64 Shield a04')
    status = Path('/proc/device-tree/gpu@57000000/status').read_bytes().rstrip(b'\0')
    if status != b'disabled' or 'module_blacklist=nouveau,tegra_drm,lm90' not in Path('/proc/cmdline').read_text().split():
        raise ValueError('Stage only under the working GPU-disabled headless boot')
    if Path('/sys/module/nouveau').exists():
        raise ValueError('Nouveau is already loaded')
    guard = Path('/etc/modprobe.d/90-shield-gpu-manual.conf')
    if guard.is_symlink() or (guard.exists() and guard.read_bytes() != GUARD):
        raise ValueError('Refusing to replace a different driver guard')
    print(f'PASS: {len(entries)} files verified; GPU disabled and kernel-blacklisted.')
    if not args.install:
        print('Check only. No writes or driver loads.')
        return
    if os.geteuid() != 0:
        raise ValueError('Installation requires root')
    # Guard first, so a partially completed install still blocks automatic loading.
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary) / 'guard'
        source.write_bytes(GUARD)
        atomic_copy(source, guard, 0o644)
    for source, target, mode in entries:
        atomic_copy(source, target, mode)
    print('Installed inert firmware/private libraries/probes and manual-load guard.')
    print('No driver load, boot modification, ldconfig, or Jellyfin change performed.')


if __name__ == '__main__':
    main()
