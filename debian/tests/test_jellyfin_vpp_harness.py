"""The hardware harness must reject an unapproved run before invoking SSH."""
import contextlib,io,runpy,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
class JellyfinVppHarnessTests(unittest.TestCase):
 def test_no_hardware_without_explicit_opt_in(self):
  arguments=['test-jellyfin-vpp-ssh.py','--host','unused','--identity','unused','--known-hosts','unused','--driver','unused','--clip','unused','--output','unused']
  errors=io.StringIO()
  with patch.object(sys,'argv',arguments),patch('subprocess.run',side_effect=AssertionError('must not launch a process')),contextlib.redirect_stderr(errors):
   with self.assertRaises(SystemExit) as raised:runpy.run_path(str(ROOT/'debian/test-jellyfin-vpp-ssh.py'),run_name='__main__')
  self.assertEqual(raised.exception.code,2)
  self.assertIn('Hardware access requires --run-on-shield',errors.getvalue())

 def test_adapter_only_accepts_reviewed_chain_and_preserves_other_arguments(self):
  module=runpy.run_path(str(ROOT/'debian/jellyfin/vpp-launcher.py'))
  adapt=module['adapt'];chain=module['EXPECTED']
  original=['-i','file with spaces.mp4','-vf',chain,'-c:v','libx264']
  output,changed=adapt(original)
  self.assertTrue(changed);self.assertEqual(original[3],chain)
  self.assertEqual(output[:3],original[:3]);self.assertEqual(output[4:],original[4:])
  self.assertIn(':mode=fast',output[3]);self.assertIn('hwmap=mode=read',output[3])
  with self.assertRaises(ValueError):adapt(['-vf',chain.replace('w=1920','w=1280')])
  with self.assertRaises(ValueError):adapt(['-vf',chain+',hflip'])
  self.assertEqual(adapt(['-version']),(['-version'],False))

 def test_indexed_item_is_not_ready_until_video_stream_metadata_exists(self):
  ready=runpy.run_path(str(ROOT/'debian/jellyfin/metadata_ready.py'))['lab_video_ready']
  self.assertFalse(ready({'MediaSources':[{'MediaStreams':[]}]}))
  self.assertFalse(ready({'MediaStreams':[{'Type':'Video','Codec':'hevc','Width':3840,'Height':2160}]}))
  self.assertFalse(ready({'MediaStreams':[{'Type':'Video','Codec':'h264','Width':1920,'Height':1080}]}))
  video={'Type':'Video','Codec':'h264','Width':3840,'Height':2160}
  self.assertTrue(ready({'MediaStreams':[video]}))
  self.assertTrue(ready({'MediaSources':[{'MediaStreams':[video]}]}))
