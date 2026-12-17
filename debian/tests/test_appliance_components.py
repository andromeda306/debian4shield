"""Component archive admission and actual full package payloads; no device access."""
import copy,hashlib,io,json,os,shutil,subprocess,sys,tarfile,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'debian'))
from shield_build import appliance,appliance_components as components
class ComponentArchiveTests(unittest.TestCase):
 def test_rejects_traversal_links_duplicates_and_changed_payload(self):
  with tempfile.TemporaryDirectory() as temporary:
   archive=Path(temporary)/'input.tar'
   for kind in ('escape','symlink','duplicate','hash'):
    with self.subTest(kind=kind):
     with tarfile.open(archive,'w') as tar:
      if kind=='hash':
       for name,data in [('root/file',b'actual'),('root/manifest.json',json.dumps({'files':{'file':'0'*64}}).encode())]:
        item=tarfile.TarInfo(name);item.size=len(data);tar.addfile(item,io.BytesIO(data))
      else:
       item=tarfile.TarInfo('../escape' if kind=='escape' else 'root/file');item.size=1
       if kind=='symlink':item.type=tarfile.SYMTYPE;item.linkname='/etc/passwd';item.size=0;tar.addfile(item)
       else:
        tar.addfile(item,io.BytesIO(b'x'))
        if kind=='duplicate':tar.addfile(item,io.BytesIO(b'x'))
     with self.assertRaises(ValueError):components.payload(archive,'root','manifest.json')
 def test_missing_full_inputs_fail_before_creating_output(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
   out=Path(temporary)/'missing'
   with self.assertRaisesRegex(ValueError,'Explicit locked artifacts'):appliance.build(ROOT/'debian/appliance/full.json',out)
   self.assertFalse(out.exists())
 def test_full_packages_have_dependency_locks_licenses_and_unchanged_media_bits(self):
  # Test the recipe with explicit existing locked inputs, not guessed cache discovery.
  source=ROOT/'build/appliance-20261117/full-inputs.json'
  if not source.exists():self.skipTest('Full component artifacts not supplied')
  inputs={name:ROOT/path for name,path in json.loads(source.read_text()).items()}
  if not all(p.exists() for p in inputs.values()):self.skipTest('Full component artifact missing')
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
   out=Path(temporary)/'packages';receipt=appliance.build(ROOT/'debian/appliance/full.json',out,inputs)
   self.assertEqual(set(receipt['packages']),{'shield-platform','shield-console','shield-media-runtime','shield-appliance'})
   old=os.umask(0o077)
   try:repeat=appliance.build(ROOT/'debian/appliance/full.json',Path(temporary)/'repeat',inputs)
   finally:os.umask(old)
   for name,artifact in receipt['packages'].items():self.assertEqual(artifact['sha256'],repeat['packages'][name]['sha256'])
   full=appliance.load(ROOT/'debian/appliance/full.json')
   for name,expected in receipt['packages'].items():
    archive=out/expected['file'];depends=subprocess.check_output(['dpkg-deb','-f',str(archive),'Depends'],text=True)
    if name!='shield-platform':self.assertIn('shield-platform (= '+full['version']+')',depends)
    subprocess.run(['dpkg-deb','-x',str(archive),str(out/'extract')],check=True)
   extracted=out/'extract';manifest=json.loads((extracted/'usr/lib/shield-hevc/manifest.json').read_text())
   for name,sha in manifest['files'].items():self.assertEqual(hashlib.sha256((extracted/'usr/lib/shield-hevc'/name).read_bytes()).hexdigest(),sha)
   native,original=components.payload(inputs['media'],'opt/shield-hevc','manifest.json')
   entrypoints={'bin/ffmpeg':'debian/jellyfin/hevc_launcher.py',
                'bin/hevc_adapter.py':'debian/jellyfin/hevc_adapter.py'}
   for destination,source_path in entrypoints.items():
    self.assertEqual((extracted/'usr/lib/shield-hevc'/destination).read_bytes(),(ROOT/source_path).read_bytes())
    self.assertEqual(receipt['inputs'][source_path],manifest['files'][destination])
   self.assertEqual(set(manifest['files']),set(original['files']))
   for name in native.keys()-entrypoints.keys()-{'manifest.json'}:
    self.assertEqual(manifest['files'][name],original['files'][name])
   service=(extracted/'usr/lib/systemd/system/jellyfin.service.d/30-shield-media-runtime.conf').read_text()
   self.assertIn('--ffmpeg=/usr/lib/shield-hevc/bin/ffmpeg',service)
   self.assertTrue((extracted/'usr/share/doc/shield-media-runtime/COPYING.GPLv2').is_file())
   self.assertTrue((extracted/'usr/lib/shield-web-console/GHOSTTY-WEB-LICENSE').is_file())
   self.assertTrue((extracted/'usr/lib/systemd/system/shield-appliance-setup.service').is_file())
   self.assertFalse((extracted/'etc/shield').exists());self.assertFalse((extracted/'var/lib/jellyfin').exists())
