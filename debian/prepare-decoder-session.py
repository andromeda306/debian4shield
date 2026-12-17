#!/usr/bin/env python3
"""Build a reviewable decoder kit on the host; no installation or activation."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    research = ROOT/'build/decoder-research'
    build = research/'kernel-candidate'
    kernel = json.loads((build/'BUILD.json').read_text())
    for name, expected in kernel['files'].items():
        if digest(build/name) != expected:
            raise ValueError('Kernel artifact changed: '+name)
    release = kernel['release']
    if release != '7.3.3-shield-decoder':
        raise ValueError('Unexpected decoder release')
    modules = ROOT/'build/debian-modules-decoder'
    metadata = json.loads((modules/'BUILD-METADATA.json').read_text())
    if metadata['config_sha256'] != kernel['files']['build/.config'] or metadata['kernel_image_sha256'] != kernel['files']['build/arch/arm64/boot/Image.gz']:
        raise ValueError('Modules do not match kernel')
    for line in (modules/'SHA256SUMS').read_text().splitlines():
        expected, name = line.split('  ',1)
        if digest(modules/name) != expected:
            raise ValueError('Staged module checksum mismatch')
    driver = research/'vaapi-headless'
    driver_meta = json.loads((driver/'BUILD.json').read_text())
    if digest(driver/'tegra_drv_video.so') != driver_meta['binary_sha256']:
        raise ValueError('Decoder library changed')
    proof = json.loads((research/'DECODER-PAYLOAD-CHECK.json').read_text())
    boot = ROOT/'build/boot-uboot-darcy-supported-decoder-test.img'
    if digest(boot) != proof['sha256']:
        raise ValueError('Recovery image changed')
    if digest(ROOT/'build/boot-uboot-darcy-supported-poweroff-test.img') != '80d2bcefd9d6dd4d444dafaf25a3fcc4d5a34dd443fbbda95d47c039aec256ac':
        raise ValueError('Reviewed server rollback changed')
    output = ROOT/'build/releases'/datetime.now(timezone.utc).strftime('shield-decoder-test-%Y%m%dT%H%M%SZ')
    output.mkdir(parents=True,exist_ok=False)
    payload = output/'payload'
    for source in (modules/'usr').rglob('*'):
        if source.is_symlink():
            raise ValueError('Unexpected module staging symlink')
        if source.is_file():
            target = payload/source.relative_to(modules)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
    private = payload/'opt/shield-decoder-test'
    (private/'lib').mkdir(parents=True)
    (private/'licenses').mkdir()
    (private/'fixtures').mkdir()
    shutil.copyfile(driver/'tegra_drv_video.so',private/'tegra_drv_video.so')
    dependencies = research/'sysroot/root/usr'
    drm = ROOT/'build/gpu-arm64-sysroot/root/usr'
    for name, parent in [('libva.so.2',dependencies),('libva-drm.so.2',dependencies),('libdrm.so.2',drm)]:
        source = parent/'lib/aarch64-linux-gnu'/name
        source.resolve().relative_to(parent.resolve())
        shutil.copyfile(source,private/'lib'/name)
    for name, source in [('libva.copyright',dependencies/'share/doc/libva2/copyright'),
                         ('libdrm.copyright',drm/'share/doc/libdrm2/copyright'),
                         ('driver.LICENSE',research/'vaapi-tegra-driver/LICENSE')]:
        shutil.copyfile(source,private/'licenses'/name)
    for name in ('mpeg2-smoke.m2v','mpeg2-smoke-cpu.framemd5'):
        shutil.copyfile(research/'fixtures'/name,private/'fixtures'/name)
    firmware = research/'firmware'
    provenance = json.loads((firmware/'MANIFEST.json').read_text())
    for name in ('nvdec.bin','vic04_ucode.bin'):
        source = firmware/'nvidia/tegra210'/name
        expected = provenance['files']['nvidia/tegra210/'+name]['sha256']
        if digest(source) != expected:
            raise ValueError('Firmware changed')
        target = payload/'usr/lib/firmware/nvidia/tegra210'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
    license_file = firmware/'LICENCE.nvidia'
    if digest(license_file) != provenance['files']['LICENSES/LICENCE.nvidia']['sha256']:
        raise ValueError('Firmware license changed')
    docs = payload/'usr/share/doc/shield-decoder-firmware'
    docs.mkdir(parents=True)
    shutil.copyfile(license_file,docs/'LICENCE.nvidia')
    shutil.copyfile(firmware/'MANIFEST.json',docs/'provenance.json')
    inventory = {}
    for file in sorted(payload.rglob('*')):
        if file.is_file():
            file.chmod(0o644)
            inventory[str(file.relative_to(payload))] = {'sha256':digest(file),'mode':0o644}
    (output/'payload-manifest.json').write_text(json.dumps({'kernel_release':release,'files':inventory},indent=2)+'\n')
    for name, source in {
        'install-decoder-tools.py':ROOT/'debian/install-decoder-tools.py',
        'stage_files.py':ROOT/'debian/stage-gpu-tools.py',
        'decoder-smoke.py':ROOT/'debian/decoder-smoke.py',
        'DECODER_SESSION.md':ROOT/'debian/DECODER_SESSION.md',
        'DECODER_BRINGUP.md':ROOT/'debian/DECODER_BRINGUP.md',
        'DECODER-PAYLOAD-CHECK.json':research/'DECODER-PAYLOAD-CHECK.json',
        'KERNEL-BUILD.json':build/'BUILD.json',
        'MODULE-BUILD.json':modules/'BUILD-METADATA.json',
        'DRIVER-BUILD.json':driver/'BUILD.json',
        'VM-CHECK.json':research/'vm/HTTP-CHECK.json',
        'Verify-Session.ps1':ROOT/'debian/windows/Verify-Session.ps1',
        'boot-decoder-test.img':boot,
        'boot-server.img':ROOT/'build/boot-uboot-darcy-supported-poweroff-test.img',
        'boot-working-headless.img':ROOT/'build/boot-uboot-darcy-supported-headless.img',
        'stock-9.2.4-recovery.img':ROOT/'build/ota-analysis/stock-9.2.4/recovery.img',
    }.items():
        shutil.copyfile(source,output/name)
    spec = importlib.util.spec_from_file_location('check_stage',output/'stage_files.py')
    helper = importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    helper.PREFIXES = ('opt/shield-decoder-test/',f'usr/lib/modules/{release}/',
        'usr/lib/firmware/nvidia/tegra210/','usr/share/doc/shield-decoder-firmware/')
    helper.checked_files(payload,json.loads((output/'payload-manifest.json').read_text()),output/'empty-test-root')
    with tarfile.open(output/'decoder-addon.tar.gz','w:gz') as archive:
        for name in ('payload','payload-manifest.json','install-decoder-tools.py','stage_files.py'):
            archive.add(output/name,arcname=name)
    entries = [{'name':f.name,'bytes':f.stat().st_size,'sha256':digest(f)} for f in sorted(output.iterdir()) if f.is_file()]
    (output/'manifest.json').write_text(json.dumps({'artifacts':entries,'flash_authorized':False},indent=2)+'\n')
    (output/'SHA256SUMS').write_text(''.join(f"{e['sha256']}  {e['name']}\n" for e in entries))
    print(output)
    print('Static payload bytes:',sum(f.stat().st_size for f in payload.rglob('*') if f.is_file()))


if __name__ == '__main__':
    main()
