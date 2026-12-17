"""Execute media registration against a fake mounted-media provider and temp /etc."""
import os,shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

class MediaRegistrationTests(unittest.TestCase):
    def test_registration_creates_mutable_dropin_without_legacy_overlay_directory(self):
        if not shutil.which('fakeroot'):self.skipTest('fakeroot unavailable')
        with tempfile.TemporaryDirectory() as temporary:
            work=Path(temporary);(work/'etc/shield').mkdir(parents=True)
            (work/'etc/systemd/system').mkdir(parents=True)
            (work/'etc/shield/media-underlay-protected').write_text('protected fixture')
            library=work/'media/library';library.mkdir(parents=True)
            provider=work/'media.py'
            provider.write_text('def inspect(expected):\n return '+repr(dict(filesystem='ext4',reason='',available=True,share_path=str(library),uuid='abcd-1234',source='/dev/FAKE',drives=[]))+'\n')
            source=(ROOT/'debian/overlay/usr/local/sbin/shield-configure-media').read_text()
            source=source.replace('/usr/local/lib/shield/media_storage.py',str(provider)).replace('/etc/',str(work/'etc')+'/').replace("grp.getgrnam('media').gr_gid",'os.getgid()')
            script=work/'register';script.write_text(source)
            tools=work/'bin';tools.mkdir()
            for name,text in {'id':'#!/bin/sh\necho 0\n','systemctl':'#!/bin/sh\nexit 0\n'}.items():
                path=tools/name;path.write_text(text);path.chmod(0o755)
            env=dict(os.environ,PATH=str(tools)+':'+os.environ['PATH'])
            result=subprocess.run(['fakeroot','bash',str(script),'--uuid','abcd-1234'],env=env,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            dropin=work/'etc/systemd/system/smbd.service.d/30-media-mount.conf'
            self.assertIn('BindsTo=srv-media.mount',dropin.read_text())
            self.assertIn('What=/dev/disk/by-uuid/abcd-1234',(work/'etc/systemd/system/srv-media.mount').read_text())
            self.assertEqual((work/'etc/shield/media-uuid').read_text(),'abcd-1234\n')
