# Executed as root only inside the disposable QEMU virt image check.
import json
import os
from pathlib import Path
import subprocess

p = Path
if os.geteuid() or os.uname().machine != 'aarch64' or b'linux,dummy-virt' not in p('/proc/device-tree/compatible').read_bytes():
    raise RuntimeError('Disposable ARM64 QEMU guest required')
exchange = p('/mnt/shield-export')
exchange.mkdir(parents=True, exist_ok=True)
subprocess.run(['mount','-t','9p','-o','trans=virtio,version=9p2000.L','shield-export',str(exchange)],check=True)

def run(*args):
    return subprocess.run(args,check=True,text=True,capture_output=True).stdout

def packages():
    return dict(line.split('\t',1) for line in run('dpkg-query','-W','-f=${binary:Package}\t${Version}\n').splitlines())

before = packages()
env = dict(os.environ,DEBIAN_FRONTEND='noninteractive')
for label,args in [
    ('refresh',['apt-get','update','--error-on=any']),
    ('upgrade',['apt-get','-y','--no-remove','-o','Dpkg::Options::=--force-confold','full-upgrade']),
]:
    print('PACKAGE_STAGE='+label,flush=True)
    result = subprocess.run(args,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (exchange/(label+'.log')).write_text(result.stdout)
    result.check_returncode()
remaining = run('apt-get','-s','--no-remove','full-upgrade')
(exchange/'remaining-updates.log').write_text(remaining)
if any(line.startswith(('Inst ','Remv ')) for line in remaining.splitlines()):
    raise RuntimeError('Unapplied package updates remain')
if run('dpkg','--audit').strip():
    raise RuntimeError('Package database audit failed')
run('testparm','-s')
after = packages()
changed = {k:{'before':before.get(k),'after':v} for k,v in after.items() if before.get(k)!=v}
report = {'scope':'Signed APT update/full-upgrade in disposable ARM64 VM',
          'status':'PASS','changed':changed,'remaining_updates':0,
          'package_count':len(after),'repositories':run('sh','-c','cat /etc/apt/sources.list.d/*')}
(exchange/'PACKAGE-UPDATES.json').write_text(json.dumps(report,indent=2)+'\n')
run('apt-get','clean')
p('/usr/share/shield-build/packages.tsv').write_text(''.join(k+'\t'+v+'\n' for k,v in sorted(after.items())))
metadata_path = p('/etc/shield/prepared-build.json')
metadata = json.loads(metadata_path.read_text())
metadata['decoder_hardware_verified'] = False
metadata['decoder_checkpoint_hardware_verified'] = 'bounded MPEG2/H264 only'
metadata['package_refresh'] = 'Signed APT full-upgrade; zero pending upgrades'
metadata_path.write_text(json.dumps(metadata,indent=2)+'\n')
# Boot-generated identities and logs must never become reusable image contents.
for f in p('/etc/ssh').glob('ssh_host_*'):
    f.unlink()
p('/etc/machine-id').write_bytes(b'')
for directory in ('/var/lib/samba','/var/cache/samba'):
    for f in p(directory).rglob('*'):
        if f.is_file() and (f.suffix in ('.tdb','.ldb','.keytab') or directory=='/var/cache/samba'):
            f.unlink()
p('/var/lib/shield/samba-account.ready').unlink(missing_ok=True)
if list(p('/var/lib/jellyfin').rglob('*.db')):
    raise RuntimeError('Unexpected Jellyfin database in factory refresh')
for directory in ('/home/shield/.ssh','/root/.ssh'):
    if p(directory).exists() and any(p(directory).iterdir()):
        raise RuntimeError('Unexpected reusable image login keys')
exclude=['dev/*','proc/*','sys/*','run/*','tmp/*','mnt/*','var/log/*',
         'var/lib/systemd/random-seed','var/lib/systemd/network/*',
         'home/shield/.bash_history','root/.bash_history']
archive = exchange/'rootfs.tar.partial'
print('PACKAGE_STAGE=export',flush=True)
subprocess.run(['tar','--numeric-owner','--one-file-system',*['--exclude=./'+x for x in exclude],
                '-C','/','-cpf',str(archive),'.'],check=True)
archive.rename(exchange/'rootfs.tar')
print('SHIELD_VM_RESULT='+json.dumps({'kernel':os.uname().release,'package_refresh':'PASS',
    'changed_packages':len(changed),'remaining_updates':0,'factory_archive_exported':True}),flush=True)
subprocess.run(['systemctl','poweroff'],check=True)
