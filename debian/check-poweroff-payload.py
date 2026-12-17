#!/usr/bin/env python3
"""Verify the isolated PMIC experiment against the preserved headless payload."""
import hashlib
import json
from pathlib import Path
import struct
from shield_build.fdt import properties

ROOT = Path(__file__).resolve().parents[1]


def check():
    output = ROOT/'build/system-supported-poweroff-test'
    baseline = ROOT/'build/system-supported-headless'
    candidate = ROOT/'build/shutdown-research/kernel-candidate'
    new, old = properties(output/'darcy.dtb'), properties(baseline/'darcy.dtb')
    delta = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
    pmic = ('/i2c@7000d000/pmic@3c', 'system-power-controller')
    bootargs = ('/chosen', 'bootargs')
    expected = {pmic, bootargs}
    if delta != expected or new[pmic] != b'':
        raise ValueError('Unexpected poweroff DT changes: '+str(delta))
    if new[bootargs] != old[bootargs].replace(b' rootwait=90 rw ', b' rootwait=90 ro '):
        raise ValueError('Poweroff bootargs must change only initial root to read-only')
    metadata = json.loads((candidate/'BUILD.json').read_text())
    for name, digest in metadata['files'].items():
        if hashlib.sha256((candidate/name).read_bytes()).hexdigest() != digest:
            raise ValueError('Poweroff build changed: '+name)
    fit = properties(output/'darcy-supported-poweroff-test.itb')
    if fit['/images/kernel', 'data'] != (candidate/'build/arch/arm64/boot/Image.gz').read_bytes():
        raise ValueError('Wrong kernel in poweroff FIT')
    if fit['/images/fdt', 'data'] != (output/'darcy.dtb').read_bytes():
        raise ValueError('Wrong DT in poweroff FIT')
    if fit['/images/initramfs', 'data'] != properties(baseline/'darcy-supported-headless.itb')['/images/initramfs', 'data']:
        raise ValueError('Early firmware changed')
    image = (ROOT/'build/boot-uboot-darcy-supported-poweroff-test.img').read_bytes()
    previous = (ROOT/'build/boot-uboot-darcy-supported-headless.img').read_bytes()
    if image[:8] != b'ANDROID!' or len(image) > 26738688:
        raise ValueError('Invalid recovery wrapper')
    for offset in (8, 12, 20, 24, 28, 32, 36, 40, 44):
        if image[offset:offset+4] != previous[offset:offset+4]:
            raise ValueError('Recovery header/layout changed')
    size, page = struct.unpack_from('<I', image, 8)[0], struct.unpack_from('<I', image, 36)[0]
    if image[page:page+size] != previous[page:page+size]:
        raise ValueError('U-Boot changed')
    ramdisk = struct.unpack_from('<I', image, 16)[0]
    start = page+((size+page-1)//page)*page
    if image[start:start+ramdisk] != (output/'darcy-supported-poweroff-test.itb').read_bytes():
        raise ValueError('Wrong FIT in recovery wrapper')
    return {'status': 'PASS', 'scope': 'host structure/build checks only; PMIC hardware unverified',
            'kernel_release': metadata['release'], 'bytes': len(image),
            'sha256': hashlib.sha256(image).hexdigest(),
            'dt_changes': [list(key) for key in sorted(delta)],
            'hardware_tested': False}


if __name__ == '__main__':
    result = check()
    (ROOT/'build/shutdown-research/POWEROFF-PAYLOAD-CHECK.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))
