"""Actual ARM64 VPP backend API with allocation/operation mocks, never hardware."""
from pathlib import Path
import shutil,subprocess,tempfile,unittest,os
ROOT=Path(__file__).resolve().parents[2]
DRIVER=Path(os.environ.get('SHIELD_VPP_TEST_DRIVER',str(ROOT/'build/vic-research/vpp-20261116/driver-config-query')))
@unittest.skipUnless((DRIVER/'tegra_drv_video.so').exists() and shutil.which('qemu-aarch64') and shutil.which('aarch64-linux-gnu-g++'),'build isolated VPP driver first')
class VppApiTests(unittest.TestCase):
 def test_caps_contract_lifecycle_and_no_gpu_on_rejection(self):
  drm=ROOT/'build/gpu-arm64-sysroot/root/usr';headers=ROOT/'build/decoder-research/sysroot/root/usr/include'
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)
   cmd=['aarch64-linux-gnu-g++','-std=c++17','-O2','-fPIC','-shared','-I'+str(DRIVER/'src'),'-I'+str(ROOT/'debian'),'-I'+str(drm/'include'),'-I'+str(drm/'include/libdrm')]
   cmd+=[str(ROOT/'debian'/x) for x in ('decoder-mock-drm.cpp','decoder-image-mock.cpp','decoder-vpp-mock.cpp')]
   subprocess.run(cmd+['-o',str(p/'mock.so')],check=True,capture_output=True)
   subprocess.run(['aarch64-linux-gnu-g++','-std=c++17','-O2']+(['-DSHIELD_VIC_LONG_BUILD=1'] if os.environ.get('SHIELD_VPP_TEST_LONG_BUILD')=='1' else [])+['-I'+str(headers),str(ROOT/'debian/decoder-vpp-api-check.cpp'),'-ldl','-o',str(p/'check')],check=True,capture_output=True)
   subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(drm/'lib/aarch64-linux-gnu'),'-E','LD_PRELOAD='+str(p/'mock.so'),str(p/'check'),str(DRIVER/'tegra_drv_video.so')],check=True,capture_output=True,timeout=20)
