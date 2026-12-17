"""Exercise rejection paths in the actual ARM64 candidate, allocation-only."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
DRIVER = ROOT/'build/vic-research/scale-20261116/driver/tegra_drv_video.so'


class VicScaleApiTests(unittest.TestCase):
    @unittest.skipUnless(DRIVER.exists() and shutil.which('qemu-aarch64') and
                         shutil.which('aarch64-linux-gnu-g++'), 'build isolated VIC scale driver first')
    def test_actual_arm64_geometry_opt_in_and_mixed_flags_before_gpu_work(self):
        headers=ROOT/'build/decoder-research/sysroot/root/usr/include'
        drm=ROOT/'build/gpu-arm64-sysroot/root/usr'
        source=ROOT/'build/vic-research/scale-20261116/driver/src'
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            subprocess.run(['aarch64-linux-gnu-g++','-std=c++17','-O2','-fPIC','-shared',
                            '-I'+str(source),'-I'+str(drm/'include'),'-I'+str(drm/'include/libdrm'),
                            str(ROOT/'debian/decoder-mock-drm.cpp'),str(ROOT/'debian/decoder-image-mock.cpp'),
                            '-o',str(p/'mock.so')],check=True,capture_output=True)
            subprocess.run(['aarch64-linux-gnu-g++','-std=c++17','-O2','-I'+str(headers),
                            str(ROOT/'debian/decoder-vic-scale-api-check.cpp'),'-ldl',
                            '-o',str(p/'check')],check=True,capture_output=True)
            subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',
                            '-E','LD_LIBRARY_PATH='+str(drm/'lib/aarch64-linux-gnu'),
                            '-E','LD_PRELOAD='+str(p/'mock.so'),str(p/'check'),str(DRIVER)],
                           check=True,capture_output=True,timeout=20)
