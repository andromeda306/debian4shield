"""Finite diagnostic limits require both a separate build and exact opt-in flags."""
import os,shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
@unittest.skipUnless(shutil.which('c++'),'C++ compiler required')
class VicSessionTests(unittest.TestCase):
 def test_default_build_cannot_be_unlocked_and_long_build_requires_every_flag(self):
  source='#include "decoder-vic-session.h"\n#include <cstdio>\nint main(){std::printf("%u %u",shield_vpp_frame_limit(),shield_nvdec_sustained_limit());}'
  flags=['SHIELD_VIC_LONG_TEST','SHIELD_VIC_SUSTAINED_TEST','SHIELD_H264_BENCH_TEST','SHIELD_VIC_HALF_TEST','SHIELD_VIC_VPP_TEST','SHIELD_VIC_BILINEAR_TEST']
  environment={k:v for k,v in os.environ.items() if not k.startswith('SHIELD_')}
  enabled=dict(environment,**dict.fromkeys(flags,'1'))
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);(p/'check.cpp').write_text(source)
   for long_build in (False,True):
    subprocess.run(['c++','-std=c++17','-I'+str(ROOT/'debian')]+(['-DSHIELD_VIC_LONG_BUILD=1'] if long_build else [])+[str(p/'check.cpp'),'-o',str(p/'check')],check=True,capture_output=True)
    def check(env,expected):self.assertEqual(subprocess.check_output([str(p/'check')],env=env,text=True),expected)
    check(environment,'2304 2400');check(enabled,'7168 7200' if long_build else '2304 2400')
    for key in flags:
     missing=dict(enabled);missing.pop(key);check(missing,'2304 2400')
     malformed=dict(enabled);malformed[key]='true';check(malformed,'2304 2400')
