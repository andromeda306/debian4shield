#!/usr/bin/env python3
"""Compose an attended GPU test kit from previously verified host artifacts."""
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    output = ROOT / 'build/releases' / datetime.now(timezone.utc).strftime('shield-gpu-test-%Y%m%dT%H%M%SZ')
    output.mkdir(parents=True, exist_ok=False)
    payload = output / 'payload'
    old = ROOT / 'build/gpu-test-addon/root'
    old_manifest = json.loads((old / 'opt/shield-gpu-test/MANIFEST.json').read_text())
    for name, expected in old_manifest['files'].items():
        source = old / name
        source.resolve().relative_to(old.resolve())
        if digest(source) != expected:
            raise ValueError('Private library staging changed: ' + name)
        target = payload / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)  # Deliberately flatten internal library symlinks.
    probes = ROOT / 'build/gpu-probes/aarch64'
    receipt = json.loads((probes / 'MANIFEST.json').read_text())
    for name, expected in receipt['files'].items():
        if digest(probes / name) != expected:
            raise ValueError('Probe checksum mismatch')
        shutil.copyfile(probes / name, payload / 'opt/shield-gpu-test' / name)
    for name, expected in receipt['sources'].items():
        if digest(ROOT / 'debian' / name) != expected:
            raise ValueError('Rebuild probes after source changes')
    firmware = ROOT / 'build/gpu-firmware/gm20b-firmware-addon.tar.gz'
    if digest(firmware) != '074af8d5421c75ff6b0fc4f4a72e400e2b66734e60b15e032a322719d4ccce24':
        raise ValueError('Reviewed GM20B addon changed')
    with tarfile.open(firmware) as archive:
        for member in archive:
            name = Path(member.name)
            if not member.isfile() or name.is_absolute() or '..' in name.parts:
                raise ValueError('Unexpected firmware archive entry')
            target = payload / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.extractfile(member).read())
    inventory = {}
    for file in sorted(payload.rglob('*')):
        if file.is_file():
            mode = 0o755 if file.name in receipt['files'] else 0o644
            file.chmod(mode)
            inventory[str(file.relative_to(payload))] = {'sha256': digest(file), 'mode': mode}
    (output / 'payload-manifest.json').write_text(json.dumps({
        'scope': 'static dependencies only; hardware untested', 'files': inventory,
        'probe_build': receipt}, indent=2) + '\n')
    copies = {
        'boot-gpu-test.img': 'build/boot-uboot-darcy-supported-gpu-test.img',
        'boot-working-headless.img': 'build/boot-uboot-darcy-supported-headless.img',
        'stock-9.2.4-recovery.img': 'build/ota-analysis/stock-9.2.4/recovery.img',
        'GPU-PAYLOAD-CHECK.json': 'build/gpu-investigation/GPU-PAYLOAD-CHECK.json',
        'stage-gpu-tools.py': 'debian/stage-gpu-tools.py',
        'GPU_SESSION.md': 'debian/GPU_SESSION.md',
        'GPU_BENCHMARKS.md': 'debian/GPU_BENCHMARKS.md',
        'Verify-Session.ps1': 'debian/windows/Verify-Session.ps1',
    }
    proof = json.loads((ROOT / copies['GPU-PAYLOAD-CHECK.json']).read_text())
    if digest(ROOT / copies['boot-gpu-test.img']) != proof['sha256']:
        raise ValueError('GPU boot image differs from proof')
    expected = {'boot-working-headless.img': '4ec0db267cc0a3df0e4a7cf792bffc7e57fbfd022e794de1144f518186e238fd',
                'stock-9.2.4-recovery.img': 'ebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d'}
    for name, source in copies.items():
        if name in expected and digest(ROOT / source) != expected[name]:
            raise ValueError('Rollback image changed')
        shutil.copyfile(ROOT / source, output / name)
    evidence = output / 'software-tests'
    evidence.mkdir()
    for name in ('filter-native.json', 'filter-arm64.json', 'filter-real-input-arm64.json'):
        shutil.copyfile(ROOT / 'build/gpu-investigation/20261109' / name, evidence / name)
    with tarfile.open(output / 'gpu-tools.tar.gz', 'w:gz') as archive:
        for name in ('payload', 'payload-manifest.json', 'stage-gpu-tools.py'):
            archive.add(output / name, arcname=name)
    (output / 'manifest.json').write_text(json.dumps({'artifacts': [
        {'name': p.name, 'bytes': p.stat().st_size, 'sha256': digest(p)}
        for p in sorted(output.iterdir()) if p.is_file()]}, indent=2) + '\n')
    files = sorted(p for p in output.rglob('*') if p.is_file())
    (output / 'SHA256SUMS').write_text(''.join(f'{digest(p)}  {p.relative_to(output)}\n' for p in files))
    print(output)


if __name__ == '__main__':
    main()
