#!/usr/bin/env python3
"""Check the isolated GPU boot experiment against the unchanged headless pair."""
import hashlib
from shield_build.integrity import require
from shield_build.fdt import properties
import json
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]


def main():
    baseline = ROOT / 'build/system-supported-headless'
    experiment = ROOT / 'build/system-supported-gpu-test'
    old = properties(baseline / 'darcy.dtb')
    new = properties(experiment / 'darcy.dtb')
    delta = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
    require(delta == {('/chosen', 'bootargs'), ('/gpu@57000000', 'status')}, delta)
    require(new['/gpu@57000000', 'status'] == b'okay\x00', "Artifact validation failed: new['/gpu@57000000', 'status'] == b'okay\\x00'")
    args = new[('/chosen', 'bootargs')].rstrip(b'\0').decode().split()
    require({'module_blacklist=tegra_drm,lm90', 'modprobe.blacklist=nouveau', 'systemd.mask=jellyfin.service', 'root=PARTLABEL=darcy-root'} <= set(args), "Artifact validation failed: {'module_blacklist=tegra_drm,lm90', 'modprobe.blacklist=nouveau', 'systemd.mask=jellyfin.service', 'root=PARTLABEL=darcy-root'} <= set(args)")
    old_fit = properties(baseline / 'darcy-supported-headless.itb')
    new_fit = properties(experiment / 'darcy-supported-gpu-test.itb')
    for node in ('/images/kernel', '/images/initramfs'):
        require(old_fit[node, 'data'] == new_fit[node, 'data'], "Artifact validation failed: old_fit[node, 'data'] == new_fit[node, 'data']")
    image = (ROOT / 'build/boot-uboot-darcy-supported-gpu-test.img').read_bytes()
    previous = (ROOT / 'build/boot-uboot-darcy-supported-headless.img').read_bytes()
    require(image[:8] == b'ANDROID!' and len(image) <= 26738688, "Artifact validation failed: image[:8] == b'ANDROID!' and len(image) <= 26738688")
    for offset in (8, 12, 20, 24, 28, 32, 36, 40, 44):
        require(image[offset:offset + 4] == previous[offset:offset + 4], 'Artifact validation failed: image[offset:offset + 4] == previous[offset:offset + 4]')
    size = struct.unpack_from('<I', image, 8)[0]
    page = struct.unpack_from('<I', image, 36)[0]
    require(image[page:page + size] == previous[page:page + size], 'Artifact validation failed: image[page:page + size] == previous[page:page + size]')
    ramdisk_bytes = struct.unpack_from('<I', image, 16)[0]
    start = page + ((size + page - 1) // page) * page
    receipt = {'scope': 'host structural equivalence only; not hardware tested',
               'sha256': hashlib.sha256(image).hexdigest(), 'bytes': len(image),
               'ramdisk_crc32': f'{zlib.crc32(image[start:start + ramdisk_bytes]):08x}',
               'dtb_delta': sorted('/'.join(key) for key in delta),
               'kernel_initramfs_uboot_unchanged': True,
               'automatic_nouveau_alias_loading_blacklisted': True,
               'kms_and_optional_sensor_still_kernel_blacklisted': True,
               'flash_authorized': False, 'hardware_acceleration_verified': False}
    (ROOT / 'build/gpu-investigation/GPU-PAYLOAD-CHECK.json').write_text(
        json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
