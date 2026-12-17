#!/usr/bin/env python3
"""Export only verified GM20B blobs and their license; no driver configuration."""
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def build(cache, output):
    manifest = json.loads((cache / 'MANIFEST.json').read_text())
    firmware = Path(manifest['firmware_root'])
    # Refuse a moved or edited manifest pointing outside the authenticated cache.
    firmware.resolve().relative_to((cache / 'package').resolve())
    blobs = {}
    for name, digest in manifest['files'].items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Unsafe firmware member path')
        source = firmware / relative
        # Debian deduplicates GM20B files through sibling gm200 symlinks.
        # Dereference only within this extracted, authenticated package.
        source.resolve().relative_to((cache / 'package').resolve())
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Firmware checksum mismatch: ' + name)
        blobs['usr/lib/firmware/nvidia/gm20b/' + name] = data
    if len(blobs) < 15:
        raise ValueError('Incomplete GM20B firmware set')
    blobs['usr/share/doc/shield-gm20b-firmware/copyright'] = (
        cache / 'package/usr/share/doc/firmware-nvidia-graphics/copyright').read_bytes()
    blobs['usr/share/shield-build/gm20b-firmware.json'] = json.dumps(
        {k: v for k, v in manifest.items() if k != 'firmware_root'}, indent=2).encode() + b'\n'
    # Exclusive creation prevents replacing a reviewed addon silently.
    with output.open('xb') as destination:
        with tarfile.open(fileobj=destination, mode='w:gz') as archive:
            for name, data in sorted(blobs.items()):
                member = tarfile.TarInfo(name)
                member.uid = member.gid = member.mtime = 0
                member.mode = 0o644
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))


if __name__ == '__main__':
    cache = ROOT / 'build/gpu-firmware'
    output = cache / 'gm20b-firmware-addon.tar.gz'
    build(cache, output)
    print(output)
    print(hashlib.sha256(output.read_bytes()).hexdigest())
