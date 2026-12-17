"""Isolated probe plan/opt-in checks only; no implicit hardware access."""
import contextlib,io,json,os,runpy,shutil,subprocess,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
class VicBytePlanesTests(unittest.TestCase):
 def test_arm_describe_has_bounded_plane_views_and_does_not_run_without_flag(self):
  base=ROOT/'build/main10-performance-20261117/vic-probe-final'
  if not (base/'BUILD.json').exists():base=ROOT/'build/main10-performance-20261117/vic-probe-v2'
  if not (base/'BUILD.json').exists() or not shutil.which('qemu-aarch64'):self.skipTest('Isolated format probe unavailable')
  prefix=['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),str(base/'vic-plane-probe')]
  self.assertEqual(subprocess.run(prefix,capture_output=True).returncode,64)
  self.assertEqual(subprocess.run(prefix+['--describe','--half'],capture_output=True).returncode,64)
  for flags in ([],['--uv'],['--four-k','--half'],['--four-k','--half','--uv']):
   run=subprocess.run(prefix+['--describe']+flags,check=True,capture_output=True,text=True);r=json.loads(run.stdout)
   self.assertLess(r['input_offset'],r['input_bytes']);self.assertEqual(r['input_offset']%256,0);self.assertLess(r['input_bytes'],32*1024**2)
   if '--half' in flags:self.assertEqual(r['width']//2,r['out_width']);self.assertEqual(r['height']//2,r['out_height'])
 def test_no_implicit_ssh(self):
  argv=['run-vic-plane-probe-ssh.py']
  for key in ('host','identity','known-hosts','build','output'):argv+=['--'+key,'unused']
  with patch.object(sys,'argv',argv),patch('subprocess.run',side_effect=AssertionError('No implicit hardware access')),contextlib.redirect_stderr(io.StringIO()):
   with self.assertRaises(SystemExit) as raised:runpy.run_path(str(ROOT/'debian/run-vic-plane-probe-ssh.py'),run_name='__main__')
  self.assertEqual(raised.exception.code,2)
