#!/usr/bin/env python3
"""Verify factory archive identity, payload ownership and current runtime policy."""
import argparse
import json
from pathlib import Path
import subprocess
import tarfile
from shield_build.integrity import checked as verify_bytes, require
ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('directory', type=Path)
p.add_argument('--decoder-manifest', type=Path, help='explicit manifest for older build directories')
a = p.parse_args()
directory = a.directory.resolve(strict=True)
if not directory.is_relative_to(ROOT / 'build'):
    p.error('Require a build directory')
with tarfile.open(directory / 'rootfs.tar') as probe:
    packaged=any(m.name.removeprefix('./')=='usr/lib/shield/appliance-release.json' for m in probe)
if packaged:
    from shield_build.appliance_image import check_archive
    receipt=check_archive(directory/'rootfs.tar')
    result=subprocess.run(['e2fsck','-fn',str(directory/'rootfs.img')],capture_output=True,text=True)
    (directory/'offline-fsck.log').write_text(result.stdout+result.stderr)
    require(result.returncode==0,result.stdout+result.stderr)
    receipt['ext4_fsck']='PASS'
    (directory/'OFFLINE-CHECK.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))
    raise SystemExit(0)
with tarfile.open(directory / 'rootfs.tar') as archive:
    members = {m.name.removeprefix('./'): m for m in archive}
    def data(name):
        return archive.extractfile(members[name]).read()
    require(not data('etc/machine-id').strip(), 'Factory machine identity present')
    require(not any(n.startswith('etc/ssh/ssh_host_') for n in members))
    require(not any(n.startswith('var/lib/jellyfin/') and n.endswith('.db') for n in members))
    require(members['usr/bin/sudo'].mode == 0o4755)
    require(members['usr/bin/sudo'].uid == 0)
    require(b'OnCalendar=hourly' in data('etc/systemd/system/logrotate.timer.d/20-shield.conf'))
    require(b'ForwardToSyslog=no' in data('etc/systemd/journald.conf.d/zz-shield-no-forward.conf'))
    require(b'Refusing to replace anomalous' in data('usr/local/sbin/shield-shutdown-capture'))
    require(b'ConditionPathIsReadWrite=!/' in data('usr/lib/systemd/system/systemd-fsck-root.service'))
    require(b'0 1' in data('etc/fstab'))
    checked = 0
    manifest_path = a.decoder_manifest or directory/'decoder-payload-manifest.json'
    manifest = json.loads(manifest_path.read_text())
    for name, entry in manifest['files'].items():
        member = members[name]
        require(member.uid == 0 and member.gid == 0, 'Invalid payload: '+name)
        verify_bytes(data(name), entry['sha256'], member.size)
        checked += 1
result = subprocess.run(['e2fsck', '-fn', str(directory/'rootfs.img')], capture_output=True, text=True)
(directory/'offline-fsck.log').write_text(result.stdout+result.stderr)
require(result.returncode == 0, result.stdout+result.stderr)
receipt = dict(factory_identity_absent=True,live_jellyfin_database_absent=True,
               decoder_files_checked=checked,decoder_hashes_and_owners='PASS',
               rootfs_check_service_and_pass_number='PASS',log_policy='PASS',
               ext4_fsck='PASS',scope='offline factory archive and rootfs; no hardware')
(directory/'OFFLINE-CHECK.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
