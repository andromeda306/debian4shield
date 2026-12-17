"""Native clean bootstrap, executed only in a disposable QEMU builder snapshot."""
import hashlib,json,os,pathlib,shutil,subprocess,tarfile,time
p=pathlib.Path
if os.geteuid() or os.uname().machine!='aarch64' or b'linux,dummy-virt' not in p('/proc/device-tree/compatible').read_bytes():raise RuntimeError('Disposable native ARM64 QEMU builder required')
shared=p('/mnt/shield-bootstrap');shared.mkdir(exist_ok=True);subprocess.run(['mount','-t','9p','-o','trans=virtio,ro','shield-bootstrap',str(shared)],check=True)
exchange=p('/mnt/shield-export');exchange.mkdir(exist_ok=True);subprocess.run(['mount','-t','9p','-o','trans=virtio,version=9p2000.L','shield-export',str(exchange)],check=True)
def file_sha(path):
 with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
for name,sha in json.loads((shared/'INPUTS.json').read_text()).items():
 path=shared/name
 if path.resolve().is_relative_to(shared) is False or file_sha(path)!=sha:raise ValueError('Bootstrap input changed')
recipe=json.loads((shared/'bootstrap.json').read_text());packages=json.loads((shared/'packages/BUILD.json').read_text());env=dict(os.environ,DEBIAN_FRONTEND='noninteractive')
def run(args,**kwargs):
 print('BOOTSTRAP_COMMAND='+args[0]+' '+args[1],flush=True)
 return subprocess.run(args,check=True,env=env,**kwargs)
if not recipe.get('factory_base_sha256'):
 run(['apt-get','update','--error-on=any']);run(['apt-get','-y','--no-install-recommends','install','mmdebstrap'])
root=p('/var/lib/shield-bootstrap-root')
if root.exists():raise RuntimeError('Fresh builder root required')
command=['mmdebstrap','--mode=root','--variant=minbase','--architectures=arm64','--components=main,non-free-firmware','--include='+','.join(recipe['seed_packages']),r'--essential-hook=mkdir -p "$1/usr/sbin"; printf "#!/bin/sh\nexit 101\n" > "$1/usr/sbin/policy-rc.d"; chmod 755 "$1/usr/sbin/policy-rc.d"','--format=directory',recipe['suite'],str(root),*recipe['repositories']]
parent_bootstrap=None
previous_console=None
if recipe.get('factory_base_sha256'):
 root.mkdir()
 run(['tar','--numeric-owner','-xpf',str(shared/'factory-base.tar'),'-C',str(root)])
 parent_bootstrap=hashlib.sha256((root/'usr/share/shield-build/bootstrap.json').read_bytes()).hexdigest()
 original_console=root/'etc/default/console-setup'
 if original_console.is_file():previous_console=original_console.read_bytes()
else:run(command)
# mmdebstrap restores its own temporary policy hook on completion. Keep an
# explicit build-only policy for subsequent chroot package installation.
(root/'usr/sbin/policy-rc.d').write_text('#!/bin/sh\nexit 101\n');(root/'usr/sbin/policy-rc.d').chmod(0o755)
def inside(args,**kwargs):return run(['chroot',str(root),*args],**kwargs)
(root/'etc/resolv.conf').unlink(missing_ok=True);(root/'etc/resolv.conf').write_text(p('/etc/resolv.conf').read_text())
inside(['extrepo','enable','jellyfin']);inside(['apt-get','update','--error-on=any'])
if parent_bootstrap:inside(['apt-get','-y','--no-remove','-o','Dpkg::Options::=--force-confold','full-upgrade'])
console_config=shared/'console-setup'
install=['jellyfin']
if console_config.is_file():install.extend(['console-setup','fonts-terminus'])
inside(['apt-get','-y','--no-install-recommends','install',*install])
if console_config.is_file():
 console_setup=root/'etc/default/console-setup'
 console_setup.write_bytes(previous_console if previous_console is not None else console_config.read_bytes())
 inside(['setupcon','--save-only','--font-only'])
staging=root/'tmp/shield-packages';staging.mkdir()
archives=[]
for item in packages['packages'].values():
 source=shared/'packages'/item['file'];shutil.copy2(source,staging/source.name);archives.append('/tmp/shield-packages/'+source.name)
