"""Host-only fixture/profile and ABI evidence; no DRM/device access."""
import json,shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
@unittest.skipUnless(shutil.which('qemu-aarch64') and shutil.which('aarch64-linux-gnu-g++'),'ARM64 toolchain required')
class HevcPreparationTests(unittest.TestCase):
 def test_pinned_header_has_identical_host_arm_layout_and_legacy_offsets(self):
  header=ROOT/'build/hevc-20261116/source/nvdec_drv.h'
  if not header.exists():self.skipTest('Pinned public NVIDIA header unavailable')
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
   out=Path(tmp)/'layout'
   subprocess.run(['python3',str(ROOT/'debian/check-hevc-layout.py'),'--header',str(header),'--output',str(out)],check=True,capture_output=True)
   r=json.loads((out/'LAYOUT.json').read_text());self.assertFalse(r['firmware_jobs_executed'])
   self.assertEqual(r['results']['native'],r['results']['arm64']);self.assertEqual(r['results']['native']['hevc']['unversioned_prefix'],220)
   self.assertEqual(r['results']['native']['h264'],r['results']['legacy']['h264'])
 def test_synthetic_main_and_main10_have_separate_cpu_references(self):
  stage=ROOT/'build/vic-research/image/stage'
  if not (stage/'usr/lib/jellyfin-ffmpeg/ffmpeg').exists():self.skipTest('Reviewed ARM64 FFmpeg sysroot unavailable')
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
   out=Path(tmp)/'fixtures'
   subprocess.run(['python3',str(ROOT/'debian/prepare-hevc-fixtures.py'),'--sysroot',str(stage),str(out)],check=True,capture_output=True,timeout=120)
   r=json.loads((out/'FIXTURES.json').read_text());self.assertEqual(r['status'],'PASS_CPU_FIXTURES_ONLY')
   self.assertEqual([x['stream']['profile'] for x in r['rows']],['Main','Main 10'])
   self.assertTrue(r['rows'][1]['ten_bit_low_bits_exercised'])
   self.assertEqual([x['decoded_bytes'] for x in r['rows']],[49152,98304])
