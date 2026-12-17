#!/usr/bin/env python3
"""Download authenticated ARM64 build libraries into the workspace only."""
from shield_build.debian_repository import extract_package, package_index
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    out = ROOT / 'build/gpu-arm64-sysroot'
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'MANIFEST.json').exists():
        raise SystemExit('Preserve the existing sysroot before refreshing')
    packages, _ = package_index(out, 'main')
    wanted = set('libdrm-dev libdrm2 libdrm-nouveau2 libpciaccess-dev libpciaccess0 '
                 'libexpat1-dev libexpat1 libzstd-dev libzstd1 zlib1g-dev zlib1g '
                 'libxxhash-dev libxxhash0'.split())
    receipts = {}
    for name in sorted(wanted):
        fields = packages[name]
        extract_package(fields, out, out / 'root')
        receipts[name] = {'version': fields['Version'], 'sha256': fields['SHA256']}
    if wanted != receipts.keys():
        raise ValueError('Missing build packages: ' + str(wanted - receipts.keys()))
    (out / 'MANIFEST.json').write_text(json.dumps(receipts, indent=2) + '\n')
    cross = """[binaries]
c = 'aarch64-linux-gnu-gcc'
cpp = 'aarch64-linux-gnu-g++'
ar = 'aarch64-linux-gnu-ar'
strip = 'aarch64-linux-gnu-strip'
pkg-config = '%s'
[host_machine]
system = 'linux'
cpu_family = 'aarch64'
cpu = 'cortex-a57'
endian = 'little'
[properties]
needs_exe_wrapper = true
sys_root = '%s'
pkg_config_libdir = ['%s']
""" % (ROOT / 'build/gpu-build-tools/root/usr/bin/pkg-config', out / 'root',
       out / 'root/usr/lib/aarch64-linux-gnu/pkgconfig')
    (out / 'cross.ini').write_text(cross)
    print(out / 'cross.ini')


if __name__ == '__main__':
    main()