inside(['dpkg','--force-confold','--install',*archives]);shutil.rmtree(staging)
# Hardware-only files: never clone an existing rootfs or replace Debian-owned firmware.
owned=set()
for listing in (root/'var/lib/dpkg/info').glob('*.list'):owned.update(listing.read_text().splitlines())
hardware=json.loads((shared/'hardware-manifest.json').read_text());retained=[]
with tarfile.open(shared/'hardware.tar') as archive:
 for item in archive:
  if not item.isfile() or item.name.startswith('/') or '..' in p(item.name).parts or not item.name.startswith(('usr/lib/modules/','usr/lib/firmware/','usr/share/doc/shield-hardware/')):raise ValueError('Invalid hardware member')
  data=archive.extractfile(item).read()
  if hashlib.sha256(data).hexdigest()!=hardware['files'][item.name]:raise ValueError('Hardware digest mismatch')
  target=root/item.name
  if target.exists():
   if '/'+item.name in owned:retained.append(item.name);continue
   if target.read_bytes()!=data:raise ValueError('Unexpected preexisting hardware file')
  target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data);target.chmod(0o644)
inside(['depmod','-a',recipe['kernel']])
admin=recipe['admin'];inside(['groupadd','-f','media']);inside(['groupadd','-f','render'])
inside(['usermod','-a','-G','media','jellyfin'])
if not any(line.startswith(admin+':') for line in (root/'etc/passwd').read_text().splitlines()):inside(['useradd','--create-home','--shell','/bin/bash','--groups','sudo,systemd-journal,video,render,media',admin])
inside(['passwd','-l','root'])
# Explicit bring-up seed matches the existing approved bring-up profile. No login keys.
if recipe['access_mode']!='bringup':raise ValueError('Production provisioning requires separate reviewed seed')
inside(['chpasswd'],input=admin+':shield\n',text=True)
(root/'etc/shield').mkdir(exist_ok=True);(root/'etc/shield/admin-user').write_text(admin+'\n');(root/'etc/shield/access-mode').write_text('bringup\n')
(root/'etc/ssh/sshd_config.d/10-shield.conf').write_text('PermitRootLogin no\nPubkeyAuthentication yes\nPasswordAuthentication yes\nKbdInteractiveAuthentication no\n')
inside(['env','SHIELD_WEB_PASSWORD=shield','python3','/usr/lib/shield-web-console/credentials.py','--file','/etc/shield/web-console.env','--user',admin])
(root/'etc/sudoers.d/10-shield-admin').write_text(admin+' ALL=(ALL:ALL) NOPASSWD: ALL\n');(root/'etc/sudoers.d/10-shield-admin').chmod(0o440);inside(['visudo','-cf','/etc/sudoers'])
(root/'etc/hostname').write_text('shield\n');(root/'etc/hosts').write_text('127.0.0.1 localhost\n127.0.1.1 shield\n::1 localhost ip6-localhost\n');(root/'etc/fstab').write_text('PARTLABEL=darcy-root / ext4 defaults,noatime 0 1\n')
(root/'etc/apt/sources.list').write_text('');shutil.copy2(shared/'debian.sources',root/'etc/apt/sources.list.d/debian.sources');shutil.copy2(shared/'wifi.network',root/'etc/systemd/network/30-wifi.network')
(root/'etc/samba/smb.conf').write_text((shared/'smb.conf.in').read_text().replace('@ADMIN@',admin).replace('/usr/local/sbin/','/usr/sbin/'))
media=root/'srv/media';media.mkdir(parents=True,exist_ok=True);inside(['chown','root:root','/srv/media']);media.chmod(0);(root/'etc/shield/media-underlay-protected').write_text('Underlying media mount directory has no access permissions.\n')
(root/'etc/shield/samba-initial-password').write_text('shield\n');(root/'etc/shield/samba-initial-password').chmod(0o600)
# Apply reviewed factory-only resource transforms to vendor-owned conffiles.
# dpkg retains these as local configuration, not overlapping package ownership.
for name in ('apt','dpkg'):shutil.copy2(shared/(name+'.logrotate'),root/'etc/logrotate.d'/name)
run(['bash',str(shared/'configure-resources.sh'),str(root)])
# Keep a visible diagnostic marker rather than pretending the generic NVRAM MAC is validated.
(root/'etc/shield/wifi-status').write_text('Darcy firmware supplied; physical association and unique Wi-Fi identity pending.\n')
for unit in ('ssh.service','systemd-networkd.service','systemd-resolved.service','systemd-timesyncd.service','iwd.service','darcy-thermal-guard.service','shield-storage-guard.timer','shield-capture-boot.service','shield-shutdown-capture.service','shield-web-console.service','jellyfin.service'):
 run(['systemctl','--root='+str(root),'enable',unit])
