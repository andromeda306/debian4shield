import hashlib,json,os,shutil,subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class DecoderMappingTests(unittest.TestCase):
    def test_actual_arm64_cpu_mapping_blocks_destroy_and_device_copy(self):
        p=ROOT/'build/decoder-research/vaapi-mapping-guarded'
        if not (p/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Mapping candidate/QEMU not built')
        receipt=json.loads((p/'BUILD.json').read_text())
        for name,path in {'binary':p/'tegra_drv_video.so','mapping_patch':ROOT/'debian/patches/vaapi-tegra/0009-guard-mapped-images.patch','mapping_mock':ROOT/'debian/decoder-mapping-mock.cpp','mapping_api_test':ROOT/'debian/decoder-mapping-api-check.cpp'}.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        result=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),'-E','LD_PRELOAD='+str(p/'test-only-image-mock.so'),str(p/'check-mapping-api'),str(p/'tegra_drv_video.so')],env=os.environ,capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('mapped images retain storage, block device writes',result.stdout)
        self.assertIn('no engine accessed',result.stdout)
