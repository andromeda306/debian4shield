"""Real Debian package artifacts and disposable dpkg state; no host/device install."""
import contextlib,copy,hashlib,io,json,os,runpy,shutil,subprocess,sys,tarfile,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'debian'))
from shield_build import appliance
class AppliancePackageTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  if not shutil.which('aarch64-linux-gnu-gcc'):raise unittest.SkipTest('Cross compiler unavailable')
  cls.temporary=tempfile.TemporaryDirectory(dir=ROOT/'build');cls.work=Path(cls.temporary.name)
  cls.manifest=ROOT/'debian/appliance/release.json'
  cls.one=appliance.build(cls.manifest,cls.work/'one')
  old=os.umask(0o077)
  try:cls.two=appliance.build(cls.manifest,cls.work/'two')
  finally:os.umask(old)
 @classmethod
 def tearDownClass(cls):cls.temporary.cleanup()
 def archive(self,name,which='one'):return self.work/which/self.one['packages'][name]['file']
 def test_identical_inputs_produce_byte_identical_root_owned_packages_without_secrets(self):
  for name in self.one['packages']:
   a=self.archive(name);b=self.archive(name,'two');self.assertEqual(a.read_bytes(),b.read_bytes())
   raw=subprocess.check_output(['dpkg-deb','--fsys-tarfile',str(a)])
   with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
    for item in tar.getmembers():
     self.assertEqual((item.uid,item.gid),(0,0));self.assertNotIn('/usr/local/',item.name)
     self.assertFalse(any(x in item.name for x in ('authorized_keys','ssh_host_','machine-id','__pycache__')))
   self.assertEqual(subprocess.check_output(['dpkg-deb','-f',str(a),'Architecture'],text=True).strip(),'arm64')
 def test_vendor_units_use_packaged_helpers_but_mutable_mount_configuration_stays_in_etc(self):
  root=self.work/'extract';subprocess.run(['dpkg-deb','-x',str(self.archive('shield-platform')),str(root)],check=True)
  unit=(root/'usr/lib/systemd/system/shield-storage-guard.service').read_text()
  self.assertIn('ExecStart=/usr/sbin/shield-storage-guard',unit)
  helper=(root/'usr/sbin/shield-configure-media').read_text()
  self.assertIn('/usr/lib/shield/media_storage.py',helper)
  self.assertIn('/etc/systemd/system',helper)
  self.assertFalse((root/'etc/systemd/system').exists())
  # A RemainAfterExit unit can appear active even when its ExecStop cannot run.
  # Check the actual package payload, including late systemd shutdown hooks.
  for executable in ('usr/sbin/shield-shutdown-capture',
                     'usr/lib/systemd/system-shutdown/90-shield-shutdown-marker'):
   self.assertEqual((root/executable).stat().st_mode & 0o777,0o755)
 def test_rejects_manifest_paths_duplicate_destinations_and_identity_payloads(self):
  original=json.loads(self.manifest.read_text())
  for change in ('escape','identity','duplicate','cache','version'):
   with self.subTest(change=change),tempfile.NamedTemporaryFile(mode='w',suffix='.json',dir=ROOT/'debian/appliance') as temp:
    spec=copy.deepcopy(original);files=spec['packages']['shield-platform']['files']
    if change=='escape':files[0]['source']='../outside'
    if change=='identity':files[0]['destination']='etc/ssh/ssh_host_ed25519_key'
    if change=='duplicate':files.append(copy.deepcopy(files[0]))
    if change=='cache':files[0]['source']='debian/overlay/__pycache__/module.pyc'
    if change=='version':spec['version']='0.1.0~dev2'
    json.dump(spec,temp);temp.flush()
    with self.assertRaises(ValueError):appliance.load(Path(temp.name))
 def test_real_dpkg_upgrade_reinstall_removal_preserve_operator_config_and_unowned_state(self):
  if not shutil.which('fakeroot'):self.skipTest('fakeroot unavailable')
  root=self.work/'dpkg-root';(root/'var/lib/dpkg').mkdir(parents=True);(root/'var/lib/dpkg/status').touch();(root/'etc/shield').mkdir(parents=True)
  state=root/'etc/shield/media-uuid';state.write_text('operator-media-id\n')
  def dpkg(*args):
   # This package has no maintainer scripts or triggers. Dependencies deliberately
   # bypassed ONLY for this empty-root ownership test, not target acceptance.
   cmd=['fakeroot','dpkg','--root='+str(root),'--force-architecture','--force-depends','--force-confold',*map(str,args)]
   r=subprocess.run(cmd,capture_output=True,text=True,env=dict(os.environ,FAKEROOTDONTTRYCHOWN='1'));self.assertEqual(r.returncode,0,r.stderr)
  dpkg('--install',self.archive('shield-platform'))
  config=root/'etc/ssh/sshd_config.d/10-shield.conf';config.write_text('# operator policy\nPermitRootLogin no\n')
  with tempfile.NamedTemporaryFile(mode='w',suffix='.json',dir=ROOT/'debian/appliance') as temp:
   spec=json.loads(self.manifest.read_text());spec['version']='0.1.0~dev2';spec['packages']['shield-appliance']['depends']=['shield-platform (= 0.1.0~dev2)'];json.dump(spec,temp);temp.flush()
   with tempfile.TemporaryDirectory(dir=ROOT/'debian/overlay') as srcdir:
    source=Path(srcdir)/'ssh.conf';source.write_text('# new release default\nPermitRootLogin no\nPasswordAuthentication no\n')
    for entry in spec['packages']['shield-platform']['files']:
     if entry['destination']=='etc/ssh/sshd_config.d/10-shield.conf':entry['source']=str(source.relative_to(ROOT))
    temp.seek(0);temp.truncate();json.dump(spec,temp);temp.flush()
    new=appliance.build(Path(temp.name),self.work/'upgrade')
  dpkg('--install',self.work/'upgrade'/new['packages']['shield-platform']['file']);dpkg('--install',self.work/'upgrade'/new['packages']['shield-platform']['file'])
  self.assertIn('# new release default',config.with_suffix('.conf.dpkg-dist').read_text());self.assertEqual(config.read_text(),'# operator policy\nPermitRootLogin no\n');self.assertEqual(state.read_text(),'operator-media-id\n')
  status=(root/'var/lib/dpkg/status').read_text();self.assertIn('Version: 0.1.0~dev2',status)
  dpkg('--remove','shield-platform');self.assertTrue(config.exists());self.assertEqual(state.read_text(),'operator-media-id\n')