for unit in ('smbd.service','nmbd.service','samba-ad-dc.service'):
 if (root/'usr/lib/systemd/system'/unit).exists():run(['systemctl','--root='+str(root),'disable',unit])
run(['systemctl','--root='+str(root),'set-default','multi-user.target'])
print('BOOTSTRAP_STAGE=sanitize',flush=True)
(root/'etc/resolv.conf').unlink(missing_ok=True);(root/'etc/resolv.conf').symlink_to('../run/systemd/resolve/stub-resolv.conf')
(root/'usr/sbin/policy-rc.d').unlink(missing_ok=True);inside(['apt-get','clean'])
for key in (root/'etc/ssh').glob('ssh_host_*'):key.unlink()
(root/'etc/machine-id').write_bytes(b'');(root/'var/lib/systemd/random-seed').unlink(missing_ok=True)
for directory in ('var/lib/samba','var/cache/samba'):
 for file in (root/directory).rglob('*'):
  if file.is_file() and (file.suffix in ('.tdb','.ldb','.keytab') or directory=='var/cache/samba'):file.unlink()
if list((root/'var/lib/jellyfin').rglob('*.db')):raise RuntimeError('Unexpected initialized application database in factory root')
for directory in ('home/shield/.ssh','root/.ssh'):
 if (root/directory).exists() and any((root/directory).iterdir()):raise RuntimeError('Login key in factory root')
installed=inside(['dpkg-query','-W','-f=${binary:Package}\t${Version}\n'],capture_output=True,text=True).stdout
source_indices={str(path.relative_to(root)):hashlib.sha256(path.read_bytes()).hexdigest() for path in (root/'var/lib/apt/lists').rglob('*') if path.is_file()}
proof={'scope':'Native ARM64 factory assembly from signed repositories; assembly_mode and parent hashes distinguish clean bootstrap from checked factory refresh','status':'PASS_BOOTSTRAP_ASSEMBLY','assembly_mode':'verified-factory-refresh' if parent_bootstrap else 'mmdebstrap','parent_bootstrap_sha256':parent_bootstrap,'base_factory_sha256':recipe.get('factory_base_sha256'),'kernel':recipe['kernel'],'packages':dict(line.split('\t',1) for line in installed.splitlines()),'repository_indices':source_indices,'debian_owned_firmware_retained':retained,'bootstrap_inputs':json.loads((shared/'INPUTS.json').read_text()),'physical_hardware_verified':False,'production_access_ready':False}
(root/'usr/share/shield-build').mkdir(parents=True,exist_ok=True);(root/'usr/share/shield-build/packages.tsv').write_text(installed);(root/'usr/share/shield-build/bootstrap.json').write_text(json.dumps(proof,indent=2)+'\n');(exchange/'BOOTSTRAP-CHECK.json').write_text(json.dumps(proof,indent=2)+'\n')
archive=exchange/'rootfs.tar.partial';run(['tar','--numeric-owner','--one-file-system',*['--exclude=./'+x for x in ('dev/*','proc/*','sys/*','run/*','tmp/*','var/log/*','var/cache/apt/*')],'-C',str(root),'-cpf',str(archive),'.']);archive.rename(exchange/'rootfs.tar')
print('SHIELD_VM_RESULT='+json.dumps({'kernel':os.uname().release,'clean_appliance_bootstrap':'PASS','assembly_mode':proof['assembly_mode'],'factory_archive_exported':True,'package_count':len(proof['packages'])}),flush=True)
subprocess.run(['systemctl','poweroff'],check=True)
