#!/usr/bin/env python3
"""Host-only checks for the separately built manual NVDEC/VIC experiment."""
import hashlib
import json
from pathlib import Path
import struct
import zlib
from shield_build.fdt import properties

ROOT = Path(__file__).resolve().parents[1]


def check(root=ROOT):
    output = root / 'build/system-supported-decoder-test'
    build = root / 'build/decoder-research/kernel-candidate/build'
    baseline = root / 'build/system-supported-headless'
    new, old = properties(output/'darcy.dtb'), properties(baseline/'darcy.dtb')
    allowed = {('/chosen', 'bootargs'),
        ('/pmc@7000e400/powergates/nvdec', 'power-domains')}
    for node in ('dc@54200000', 'dc@54240000', 'vic@54340000', 'nvdec@54480000',
                 'nvjpg@54380000', 'nvenc@544c0000'):
        allowed.add(('/host1x@50000000/'+node, 'status'))
    delta = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
    if not delta <= allowed:
        raise ValueError('Unexpected decoder DT changes: '+str(delta-allowed))
    for node in ('dc@54200000', 'dc@54240000', 'nvjpg@54380000', 'nvenc@544c0000'):
        if new['/host1x@50000000/'+node, 'status'] != b'disabled\0':
            raise ValueError('Display/unrelated engine not isolated')
    if new['/gpu@57000000', 'status'] != b'disabled\0':
        raise ValueError('3D GPU must stay disabled in decoder-only test')
    for node in ('vic@54340000', 'nvdec@54480000'):
        if new['/host1x@50000000/'+node, 'status'] != b'okay\0':
            raise ValueError('Missing decoder/transfer engine')
    if new['/pmc@7000e400/powergates/nvdec', 'power-domains'] != new['/pmc@7000e400/powergates/nvjpg', 'phandle']:
        raise ValueError('Missing NVJPG power dependency')
    args = new['/chosen', 'bootargs'].rstrip(b'\0').decode().split()
    if not {'module_blacklist=nouveau,lm90', 'modprobe.blacklist=tegra_drm',
            'systemd.mask=jellyfin.service', 'root=PARTLABEL=darcy-root', 'ro'} <= set(args):
        raise ValueError('Missing isolation boot arguments')
    fit = properties(output/'darcy-supported-decoder-test.itb')
    if fit['/images/kernel', 'data'] != (build/'arch/arm64/boot/Image.gz').read_bytes():
        raise ValueError('Wrong kernel in FIT')
    oldfit = properties(baseline/'darcy-supported-headless.itb')
    if fit['/images/initramfs', 'data'] != oldfit['/images/initramfs', 'data']:
        raise ValueError('Early firmware initramfs changed')
    image = (root/'build/boot-uboot-darcy-supported-decoder-test.img').read_bytes()
    previous = (root/'build/boot-uboot-darcy-supported-headless.img').read_bytes()
    if image[:8] != b'ANDROID!' or len(image) > 26738688:
        raise ValueError('Invalid recovery wrapper')
    for offset in (8,12,20,24,28,32,36,40,44):
        if image[offset:offset+4] != previous[offset:offset+4]:
            raise ValueError('Recovery header/layout changed')
    size, page = struct.unpack_from('<I', image,8)[0], struct.unpack_from('<I',image,36)[0]
    if image[page:page+size] != previous[page:page+size]:
        raise ValueError('U-Boot changed')
    start = page+((size+page-1)//page)*page
    ramdisk = struct.unpack_from('<I',image,16)[0]
    return {'scope':'host structural checks only; no decoder hardware test',
        'sha256':hashlib.sha256(image).hexdigest(), 'bytes':len(image),
        'ramdisk_crc32':f'{zlib.crc32(image[start:start+ramdisk]):08x}',
        'dt_changes':sorted('/'.join(key) for key in delta),
        'kernel_release':(build/'include/config/kernel.release').read_text().strip(),
        'display_and_3d_isolated':True, 'manual_tegra_load_required':True,
        'shutdown_fix_included':False, 'flash_authorized':False}


if __name__ == '__main__':
    result = check()
    (ROOT/'build/decoder-research/DECODER-PAYLOAD-CHECK.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
