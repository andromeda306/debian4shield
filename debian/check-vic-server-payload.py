#!/usr/bin/env python3
"""Verify opt-in server bootargs against the reviewed VIC payload; host only."""
import argparse,hashlib,json,struct,subprocess
from pathlib import Path
from shield_build.fdt import properties
ROOT=Path(__file__).resolve().parents[1]
def check(bootfb=False):
    # Reuse kernel/module, firmware and wrapper validation of the baseline.
    subprocess.run(['python3',str(ROOT/'debian/check-vic-payload.py')],check=True,capture_output=True)
    profile='supported-vic-bootfb-test' if bootfb else 'supported-vic-server'
    olddir=ROOT/'build/system-supported-vic-test';newdir=ROOT/('build/system-'+profile)
    old=properties(olddir/'darcy.dtb');new=properties(newdir/'darcy.dtb')
    delta={k for k in old.keys()|new.keys() if old.get(k)!=new.get(k)}
    expected={('/chosen','bootargs')}
    if bootfb:
        for address in ('54540000','54580000'):
            node='/host1x@50000000/sor@'+address
            if new[node,'status']!=b'disabled\0':raise ValueError('SOR must remain isolated')
            if old.get((node,'status'))!=b'disabled\0':expected.add((node,'status'))
    if delta!=expected:raise ValueError('Unexpected hardware-tree change')
    before=old['/chosen','bootargs'].rstrip(b'\0').decode();after=new['/chosen','bootargs'].rstrip(b'\0').decode()
    if before.replace(' modprobe.blacklist=tegra_drm','').replace(' systemd.mask=jellyfin.service','')!=after:raise ValueError('Unexpected server bootargs')
    oldfit=properties(olddir/'darcy-supported-vic-test.itb');newfit=properties(newdir/('darcy-'+profile+'.itb'))
    for component in ('kernel','initramfs'):
        if oldfit['/images/'+component,'data']!=newfit['/images/'+component,'data']:raise ValueError('Kernel/firmware changed')
    if newfit['/images/fdt','data']!=(newdir/'darcy.dtb').read_bytes():raise ValueError('DTB/FIT mismatch')
    image=ROOT/('build/boot-uboot-darcy-'+profile+'.img');data=image.read_bytes();baseline=(ROOT/'build/boot-uboot-darcy-supported-vic-test.img').read_bytes()
    if data[:8]!=b'ANDROID!' or len(data)>26738688:raise ValueError('Invalid wrapper')
    for offset in (8,12,20,24,28,32,36,40,44):
        if data[offset:offset+4]!=baseline[offset:offset+4]:raise ValueError('Wrapper layout changed')
    size,page=struct.unpack_from('<I',data,8)[0],struct.unpack_from('<I',data,36)[0]
    if data[page:page+size]!=baseline[page:page+size]:raise ValueError('U-Boot changed')
    start=page+((size+page-1)//page)*page;ramdisk=struct.unpack_from('<I',data,16)[0]
    if data[start:start+ramdisk]!=(newdir/('darcy-'+profile+'.itb')).read_bytes():raise ValueError('FIT/wrapper mismatch')
    result=dict(status='PASS_LOCAL_SERVER_PROFILE',scope='Host structure/build validation only; separate hardware evidence required',profile=profile,sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),hardware_tree_unchanged=not bootfb,boot_framebuffer_isolation=bootfb,kernel_and_firmware_unchanged=True,matching_modules_checked=True,physical_writes=False)
    (newdir/'SERVER-PAYLOAD-CHECK.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bootfb',action='store_true',help='Check the hardware-tested SOR isolation profile')
    args=parser.parse_args()
    print(json.dumps(check(args.bootfb),indent=2))
