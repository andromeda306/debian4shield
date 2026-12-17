"""Injected only by verify-prepared-vm.py into its disposable QEMU snapshot.

Not a live migration tool: known legacy systemd files are adopted only here.
"""
# GUEST context provides p/pathlib, require(), subprocess, hashlib/json, time and opener.
require(subprocess.check_output(['systemd-detect-virt'],text=True).strip()=='qemu','Package check requires QEMU')
shared=p('/mnt/shield-packages');shared.mkdir(exist_ok=True)
subprocess.run(['mount','-t','9p','-o','trans=virtio,ro','shield-packages',str(shared)],check=True)
receipt=json.loads((shared/'BUILD.json').read_text());require(receipt['status']=='PASS_PACKAGE_ASSEMBLY','Unbuilt packages')
legacy=json.loads((shared/'LEGACY-UNIT-HASHES.json').read_text());removals=[]
for entry in legacy:
 path=p(entry['path'])
 require(str(path).startswith('/etc/systemd/system/'),'Invalid legacy unit path')
 if path.exists():
  require(not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==entry['sha256'],'Edited legacy unit: '+str(path))
  removals.append(path)
# Validate everything before mutation. Snapshot discards all changes on exit.
packages=[]
for name,item in receipt['packages'].items():
 archive=shared/item['file'];require(archive.parent==shared and archive.is_file(),'Package path escape')
 require(hashlib.sha256(archive.read_bytes()).hexdigest()==item['sha256'],'Package digest mismatch')
 packages.append(str(archive))
identity=p('/etc/machine-id').read_bytes();keys={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in p('/etc/ssh').glob('ssh_host_*_key')}
credentials={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in (p('/etc/shield/web-console.env'),p('/etc/default/jellyfin')) if x.exists()}
state=p('/var/lib/shield/package-state-test');state.parent.mkdir(exist_ok=True);state.write_text('persistent-test-state\n')
for path in removals:path.unlink()
# Known helper symlinks previously target /etc units. Repoint only matching links.
import posixpath
for link in p('/etc/systemd/system').glob('*.wants/*'):
 if link.is_symlink():
  target=os.readlink(link);absolute=posixpath.normpath(target if target.startswith('/') else str(link.parent)+'/'+target)
  if any(str(old)==absolute for old in removals):
   link.unlink();link.symlink_to('/usr/lib/systemd/system/'+p(absolute).name)
subprocess.run(['dpkg','--force-confold','--install',*packages],check=True,timeout=60)
subprocess.run(['dpkg','--force-confold','--install',*packages],check=True,timeout=60)
for name in receipt['packages']:
 actual=subprocess.check_output(['dpkg-query','-W','-f=${Version}',name],text=True)
 require(actual==receipt['version'],'Installed package version differs')
subprocess.run(['systemctl','daemon-reload'],check=True)
path=subprocess.check_output(['systemctl','show','shield-storage-guard.service','-p','FragmentPath','--value'],text=True).strip()
require(path=='/usr/lib/systemd/system/shield-storage-guard.service','Legacy unit shadows package')
subprocess.run(['/usr/sbin/shield-storage-guard','--check-start'],check=True)
require(p('/usr/lib/shield/media_storage.py').is_file(),'Packaged media helper missing')
if 'shield-console' in receipt['packages']:
 subprocess.run(['env','PYTHONDONTWRITEBYTECODE=1','PYTHONPATH=/usr/lib/shield-web-console/python','python3','/usr/lib/shield-web-console/runtime_check.py'],check=True,timeout=20)
 subprocess.run(['/usr/lib/shield-hevc/bin/ffmpeg-direct','-hide_banner','-version'],check=True,stdout=subprocess.DEVNULL,timeout=10)
 subprocess.run(['systemctl','restart','shield-web-console'],check=True)
 declaration=json.loads(p('/usr/lib/shield/appliance-release.json').read_text())
 require(set(declaration['components'])==set(receipt['packages']),'Release component mismatch')
 command=subprocess.check_output(['systemctl','show','jellyfin','-p','ExecStart','--value'],text=True)
 require('--ffmpeg=/usr/lib/shield-hevc/bin/ffmpeg' in command,'Packaged media adapter not selected')
subprocess.run(['systemctl','restart','jellyfin'],check=True)
deadline=time.monotonic()+120
while time.monotonic()<deadline:
 try:
  with opener.open('http://127.0.0.1:8096/System/Info/Public',timeout=4) as response:
   if response.status==200:break
 except Exception:pass
 time.sleep(2)
else:raise RuntimeError('Packaged Jellyfin service did not recover')
require(p('/etc/machine-id').read_bytes()==identity,'Package changed identity')
require(all(hashlib.sha256(p(name).read_bytes()).hexdigest()==sha for name,sha in keys.items()),'Package changed host keys')
require(state.read_text()=='persistent-test-state\n','Package changed mutable state')
require(all(hashlib.sha256(p(name).read_bytes()).hexdigest()==sha for name,sha in credentials.items()),'Package changed operator credentials/defaults')
if 'shield-console' in receipt['packages']:
 with opener.open('http://127.0.0.1:8080/',timeout=10) as response:require(response.status==200,'Packaged console unavailable')
require(not subprocess.check_output(['systemctl','--failed','--no-legend','--plain'],text=True).strip(),'Package left failed units')
extra_packages={'installed':receipt['version'],'dpkg_reinstall':'PASS','vendor_unit_path':path,'state_and_identity_preserved':True,'jellyfin_restart_http':200,'packages':list(receipt['packages']),'credentials_preserved':True,'legacy_units_adopted_in_vm':len(removals),'scope':'Disposable QEMU snapshot only; not a live migration or atomic updater'}
state.unlink()
print('SHIELD_PACKAGE_CHECK='+json.dumps(extra_packages),flush=True)
