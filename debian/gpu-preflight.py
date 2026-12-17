#!/usr/bin/env python3
"""Read files only: no EGL enumeration, driver loading, debugfs or MMIO."""
import argparse
import hashlib
import json
from pathlib import Path


def inspect(root):
    def read(name):
        try:
            return (root / name).read_bytes()
        except (OSError, PermissionError):
            return b''

    dt = 'proc/device-tree/gpu@57000000/'
    firmware = root / 'usr/lib/firmware/nvidia/gm20b'
    if not firmware.exists():
        firmware = root / 'lib/firmware/nvidia/gm20b'
    names = ['acr/bl.bin', 'acr/ucode_load.bin', 'pmu/desc.bin', 'pmu/image.bin',
             'pmu/sig.bin', 'gr/fecs_bl.bin', 'gr/fecs_inst.bin', 'gr/fecs_data.bin',
             'gr/fecs_sig.bin', 'gr/gpccs_inst.bin', 'gr/gpccs_data.bin',
             'gr/sw_ctx.bin', 'gr/sw_nonctx.bin', 'gr/sw_bundle_init.bin',
             'gr/sw_method_init.bin']
    missing, hashes = [], {}
    for name in names:
        candidates = [firmware / name, firmware / (name + '.xz'),
                      firmware / (name + '.zst')]
        found = next((p for p in candidates if p.is_file()), None)
        if found:
            hashes[name] = hashlib.sha256(found.read_bytes()).hexdigest()
        else:
            missing.append(name)
    cmdline = read('proc/cmdline').decode(errors='replace').split()
    blocked = any(token.startswith('module_blacklist=') and
                  'nouveau' in token.split('=', 1)[1].split(',') for token in cmdline)
    status = read(dt + 'status').rstrip(b'\0').decode(errors='replace')
    # An absent status property means enabled only when the node exists.
    exists = (root / dt).is_dir()
    enabled = exists and status in ('', 'okay', 'ok')
    render_nodes = sorted(p.name for p in (root / 'sys/class/drm').glob('renderD*'))
    clocks = read(dt + 'clock-names').rstrip(b'\0').decode(errors='replace').split('\0')
    supply = bool(read(dt + 'vdd-supply'))
    return {'scope': 'read-only prerequisites; not proof of GPU execution',
            'gpu_node_present': exists, 'gpu_dt_enabled': enabled,
            'nouveau_kernel_blacklisted': blocked, 'gpu_clock_names': clocks,
            'fuse_clock_described': 'fuse' in clocks,
            'vdd_supply_described': supply,
            'render_nodes': render_nodes, 'missing_gm20b_firmware': missing,
            'present_firmware_sha256': hashes,
            'basic_prerequisites_present': enabled and not blocked and not missing and
                                           'fuse' in clocks and supply,
            'driver_test_authorized': False,
            'hardware_acceleration_verified': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('/'),
                        help='Filesystem fixture or current Linux root; reads only')
    args = parser.parse_args()
    print(json.dumps(inspect(args.root), indent=2))
