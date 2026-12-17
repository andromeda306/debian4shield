#!/usr/bin/env python3
"""Stage GM20B firmware on the host using Debian's signed index; never install it."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/gpu-firmware'
from shield_build.debian_repository import MIRROR, extract_package, package_index


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT / 'MANIFEST.json').exists():
        raise SystemExit('Preserve the existing firmware cache before refreshing')
    packages, index_digest = package_index(OUT, 'non-free-firmware')
    fields = packages['firmware-nvidia-graphics']
    extract = OUT / 'package'
    extract_package(fields, OUT, extract)
    firmware = extract / 'usr/lib/firmware/nvidia/gm20b'
    if not firmware.is_dir():
        firmware = extract / 'lib/firmware/nvidia/gm20b'
    files = {str(p.relative_to(firmware)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in firmware.rglob('*') if p.is_file()}
    if not files or not {'acr/bl.bin', 'acr/ucode_load.bin'} <= files.keys():
        raise ValueError('GM20B firmware missing from verified package')
    manifest = {'package': fields['Package'], 'version': fields['Version'],
                'package_sha256': fields['SHA256'], 'repository': MIRROR,
                'index_sha256': index_digest, 'firmware_root': str(firmware),
                'files': files, 'scope': 'host staging only; no driver load or device write'}
    (OUT / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
