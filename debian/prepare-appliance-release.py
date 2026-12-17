#!/usr/bin/env python3
"""Stage a private package-owned test candidate from explicit validated inputs."""
import argparse,json,re,subprocess,zipfile
from datetime import datetime,timezone
from pathlib import Path
from shield_build.appliance import ROOT
from shield_build.integrity import digest
from shield_build.appliance_sbom import appliance_sbom


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('image','vm','bootstrap','packages','tests'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    for name in ('image','vm','bootstrap','packages','tests'):
        path=getattr(args,name).resolve(strict=True)
        if not path.is_relative_to(ROOT/'build'):parser.error('Explicit build inputs required')
        setattr(args,name,path)
    subprocess.run(['python3',str(ROOT/'debian/check-prepared-image.py'),str(args.image)],check=True)
    subprocess.run(['python3',str(ROOT/'debian/check-vic-server-payload.py'),'--bootfb'],check=True)
    vm=json.loads((args.vm/'VM-CHECK.json').read_text())
    bootstrap=json.loads((args.bootstrap/'exchange/BOOTSTRAP-CHECK.json').read_text())
    assembly=json.loads((args.bootstrap/'VM-CHECK.json').read_text())
    packages=json.loads((args.packages/'BUILD.json').read_text())
    if not (vm.get('status')=='PASS' and vm.get('qemu_exit')==0 and vm.get('jellyfin_http')==200 and vm.get('web_http') in (200,401) and vm.get('failed_units')==0 and vm.get('module_layout')=='single-paired-kernel' and assembly.get('status')=='PASS' and bootstrap.get('status')=='PASS_BOOTSTRAP_ASSEMBLY'):
        raise ValueError('Fresh bootstrap/first-boot checks required')
    if not (vm.get('smb_transfer',{}).get('wrong_password_refused') and vm.get('smb_missing',{}).get('share_unavailable') and all(vm.get('media_test',{}).get(key) for key in ('registered_media_activated','account_created_on_demand','mount_first_account_ordering','missing_media_root_fallback_absent'))):raise ValueError('Fresh-image Samba transfer/absence checks required')
    for entry in packages['packages'].values():
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.~+-]*\.deb',entry['file']) or '..' in entry['file']:raise ValueError('Unsafe package filename')
        if (args.packages/entry['file']).is_symlink() or digest(args.packages/entry['file'])!=entry['sha256']:raise ValueError('Package changed')
    if set(packages['packages'])!={'shield-platform','shield-console','shield-media-runtime','shield-appliance'}:raise ValueError('Full package set required')
    if not re.search(r'\nOK(?: \(skipped=\d+\))?\s*\Z',args.tests.read_text()):raise ValueError('Full local test PASS required')
    boot=ROOT/'build/boot-uboot-darcy-supported-vic-bootfb-test.img'
    bootcheck=ROOT/'build/system-supported-vic-bootfb-test/SERVER-PAYLOAD-CHECK.json'
    bootproof=json.loads(bootcheck.read_text())
    if digest(boot)!=bootproof['sha256']:raise ValueError('Boot payload changed')
    stock=ROOT/'build/ota-analysis/stock-9.2.4/recovery.img'
    if digest(stock)!='ebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d':raise ValueError('Matching recovery changed')
    disk=args.image/'usb-disk-appliance.img'
    if vm.get('source_image_sha256')!=digest(disk):raise ValueError('VM receipt does not identify this disk image')
    if digest(disk)!=(args.image/'usb-disk-appliance.img.sha256').read_text().split()[0]:raise ValueError('USB image changed')
    version=json.loads((args.image/'OFFLINE-CHECK.json').read_text())['version']
    if any(bootstrap['packages'].get(name)!=version for name in packages['packages']):raise ValueError('Bootstrap package version mismatch')
    if vm['kernel']!=bootstrap['kernel']:raise ValueError('Kernel mismatch')
    output=ROOT/'build/releases'/datetime.now(timezone.utc).strftime('shield-appliance-%Y%m%dT%H%M%SZ')
    output.mkdir(parents=True,exist_ok=False)
    files={'usb-disk-appliance.img':disk,'boot-hevc-server.img':boot,'stock-9.2.4-recovery.img':stock,
           'PACKAGES.json':args.packages/'BUILD.json','BOOTSTRAP-CHECK.json':args.bootstrap/'exchange/BOOTSTRAP-CHECK.json',
           'BOOTSTRAP-VM.json':args.bootstrap/'VM-CHECK.json','VM-CHECK.json':args.vm/'VM-CHECK.json',
           'OFFLINE-CHECK.json':args.image/'OFFLINE-CHECK.json','SERVER-PAYLOAD-CHECK.json':bootcheck,
           'local-tests.log':args.tests}
    for name in ('APPLIANCE_BUILD.md','APPLIANCE_LIFECYCLE.md','RESOURCE_POLICY.md','WEB_CONSOLE.md','STOCK_RECOVERY.md','HDMI_DURABILITY_FOLLOWUP.md'):
        files[name]=ROOT/'debian'/name
    for name in ('Verify-Session.ps1','Inspect-UsbImage.ps1','Backup-UsbRoot.ps1','Write-UsbImage.ps1'):files[name]=ROOT/'debian/windows'/name
    for name,source in files.items():subprocess.run(['cp','--reflink=auto','--sparse=always','--',str(source),str(output/name)],check=True)
    # Keep Debian '~dev' filenames inside an archive; Windows bundle verification
    # intentionally accepts only a narrow set of top-level filenames.
    with zipfile.ZipFile(output/'appliance-packages.zip','w',zipfile.ZIP_STORED) as archive:
        for entry in packages['packages'].values():archive.write(args.packages/entry['file'],entry['file'])
    with zipfile.ZipFile(output/'appliance-packages.zip') as archive:
        if archive.testzip() is not None:raise ValueError('Package archive CRC failure')
    (output/'README.md').write_text('''# Package-owned Debian Shield test candidate

PRIVATE local bundle: includes authenticated NVIDIA stock recovery. Do not
redistribute firmware or media binaries without completing source/license gates.

`usb-disk-appliance.img` is the external whole-disk USB image; never Fastboot it.
`boot-hevc-server.img` includes the hardware-tested SOR isolation change that
preserves HDMI boot-framebuffer output, with the reviewed VIC kernel unchanged.
No flashing, physical disk write, repartition or reboot is authorized by this
bundle. Existing Android/low-level firmware and internal userdata stay protected.
Use Verify-Session.ps1 -Directory . before reviewing deployment.

KNOWN OPEN ISSUE: physical poweroff works, but prior hardware cycles replayed
ext4's journal and damaged journals active at shutdown. This new factory image
has executable shutdown capture/hooks; it does not claim to fix write durability.
See HDMI_DURABILITY_FOLLOWUP.md. Keep backups and preserve logs after testing.
Wi-Fi scan works; unique MAC identity and association remain unverified.

Fresh bring-up access: shield / shield for console/SSH and web console on8080.
Jellyfin is on8096 with fresh setup. No login keys, host keys, machine identity
or initialized Jellyfin DB are baked in. Host keys change on a fresh image.

BACK UP the current USB and application state before replacement. This is a
fresh factory image, not a state-preserving in-place upgrade. Offline snapshot
and merge staging exist, but automatic restore, password/ownership application,
persistent state layout, DB rollback and atomic OS updates are not implemented.
Prefer a spare USB for the next attended test. Keep the previous known image.

Clean native ARM64 bootstrap, exact package/archive/filesystem/GPT
checks and fresh QEMU boot passed. Generic VM checks do not emulate Tegra GPU,
cooling, Ethernet/Wi-Fi, cboot, PMIC or physical USB power-loss behavior. Media
runtime bytes match the accepted SDR Main10 candidate; this fresh image has not
been booted or media-tested on the Shield. HDR tone mapping/NVENC unsupported.
RAUC is a separate laboratory evaluation and is not enabled in this image.
''')
    bom = appliance_sbom(bootstrap, vm['source_image_sha256'], digest(output/'boot-hevc-server.img'))
    (output/'SBOM.cdx.json').write_text(json.dumps(bom, indent=2)+'\n')
    entries=[dict(name=path.name,bytes=path.stat().st_size,sha256=digest(path)) for path in sorted(output.iterdir())]
    metadata=dict(scope='Private fresh package-owned test candidate; host/generic ARM64 VM PASS; Shield acceptance pending',version=version,kernel=vm['kernel'],physical_usb_written=False,device_flashed=False,atomic_os_updates=False,state_restore_activation=False,artifacts=entries)
    (output/'manifest.json').write_text(json.dumps(metadata,indent=2)+'\n')
    (output/'SHA256SUMS').write_text(''.join(entry['sha256']+'  '+entry['name']+'\n' for entry in entries))
    for entry in entries:
        if digest(output/entry['name'])!=entry['sha256']:raise ValueError('Bundle readback changed')
    print(output)


if __name__=='__main__':main()
