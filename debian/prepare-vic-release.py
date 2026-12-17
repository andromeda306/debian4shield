#!/usr/bin/env python3
"""Package a host/VM-checked experiment and unchanged server rollback."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    source = ROOT/'build/vic-research/image'
    subprocess.run(['python3', str(ROOT/'debian/check-vic-payload.py')], check=True)
    subprocess.run(['python3', str(ROOT/'debian/check-prepared-image.py'), str(source)], check=True)
    for profile in ('vic', 'poweroff'):
        receipt = json.loads((source/('vm-'+profile)/'VM-CHECK.json').read_text())
        if receipt.get('status') != 'PASS' or receipt.get('qemu_exit') != 0:
            raise ValueError('Missing successful VM check: '+profile)
    stock = ROOT/'build/ota-analysis/stock-9.2.4'
    for name, expected in [('boot.img','a1111a6924a5bdffa8e88c960219b299a7b80d4690bffe92e415c6afb29ddd75'),
                           ('recovery.img','ebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d')]:
        if digest(stock/name) != expected:
            raise ValueError('Stock rollback changed')
    out = ROOT/'build/releases'/datetime.now(timezone.utc).strftime('shield-vic-test-%Y%m%dT%H%M%SZ')
    out.mkdir(exist_ok=False)
    files = {
        'usb-disk-vic-test.img':source/'usb-disk-vic-test.img',
        'boot-vic-test.img':ROOT/'build/boot-uboot-darcy-supported-vic-test.img',
        'boot-server-rollback.img':ROOT/'build/releases/shield-consolidated-20261114T165745Z/boot-server.img',
        'stock-9.2.4-boot.img':stock/'boot.img',
        'stock-9.2.4-recovery.img':stock/'recovery.img',
        'README.md':ROOT/'debian/VIC_CLOCK_TEST.md',
        'Verify-Session.ps1':ROOT/'debian/windows/Verify-Session.ps1',
        'Inspect-UsbImage.ps1':ROOT/'debian/windows/Inspect-UsbImage.ps1',
        'Backup-UsbRoot.ps1':ROOT/'debian/windows/Backup-UsbRoot.ps1',
        'PAYLOAD-CHECK.json':ROOT/'build/vic-research/PAYLOAD-CHECK.json',
        'OFFLINE-CHECK.json':source/'OFFLINE-CHECK.json',
        'VM-VIC.json':source/'vm-vic/VM-CHECK.json',
        'VM-SERVER.json':source/'vm-poweroff/VM-CHECK.json',
        'local-tests.log':ROOT/'build/vic-research/local-tests-final-20261116.log',
    }
    tests = files['local-tests.log'].read_text()
    if not tests.rstrip().endswith('OK'):
        raise ValueError('Local regression suite must pass')
    for name, p in files.items():
        subprocess.run(['cp','--reflink=auto','--sparse=always','--',str(p),str(out/name)],check=True)
    artifacts=[{'name':p.name,'bytes':p.stat().st_size,'sha256':digest(p)} for p in sorted(out.iterdir())]
    (out/'manifest.json').write_text(json.dumps({'scope':'Host/VM checked; Shield VIC clock hardware PENDING',
        'physical_usb_written':False,'device_flashed':False,'artifacts':artifacts},indent=2)+'\n')
    (out/'SHA256SUMS').write_text(''.join(f"{a['sha256']}  {a['name']}\n" for a in artifacts))
    archive=out.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            z.write(p,out.name+'/'+p.name)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError('ZIP CRC failure')
    archive.with_suffix('.zip.sha256').write_text(digest(archive)+'  '+archive.name+'\n')
    (source/'RELEASE.txt').write_text(str(out)+'\n')
    print(out)


if __name__=='__main__':
    main()
