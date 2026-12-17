"""Conservative optional profile policy and a non-installing archive."""
import copy,hashlib,importlib.util,json,subprocess,tarfile,tempfile,unittest,contextlib,io,runpy,sys
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('guard',ROOT/'debian/jellyfin/vpp_profile_guard.py');guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
class VppProfileTests(unittest.TestCase):
 def test_sdr_envelope_and_unsupported_inputs(self):
  source={'codec_name':'h264','profile':'High','pix_fmt':'yuv420p','width':3840,'height':2160,'field_order':'progressive','sample_aspect_ratio':'1:1','color_space':'bt709','color_transfer':'bt709','color_primaries':'bt709','color_range':'tv','avg_frame_rate':'24000/1001','nb_frames':'2878','duration':'120.036583'}
  self.assertEqual(guard.validate_stream(source)['frames'],2878)
  for key,value in [('codec_name','hevc'),('pix_fmt','yuv420p10le'),('width',1920),('height',1080),('field_order','tt'),('sample_aspect_ratio','4:3'),('color_transfer','smpte2084'),('color_range','pc'),('avg_frame_rate','60000/1001'),('nb_frames','6913'),('duration','3600'),('duration','nan'),('side_data_list',[{'side_data_type':'DOVI configuration record'}])]:
   bad=copy.deepcopy(source);bad[key]=value
   with self.assertRaises(ValueError,msg=key):guard.validate_stream(bad)
 def test_duplicate_or_implicit_gpu_options_cannot_bypass_admission(self):
  profile=Path('/not-installed')
  for arguments in [
   ['-hwaccel','none','-hwaccel','vaapi'],
   ['-hwaccel:v:0','vaapi'],
   ['-vf','scale_vaapi=w=1920:h=1080'],
   ['-hwaccel','none','-vf','scale_vaapi=w=1920:h=1080'],
  ]:
   with self.assertRaises(ValueError,msg=str(arguments)):guard.check_command(arguments,profile)
  for arguments in [[],['-version'],['-hwaccel','none','-c:v','libx264'],['-c:v','copy']]:
   self.assertIsNone(guard.check_command(arguments,profile))
 def test_private_mount_hardware_harness_requires_explicit_opt_in(self):
  arguments=['test-vpp-profile-ssh.py','--host','unused','--identity','unused','--known-hosts','unused','--archive','unused','--clip','unused','--output','unused']
  errors=io.StringIO()
  with patch.object(sys,'argv',arguments),patch('subprocess.run',side_effect=AssertionError('must not launch SSH')),contextlib.redirect_stderr(errors):
   with self.assertRaises(SystemExit) as raised:runpy.run_path(str(ROOT/'debian/test-vpp-profile-ssh.py'),run_name='__main__')
  self.assertEqual(raised.exception.code,2);self.assertIn('Hardware access requires --run-on-shield',errors.getvalue())
 def test_hls_writes_require_bounded_directory_format_and_bitrate(self):
  valid=['-f','hls','-hls_time','4','-hls_segment_type','mpegts','-maxrate','10625332','-hls_segment_filename','/var/cache/jellyfin/transcodes/test%d.ts','-y','/var/cache/jellyfin/transcodes/test.m3u8']
  self.assertEqual(str(guard.validate_hls_output(valid)),'/var/cache/jellyfin/transcodes')
  for key,value in [('-f','mp4'),('-hls_time','20'),('-hls_segment_type','fmp4'),('-maxrate','99999999'),('-hls_segment_filename','/home/shield/test%d.ts')]:
   bad=list(valid);bad[bad.index(key)+1]=value
   with self.assertRaises(ValueError):guard.validate_hls_output(bad)
  bad=list(valid);bad[-1]='/home/shield/test.m3u8'
  with self.assertRaises(ValueError):guard.validate_hls_output(bad)
 def test_storage_checks_reject_unbounded_disk_and_low_headroom(self):
  values={'/var/cache/jellyfin/transcodes':SimpleNamespace(f_blocks=65536,f_bavail=50000,f_frsize=4096),'/var/log/jellyfin':SimpleNamespace(f_blocks=8192,f_bavail=4096,f_frsize=4096)}
  with patch.object(guard.subprocess,'check_output',return_value='tmpfs\n'),patch.object(guard.os,'statvfs',side_effect=lambda path:values[path]):guard.check_storage()
  with patch.object(guard.subprocess,'check_output',return_value='ext4\n'),patch.object(guard.os,'statvfs',side_effect=lambda path:values[path]):
   with self.assertRaises(ValueError):guard.check_storage()
  values['/var/cache/jellyfin/transcodes'].f_bavail=100
  with patch.object(guard.subprocess,'check_output',return_value='tmpfs\n'),patch.object(guard.os,'statvfs',side_effect=lambda path:values[path]):
   with self.assertRaises(ValueError):guard.check_storage()
 @unittest.skipUnless((ROOT/'build/quiet-vpp-20261117/driver/tegra_drv_video.so').exists(),'verified driver required')
 def test_archive_contains_only_opt_assets_and_integrity_receipt(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
   out=Path(temporary)/'addon'
   subprocess.run(['python3',str(ROOT/'debian/prepare-vpp-addon.py'),'--driver',str(ROOT/'build/quiet-vpp-20261117/driver/tegra_drv_video.so'),'--runtime-root',str(ROOT/'build/vic-research/image/stage'),'--output',str(out)],check=True,capture_output=True)
   archive=out/'shield-vpp-experiment.tar.gz'
   self.assertEqual((out/'SHA256SUMS').read_text().split()[0],hashlib.sha256(archive.read_bytes()).hexdigest())
   with tarfile.open(archive) as tar:
    for item in tar.getmembers():
     self.assertTrue(item.name in ('opt','opt/shield-vpp-lab') or item.name.startswith('opt/shield-vpp-lab/'))
     self.assertTrue(item.isfile() or item.isdir());self.assertEqual((item.uid,item.gid),(0,0))
    manifest=json.load(tar.extractfile('opt/shield-vpp-lab/manifest.json'))
    self.assertFalse(manifest['default_service_changed']);self.assertEqual(manifest['maximum_frames'],6912)
    for name,sha in manifest['files'].items():self.assertEqual(hashlib.sha256(tar.extractfile('opt/shield-vpp-lab/'+name).read()).hexdigest(),sha)
