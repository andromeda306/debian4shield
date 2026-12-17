#!/usr/bin/env python3
"""Validate the isolated a04 VIC/PMIC FIT and matching modules; host files only."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from shield_build.fdt import properties

ROOT = Path(__file__).resolve().parents[1]


def check():
    output = ROOT/'build/system-supported-vic-test'
    candidate = ROOT/'build/vic-research/kernel-candidate'
    baseline = ROOT/'build/system-supported-decoder-test'
    old, new = properties(baseline/'darcy.dtb'), properties(output/'darcy.dtb')
    vic = '/host1x@50000000/vic@54340000'
    expected = {(vic, p) for p in ('assigned-clocks', 'assigned-clock-parents', 'assigned-clock-rates')}
    expected.add(('/i2c@7000d000/pmic@3c', 'system-power-controller'))
    delta = {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)}
    if delta != expected:
        raise ValueError('Unexpected VIC DT delta: '+str(delta))
    car = new['/clock@60006000', 'phandle']
    # VIC03 ID178, PLL_P ID243 from matching tegra210-car.h.
    if new[vic, 'assigned-clocks'] != car + struct.pack('>I', 178):
        raise ValueError('Wrong assigned VIC clock')
    if new[vic, 'assigned-clock-parents'] != car + struct.pack('>I', 243):
        raise ValueError('Wrong VIC parent')
    if new[vic, 'assigned-clock-rates'] != struct.pack('>I', 204000000):
        raise ValueError('Wrong initial VIC rate')
    fit = properties(output/'darcy-supported-vic-test.itb')
    oldfit = properties(baseline/'darcy-supported-decoder-test.itb')
    if fit['/images/kernel', 'data'] != (candidate/'build/arch/arm64/boot/Image.gz').read_bytes():
        raise ValueError('Kernel/FIT mismatch')
    if fit['/images/fdt', 'data'] != (output/'darcy.dtb').read_bytes():
        raise ValueError('DTB/FIT mismatch')
    if fit['/images/initramfs', 'data'] != oldfit['/images/initramfs', 'data']:
        raise ValueError('Early firmware changed')
    release = (candidate/'KERNEL-RELEASE').read_text().strip()
    if release != '7.3.3-shield-vic-test':
        raise ValueError('Wrong release')
    modules = ROOT/'build/debian-modules-vic'
    metadata = json.loads((modules/'BUILD-METADATA.json').read_text())
    if (metadata['kernel_release'] != release or
        metadata['kernel_image_sha256'] != hashlib.sha256((candidate/'build/arch/arm64/boot/Image.gz').read_bytes()).hexdigest()):
        raise ValueError('Staged modules belong to a different kernel')
    subprocess.run(['sha256sum', '--check', '--status', 'SHA256SUMS'], cwd=modules, check=True)
    drivers = list((modules/'usr/lib/modules'/release).rglob('*.ko'))
    if not drivers:
        raise ValueError('No staged kernel modules')
    for driver in drivers:
        vermagic = subprocess.check_output(['modinfo', '-F', 'vermagic', str(driver)], text=True)
        if vermagic.split()[0] != release:
            raise ValueError('Module vermagic mismatch: '+str(driver))
    manifest = json.loads((candidate/'BUILD.json').read_text())
    for name, digest in manifest['files'].items():
        if hashlib.sha256((candidate/name).read_bytes()).hexdigest() != digest:
            raise ValueError('Candidate changed: '+name)
    image = (ROOT/'build/boot-uboot-darcy-supported-vic-test.img').read_bytes()
    previous = (ROOT/'build/boot-uboot-darcy-supported-decoder-test.img').read_bytes()
    if image[:8] != b'ANDROID!' or len(image) > 26738688:
        raise ValueError('Invalid Android wrapper')
    for offset in (8, 12, 20, 24, 28, 32, 36, 40, 44):
        if image[offset:offset+4] != previous[offset:offset+4]:
            raise ValueError('Wrapper layout changed')
    size, page = struct.unpack_from('<I', image, 8)[0], struct.unpack_from('<I', image, 36)[0]
    if image[page:page+size] != previous[page:page+size]:
        raise ValueError('U-Boot changed')
    start = page + ((size+page-1)//page)*page
    ramdisk = struct.unpack_from('<I', image, 16)[0]
    if image[start:start+ramdisk] != (output/'darcy-supported-vic-test.itb').read_bytes():
        raise ValueError('FIT/wrapper mismatch')
    # Existing decoder tree supplies the exact isolation bootargs; equality is
    # covered by the exhaustive DT delta check above.
    return {'status':'PASS', 'scope':'Host structure/build only; no Shield execution',
            'release':release, 'bytes':len(image), 'sha256':hashlib.sha256(image).hexdigest(),
            'dt_changes':[list(k) for k in sorted(delta)],
            'clock_scope':'Experimental a04 VIC node only',
            'matched_modules_checked':len(drivers),
            'global_car_patch_applied':False, 'hardware_tested':False,
            'jellyfin_acceleration_enabled':False, 'manual_driver_load_required':True}


if __name__ == '__main__':
    result = check()
    (ROOT/'build/vic-research/PAYLOAD-CHECK.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
