#!/usr/bin/env python3
"""Inventory the selected profile's artifacts; never authorizes deployment."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys

from shield_build.integrity import digest


def verify_artifacts(report, base):
    errors = []
    for entry in report['artifacts']:
        relative = PurePosixPath(entry['path'])
        if (not relative.parts or relative.is_absolute() or '..' in relative.parts or
                relative.parts[0] != 'build'):
            errors.append(f'Unsafe path: {relative}')
            continue
        path = base / relative
        if path.is_symlink() or not path.resolve().is_relative_to((base / 'build').resolve()):
            errors.append(f'Unsafe artifact link: {relative}')
        elif not entry['present'] or not path.is_file():
            errors.append(f'Missing: {relative}')
        elif path.stat().st_size != entry['bytes'] or digest(path) != entry['sha256']:
            errors.append(f'Changed: {relative}')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true', help='verify the existing inventory')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    # Use the same shell profile table as the builders, including local overrides.
    values = subprocess.check_output(['bash', '-c',
        'source "$1/debian/lib.sh"; printf "%s\\0" "$DEBIAN_OUTPUT_DIR" '
        '"$DEBIAN_BOOT_PROFILE" "${SYSTEM_PAYLOAD_FIT_NAME:-darcy-system.itb}"',
        'profile', str(root)]).decode().split('\0')
    out, profile, fit = Path(values[0]), values[1], values[2]
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / 'artifact-report.json'
    if args.verify:
        errors = verify_artifacts(json.loads(report_path.read_text()), root)
        for error in errors: print(error, file=sys.stderr)
        return bool(errors)
    names = [root / 'build' / ('boot-uboot-' + Path(fit).stem + '.img'),
             out / 'rootfs.tar', out / 'rootfs.img']
    artifacts = []
    for path in names:
        entry = {'path': str(path.relative_to(root)), 'present': path.is_file() and not path.is_symlink()}
        if entry['present']:
            entry.update(bytes=path.stat().st_size, sha256=digest(path))
        artifacts.append(entry)
    report = {'boot_profile': profile,
              'repository_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
              'working_tree_changes': subprocess.check_output(['git', 'status', '--porcelain'], cwd=root, text=True).splitlines(),
              'scope': 'Inventory only; signature/hardware proof and device approval are separate',
              'device_operations_authorized': False, 'hardware_tested': False, 'artifacts': artifacts}
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
