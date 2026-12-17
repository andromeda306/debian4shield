import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('gpu_stage', ROOT / 'debian/stage-gpu-tools.py')
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


class StagingTests(unittest.TestCase):
    def test_tamper_and_destination_escape_refused_before_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            payload, destination = base / 'payload', base / 'destination'
            name = 'opt/shield-gpu-test/probe'
            source = payload / name
            source.parent.mkdir(parents=True)
            source.write_bytes(b'verified')
            manifest = {'files': {name: {'sha256': hashlib.sha256(b'verified').hexdigest(), 'mode': 0o755}}}
            self.assertEqual(len(stage.checked_files(payload, manifest, destination)), 1)
            self.assertFalse(destination.exists())
            source.write_bytes(b'tampered')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                stage.checked_files(payload, manifest, destination)
            source.write_bytes(b'verified')
            destination.mkdir()
            (destination / 'opt').symlink_to(base / 'elsewhere', target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                stage.checked_files(payload, manifest, destination)

    def test_disallowed_paths_and_existing_different_files_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            for name in ('/etc/passwd', 'opt/shield-gpu-test/../../bad', 'etc/passwd'):
                with self.assertRaisesRegex(ValueError, 'Disallowed'):
                    stage.checked_files(base, {'files': {name: {}}}, base)
            source = base / 'payload/opt/shield-gpu-test/probe'
            target = base / 'target/opt/shield-gpu-test/probe'
            source.parent.mkdir(parents=True)
            target.parent.mkdir(parents=True)
            source.write_bytes(b'a')
            target.write_bytes(b'b')
            with self.assertRaisesRegex(ValueError, 'different destination'):
                stage.checked_files(base / 'payload', {'files': {'opt/shield-gpu-test/probe': {
                    'sha256': hashlib.sha256(b'a').hexdigest(), 'mode': 0o644}}}, base / 'target')
            self.assertEqual(target.read_bytes(), b'b')


class FilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = ROOT / 'build/gpu-probes/x86_64/gpu-video-filter'
        if not cls.binary.is_file():
            raise unittest.SkipTest('Optional private native GPU probes not built')
        cls.env = dict(os.environ, LIBGL_ALWAYS_SOFTWARE='1', GALLIUM_DRIVER='softpipe',
            LD_LIBRARY_PATH=str(ROOT / 'build/mesa-isolated-x86_64/install/lib') + ':' +
            str(ROOT / 'build/gpu-build-tools/root/usr/lib/x86_64-linux-gnu'))

    def run_probe(self, *args, data=b''):
        return subprocess.run([str(self.binary), *args], input=data, capture_output=True,
                              env=self.env, timeout=20)

    def test_shader_known_answers_and_explicit_software_label(self):
        result = self.run_probe('--software-check', '64', '36', '32', '18', '8')
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertTrue(receipt['software_validation_only'])
        self.assertTrue(receipt['shader_known_answers_passed'])
        self.assertEqual(receipt['frames'], 8)

    def test_invalid_dimensions_and_truncated_input_fail(self):
        for args in (('--software-check', '63', '36', '32', '18', '8'),
                     ('--software-check', '64', '36', '32', '18', '1', '--stdin-nv12'),
                     ('/dev/dri/renderD999999', '64', '36', '32', '18', '1')):
            self.assertNotEqual(self.run_probe(*args).returncode, 0)


if __name__ == '__main__':
    unittest.main()
