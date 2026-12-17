"""CPU fixture/reference gates only; no implicit device access."""
import array,contextlib,importlib.util,io,runpy,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('hdr_reference',ROOT/'debian/probe-hdr-cpu-ssh.py');hdr=importlib.util.module_from_spec(spec);spec.loader.exec_module(hdr)
class HdrReferenceTests(unittest.TestCase):
 def test_pq_fixture_has_known_luminance_endpoints_neutral_chroma_and_little_endian_samples(self):
  data,codes,nits=hdr.fixture();self.assertEqual(len(data),110592)
  self.assertEqual(codes,[64,195,327,509,723,940]);self.assertEqual(nits,[0,1,10,100,1000,10000])
  self.assertEqual(data[:2],b'\x40\x00');self.assertEqual(data[191*2:192*2],b'\xac\x03')
  self.assertEqual(data[192*192*2:],b'\x00\x02'*(192*192//2))
 def test_requires_explicit_hardware_access_before_reading_keys_or_ssh(self):
  args=['probe-hdr-cpu-ssh.py']
  for name in ('host','identity','known-hosts','output'):args+=['--'+name,'unused']
  with patch.object(sys,'argv',args),patch('subprocess.run',side_effect=AssertionError('No implicit SSH')),contextlib.redirect_stderr(io.StringIO()):
   with self.assertRaises(SystemExit) as raised:runpy.run_path(str(ROOT/'debian/probe-hdr-cpu-ssh.py'),run_name='__main__')
  self.assertEqual(raised.exception.code,2)
