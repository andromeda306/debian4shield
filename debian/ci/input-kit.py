#!/usr/bin/env python3
"""Export a reviewed local CI kit, or hydrate its checksum-pinned data files."""
import argparse
import json
from pathlib import Path
import sys
import tarfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shield_build.ci_inputs import COMPONENTS, ROOT, MAX_BYTES, check_sdk, component_sources, digest, hardware_sources, safe, unpack
from shield_build.appliance_image import check_archive


def export(recipe, output, lockpath):
    if output.exists() or not output.resolve().is_relative_to(ROOT/'build'):
        raise ValueError('Fresh archive under build/ required')
    inputs = json.loads(recipe.read_text())
    def source(value):
        path = (ROOT/value).resolve(strict=True)
        if not path.is_relative_to(ROOT) or path.is_symlink() or not path.is_file():
            raise ValueError('Local reviewed regular input required')
        return path
    builder = source(inputs['builder_image'])
    # Authorize only a sanitized factory input, not a live USB/identity backup.
    factory = check_archive(source(inputs['builder_archive']))
    if factory['kernel'] != '7.3.3-shield-vic-test':
        raise ValueError('Unexpected builder kernel')
    files = {'builder/usb-disk.img': builder,
             'payload/boot-hevc-server.img': source(inputs['boot_image']),
             'initramfs/firmware.cpio.gz': source(inputs['initramfs'])}
    components = json.loads(source(inputs['components']).read_text())
    for name, dest in COMPONENTS.items():
        files[dest] = source(components[name])
    kernel = inputs['kernel_build']
    for name in ('.config', 'include/config/kernel.release', 'arch/arm64/boot/Image', 'arch/arm64/boot/Image.gz'):
        files['kernel/'+name] = source(kernel+'/'+name)
    modules = inputs['modules']
    files['modules/SHA256SUMS'] = source(modules+'/SHA256SUMS')
    for line in files['modules/SHA256SUMS'].read_text().splitlines():
        sha, name = line.split(None, 1)
        item = source(modules+'/'+safe(name))
        if digest(item) != sha:
            raise ValueError('Module input changed')
        files['modules/'+name] = item
    for item in json.loads((ROOT/'debian/appliance/bootstrap.json').read_text())['firmware']:
        prefix = 'wifi' if item['input'] == 'wifi-firmware' else 'firmware'
        key = 'wifi_firmware' if prefix == 'wifi' else 'decoder_firmware'
        files[prefix+'/'+item['source']] = source(inputs[key]+'/'+item['source'])
    if sum(p.stat().st_size for p in files.values()) > MAX_BYTES:
        raise ValueError('Input kit size cap')
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = dict(schema=1, scope='Reviewed imported hardware/components and sanitized VM builder; not a source-only build',
                hardware_sources=hardware_sources(), component_sources=component_sources(),
                files={name: dict(bytes=p.stat().st_size, sha256=digest(p)) for name,p in sorted(files.items())})
    with tarfile.open(output, 'w:gz', compresslevel=1) as archive:
        for name, path in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size = path.stat().st_size
            info.uid = info.gid = info.mtime = 0
            info.mode = 0o644
            with path.open('rb') as stream:
                archive.addfile(info, stream)
    lock['archive_sha256'] = digest(output)
    lockpath.write_text(json.dumps(lock, indent=2, sort_keys=True)+'\n')
    print(json.dumps(dict(archive=str(output), sha256=lock['archive_sha256'], members=len(files))))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    e = sub.add_parser('export')
    e.add_argument('--recipe', type=Path, required=True)
    e.add_argument('--output', type=Path, required=True)
    e.add_argument('--lock', type=Path, default=ROOT/'debian/ci/inputs.lock.json')
    h = sub.add_parser('hydrate')
    h.add_argument('--archive', type=Path, required=True)
    h.add_argument('--output', type=Path, required=True)
    h.add_argument('--lock', type=Path, default=ROOT/'debian/ci/inputs.lock.json')
    a = p.parse_args()
    if a.command == 'export':
        export(a.recipe, a.output, a.lock)
    else:
        lock = json.loads(a.lock.read_text())
        sdk = unpack(a.archive, lock, a.output)
        print('PASS reviewed CI inputs:', check_sdk(sdk, lock))
