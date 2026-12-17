#!/usr/bin/env python3
"""Package the isolated ARM64 libraries and test. No installation or activation."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    build = ROOT / 'build/mesa-isolated-aarch64'
    metadata = json.loads((build / 'BUILD-METADATA.json').read_text())
    if metadata['architecture'] != 'aarch64':
        raise ValueError('Need an ARM64 Mesa build')
    for relative, digest in metadata['files'].items():
        data = (build / 'install' / relative).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Mesa staging checksum mismatch: ' + relative)
    out = ROOT / 'build/gpu-test-addon'
    if out.exists():
        raise SystemExit('Preserve the previous addon output before rebuilding')
    prefix = out / 'root/opt/shield-gpu-test'
    prefix.mkdir(parents=True)
    shutil.copytree(build / 'install/lib', prefix / 'lib', symlinks=True)
    # Keep stripped copies in the small test addon; retain original symbols on host.
    for path in (prefix / 'lib').rglob('*'):
        if path.is_file() and not path.is_symlink() and path.read_bytes()[:4] == b'\x7fELF':
            if struct.unpack_from('<H', path.read_bytes(), 18)[0] != 183:
                raise ValueError('Non-AArch64 library: ' + str(path))
            subprocess.run(['aarch64-linux-gnu-strip', '--strip-debug', str(path)], check=True)
    libraries = ROOT / 'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'
    for name in ('libdrm.so.2', 'libexpat.so.1', 'libz.so.1', 'libzstd.so.1'):
        shutil.copy2(libraries / name, prefix / 'lib' / name)
    shutil.copy2(ROOT / 'build/gpu-investigation/gpu-headless-check-aarch64',
                 prefix / 'gpu-headless-check')
    docs = prefix / 'licenses'
    docs.mkdir()
    shutil.copy2(build / 'src/docs/license.rst', docs / 'mesa.rst')
    for package in ('libdrm2', 'libexpat1', 'zlib1g', 'libzstd1'):
        shutil.copy2(ROOT / 'build/gpu-arm64-sysroot/root/usr/share/doc' / package / 'copyright',
                     docs / (package + '.copyright'))
    shutil.copy2(ROOT / 'debian/GPU_ROADMAP.md', prefix / 'GPU_ROADMAP.md')
    receipt = {'scope': 'optional isolated ARM64 addon; not installed or hardware tested',
               'automatic_driver_loading': False, 'system_library_replacement': False,
               'files': {str(p.relative_to(out / 'root')): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in prefix.rglob('*') if p.is_file()}}
    (prefix / 'MANIFEST.json').write_text(json.dumps(receipt, indent=2) + '\n')
    archive = out / 'shield-gpu-test-addon.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        tar.add(out / 'root/opt', arcname='opt')
    print(archive)
    print(hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
