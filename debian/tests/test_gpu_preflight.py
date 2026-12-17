import importlib.util
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / 'gpu-preflight.py'
spec = importlib.util.spec_from_file_location('gpu_preflight', MODULE)
gpu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gpu)
addon_spec = importlib.util.spec_from_file_location('gpu_addon', MODULE.with_name('make-gpu-firmware-addon.py'))
addon = importlib.util.module_from_spec(addon_spec)
addon_spec.loader.exec_module(addon)


class GpuPreflightTests(unittest.TestCase):
    def test_disabled_gpu_and_missing_firmware(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            node = root / 'proc/device-tree/gpu@57000000'
            node.mkdir(parents=True)
            (node / 'status').write_bytes(b'disabled\0')
            (node / 'clock-names').write_bytes(b'gpu\0pwr\0ref\0fuse\0')
            (root / 'proc/cmdline').write_text('module_blacklist=nouveau,tegra_drm')
            result = gpu.inspect(root)
            self.assertFalse(result['gpu_dt_enabled'])
            self.assertTrue(result['nouveau_kernel_blacklisted'])
            self.assertTrue(result['fuse_clock_described'])
            self.assertIn('acr/bl.bin', result['missing_gm20b_firmware'])
            self.assertFalse(result['basic_prerequisites_present'])

    def test_missing_node_is_not_enabled(self):
        with tempfile.TemporaryDirectory() as directory:
            result = gpu.inspect(Path(directory))
            self.assertFalse(result['gpu_dt_enabled'])
            self.assertFalse(result['hardware_acceleration_verified'])

    def test_addon_dereferences_authenticated_sibling_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            firmware = cache / 'package/usr/lib/firmware/nvidia/gm20b'
            firmware.mkdir(parents=True)
            sibling = firmware.parent / 'gm200'
            sibling.mkdir()
            (sibling / 'shared.bin').write_bytes(b'verified blob')
            files = {}
            for index in range(15):
                name = f'{index}.bin'
                (firmware / name).symlink_to('../gm200/shared.bin')
                files[name] = hashlib.sha256(b'verified blob').hexdigest()
            license_file = cache / 'package/usr/share/doc/firmware-nvidia-graphics/copyright'
            license_file.parent.mkdir(parents=True)
            license_file.write_text('fixture license')
            (cache / 'MANIFEST.json').write_text(json.dumps({
                'firmware_root': str(firmware), 'files': files}))
            addon.build(cache, cache / 'valid.tar.gz')
            (sibling / 'shared.bin').write_bytes(b'corrupted blob')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                addon.build(cache, cache / 'invalid.tar.gz')
            self.assertFalse((cache / 'invalid.tar.gz').exists())
