"""Package archive integrity and factory identity gates without a real disk."""
import hashlib,io,json,sys,tarfile,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from shield_build.appliance_image import check_archive

class ApplianceImageTests(unittest.TestCase):
    def fixture(self,path,change=None):
        files={'etc/machine-id':b'', 'etc/fstab':b'PARTLABEL=darcy-root / ext4 defaults 0 1\n',
               'etc/shield/web-console.env':b'fixture credential', 'usr/bin/sudo':b'test-only',
               'usr/lib/modules/test/modules.dep':b'',
               'usr/lib/shield/appliance-release.json':json.dumps(dict(architecture='arm64',suite='trixie',version='1',kernel='test')).encode(),
               'usr/share/shield-build/bootstrap.json':json.dumps(dict(status='PASS_BOOTSTRAP_ASSEMBLY',kernel='test')).encode()}
        for package in ('shield-platform','shield-console','shield-media-runtime','shield-appliance'):
            name='usr/lib/'+package+'/fixture';files[name]=b'payload'
            files['usr/share/doc/'+package+'/file-inventory.json']=json.dumps(dict(version='1',files={name:dict(mode='0o644',sha256=hashlib.sha256(b'payload').hexdigest())})).encode()
        if change=='identity':files['etc/ssh/ssh_host_ed25519_key']=b'fake key'
        if change=='payload':files['usr/lib/shield-console/fixture']=b'corrupt'
        if change=='database':files['var/lib/jellyfin/jellyfin.db']=b'not a database'
        with tarfile.open(path,'w') as archive:
            for name,data in files.items():
                member=tarfile.TarInfo(name);member.mode=0o4755 if name=='usr/bin/sudo' else 0o600 if name=='etc/shield/web-console.env' else 0o644;member.size=len(data);archive.addfile(member,io.BytesIO(data))
            if change=='duplicate':archive.addfile(tarfile.TarInfo('etc/machine-id'),io.BytesIO(b''))
    def test_valid_factory_checks_package_bytes_and_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'root.tar';self.fixture(path);self.assertEqual(check_archive(path)['package_files_checked'],4)
    def test_corruption_identity_database_and_duplicate_paths_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            for change in ('payload','identity','database','duplicate'):
                with self.subTest(change=change):
                    path=Path(temp)/(change+'.tar');self.fixture(path,change)
                    with self.assertRaises(ValueError):check_archive(path)
