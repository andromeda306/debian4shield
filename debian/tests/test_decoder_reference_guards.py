import hashlib,json,os,shutil,subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class DecoderReferenceTests(unittest.TestCase):
    def test_actual_arm64_reference_preflight_without_engine_access(self):
        p=ROOT/'build/decoder-research/vaapi-reference-guarded'
        if not (p/'BUILD.json').exists() or not shutil.which('qemu-aarch64'):
            self.skipTest('Reference candidate/QEMU not built')
        receipt=json.loads((p/'BUILD.json').read_text())
        for name,path in {'binary':p/'tegra_drv_video.so','reference_patch':ROOT/'debian/patches/vaapi-tegra/0013-validate-picture-references.patch','reference_api_test':ROOT/'debian/decoder-reference-api-check.cpp'}.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        run=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),'-E','LD_PRELOAD='+str(p/'test-only-image-mock.so'),str(p/'check-reference-api'),str(p/'tegra_drv_video.so')],env=os.environ,capture_output=True,text=True,timeout=20)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn('H264 array-count preflight; no codec engine opened',run.stdout)
