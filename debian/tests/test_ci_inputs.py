"""CI data extraction/publication boundaries; tiny regular fixtures, no network/VM."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import tarfile
import tempfile
import unittest
from shield_build.ci_inputs import ROOT, digest, unpack


class CiInputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT/'build')
        self.base = Path(self.temp.name)
    def tearDown(self):
        self.temp.cleanup()
    def fixture(self, names=('kernel/Image',), kind=None, corrupt=False):
        path = self.base/'inputs.tar.gz'
        files = {}
        with tarfile.open(path, 'w:gz') as archive:
            for name in names:
                data = b'fixture'+bytes(4096)
                member = tarfile.TarInfo(name)
                member.mode = 0o644
                member.size = len(data)
                if kind:
                    member.type = kind
                    member.linkname = '/etc/passwd'
                    member.size = 0
                archive.addfile(member, io.BytesIO(data) if not kind else None)
                files[name] = dict(bytes=member.size, sha256=hashlib.sha256(b'other' if corrupt else data).hexdigest())
        return path, dict(schema=1, archive_sha256=digest(path), files=files)
    def test_whole_archive_pin_checked_before_output(self):
        archive, lock = self.fixture()
        lock['archive_sha256'] = '0'*64
        with self.assertRaises(ValueError):
            unpack(archive, lock, self.base/'out')
        self.assertFalse((self.base/'out').exists())
    def test_redirected_duplicate_and_escaping_members_refused(self):
        for names, kind in [(('../escape',), None), (('x','x'), None),
                            (('link',), tarfile.SYMTYPE), (('link',), tarfile.LNKTYPE)]:
            with self.subTest(names=names, kind=kind):
                archive, lock = self.fixture(names, kind)
                with self.assertRaises(ValueError):
                    unpack(archive, lock, self.base/'out')
                self.assertFalse((self.base/'out').exists())
    def test_missing_and_oversized_member_refused(self):
        archive, lock = self.fixture()
        lock['files']['absent'] = dict(bytes=1, sha256='0'*64)
        with self.assertRaises(ValueError):
            unpack(archive, lock, self.base/'out')
        self.assertFalse((self.base/'out').exists())
    def test_changed_member_marks_incomplete_kit_invalid(self):
        archive, lock = self.fixture(corrupt=True)
        with self.assertRaises(ValueError):
            unpack(archive, lock, self.base/'out')
        self.assertTrue((self.base/'out/INVALID').is_file())
    def test_regular_files_and_zero_bytes_roundtrip(self):
        archive, lock = self.fixture()
        out = unpack(archive, lock, self.base/'out')
        self.assertEqual((out/'kernel/Image').read_bytes(), b'fixture'+bytes(4096))
        self.assertEqual((out/'kernel/Image').stat().st_mode & 0o777, 0o644)
        with self.assertRaises(ValueError):
            unpack(archive, lock, out)
    def test_failed_vm_cannot_create_publication(self):
        publish = runpy.run_path(str(ROOT/'debian/ci/build-image.py'))['publication']
        with self.assertRaises(ValueError):
            publish(self.base, self.base, {}, dict(status='FAIL'), {})
        self.assertFalse((self.base/'publish').exists())
    def test_publication_fixed_allowlist_excludes_kit_recovery_and_private_state(self):
        publish = runpy.run_path(str(ROOT/'debian/ci/build-image.py'))['publication']
        for name in ('image/usb-disk-appliance.img', 'image/OFFLINE-CHECK.json',
                     'vm-media/VM-CHECK.json', 'packages/BUILD.json',
                     'sdk/payload/boot-hevc-server.img', 'sdk/private-key', 'sdk/recovery.img'):
            p = self.base/name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b'fixture')
        image = self.base/'image/usb-disk-appliance.img'
        vm = dict(status='PASS', qemu_exit=0, source_image_sha256=digest(image), kernel='fixture')
        out = publish(self.base, self.base/'sdk', dict(archive_sha256='fixture'), vm,
                      dict(assembly_mode='mmdebstrap', kernel='fixture', packages={'shield-platform':'fixture', 'shield-appliance':'fixture'}))
        names = {p.name for p in out.iterdir()}
        self.assertNotIn('private-key', names)
        self.assertNotIn('recovery.img', names)
        self.assertNotIn('sdk', names)
        manifest = json.loads((out/'manifest.json').read_text())
        self.assertIn('usb-disk-appliance.img.xz', names)
        bom = json.loads((out/'SBOM.cdx.json').read_text())
        self.assertEqual(bom['metadata']['component']['hashes'][0]['content'], digest(image))
        self.assertIn('shield-platform', {entry['name'] for entry in bom['components']})
        self.assertIn('SBOM.cdx.json', {entry['name'] for entry in manifest['artifacts']})
        for entry in manifest['artifacts']:
            self.assertEqual(digest(out/entry['name']), entry['sha256'])
