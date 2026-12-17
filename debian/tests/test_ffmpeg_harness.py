"""Opt-in and fixture-format barriers execute before any SSH process."""
import contextlib,io,runpy,sys,tempfile,unittest,subprocess,json
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
class FfmpegHarnessTests(unittest.TestCase):
 def test_raw_loop_input_is_rejected_before_hardware_access(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
   p=Path(temporary)
   for name in ('driver','raw','identity','known_hosts'):(p/name).write_bytes(b'not-mp4!')
   argv=['test-ffmpeg-vic-ssh.py','--host','unused','--identity',str(p/'identity'),'--known-hosts',str(p/'known_hosts'),'--driver',str(p/'driver'),'--clip',str(p/'raw'),'--output',str(p/'output'),'--pipeline','standard','--fast-download','--run-on-shield']
   for stage in ('session','seek','soak','full'):
    errors=io.StringIO()
    with patch.object(sys,'argv',argv+['--stage',stage]),patch('subprocess.run',side_effect=AssertionError('must not launch a process')),contextlib.redirect_stderr(errors):
     with self.assertRaises(SystemExit) as raised:runpy.run_path(str(ROOT/'debian/test-ffmpeg-vic-ssh.py'),run_name='__main__')
    self.assertEqual(raised.exception.code,2);self.assertIn('require an MP4 fixture',errors.getvalue())

 def test_staged_full_fixture_is_removed_when_remote_test_fails(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
   p=Path(temporary)
   for name in ('driver','identity','known_hosts'):(p/name).write_bytes(b'test')
   (p/'clip.mp4').write_bytes(b'\x00\x00\x00\x18ftyp')
   argv=['test-ffmpeg-vic-ssh.py','--host','unused','--identity',str(p/'identity'),'--known-hosts',str(p/'known_hosts'),'--driver',str(p/'driver'),'--clip',str(p/'clip.mp4'),'--output',str(p/'output'),'--pipeline','standard','--fast-download','--run-on-shield','--stage','full']
   calls=[]
   def fake_run(args,**kwargs):
    calls.append(args)
    if args[0]=='scp' or args[-1].startswith('rm -f -- '):return subprocess.CompletedProcess(args,0,'','')
    payload=json.loads(kwargs['input']);self.assertEqual(set(payload['files']),{'tegra_drv_video.so'})
    self.assertEqual(payload['staged_fixture']['bytes'],8)
    return subprocess.CompletedProcess(args,1,'failed child','')
   with patch.object(sys,'argv',argv),patch('subprocess.check_output',return_value='/tmp/ffmpeg-full-fixture-test\n'),patch('subprocess.run',side_effect=fake_run):
    with self.assertRaisesRegex(RuntimeError,'Hardware test failed'):runpy.run_path(str(ROOT/'debian/test-ffmpeg-vic-ssh.py'),run_name='__main__')
   self.assertEqual(calls[0][0],'scp');self.assertTrue(calls[-1][-1].startswith('rm -f -- /tmp/ffmpeg-full-fixture-test/clip.mp4'))
   self.assertTrue((p/'output/fixture-cleanup.log').read_text().startswith('0\n'))
