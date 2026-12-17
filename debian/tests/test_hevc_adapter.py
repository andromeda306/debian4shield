"""Behavior of the optional Jellyfin bridge; no service or hardware access."""
import contextlib,copy,hashlib,importlib.util,io,json,os,runpy,subprocess,sys,tarfile,tempfile,unittest
import xml.etree.ElementTree as ET
import types
from unittest.mock import patch
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('hevc_adapter',ROOT/'debian/jellyfin/hevc_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)
class HevcAdapterTests(unittest.TestCase):
 def stream(self):return dict(codec_name='hevc',profile='Main',pix_fmt='yuv420p',width=3840,height=2160,color_transfer='bt709',field_order='progressive')
 def args(self):return ['-i','file:/srv/media/movie.mp4','-codec:v:0','libx264','-vf','setparams=colorspace=bt709,scale=1920:1080,format=yuv420p','-codec:a:0','aac','-f','hls','/var/cache/jellyfin/transcodes/test.m3u8']
 def test_real_jellyfin_shape_enables_runtime_vic_without_dropping_other_filters(self):
  original=self.args();before=list(original);result=adapter.route(original,self.stream())
  self.assertEqual(original,before);self.assertTrue(result['scale1080'])
  args=result['arguments'];self.assertEqual(args[args.index('-vf')+1],'setparams=colorspace=bt709,format=yuv420p')
  self.assertEqual(args[args.index('-shield_nvdec')+1],'1');self.assertEqual(args[args.index('-shield_scale1080')+1],'1')
  self.assertEqual(args[args.index('-max_pixels')+1],'8388608');self.assertEqual(args[-1],original[-1])
 def test_observed_live_jellyfin_resize_expression_selects_vic(self):
  args=self.args();args[args.index('-vf')+1]='setparams=colorspace=bt709,'+adapter.JELLYFIN_1080P_SCALE+',format=yuv420p'
  result=adapter.route(args,self.stream());self.assertTrue(result['scale1080'])
  self.assertEqual(result['arguments'][result['arguments'].index('-vf')+1],'setparams=colorspace=bt709,format=yuv420p')
  stream=self.stream();stream.update(width=1920,height=1080)
  self.assertFalse(adapter.route(args,stream)['scale1080'])
 def test_direct_play_queries_other_codecs_hdr_and_subtitles_keep_installed_path(self):
  self.assertIsNone(adapter.route(['-version'],self.stream()))
  copy_args=self.args();copy_args[copy_args.index('libx264')]='copy';self.assertIsNone(adapter.route(copy_args,self.stream()))
  for key,value in [('codec_name','h264'),('color_transfer','smpte2084'),('width',4096),('pix_fmt','yuv444p')]:
   stream=self.stream();stream[key]=value;self.assertIsNone(adapter.route(self.args(),stream))
  for vf in ['subtitles=/srv/media/movie.srt','scale=1920:1080,tonemap=tonemap=hable','scale=1920:1080,overlay']:
   args=self.args();args[args.index('-vf')+1]=vf;self.assertIsNone(adapter.route(args,self.stream()))
  args=self.args()+['-hwaccel','vaapi'];self.assertIsNone(adapter.route(args,self.stream()))
 def test_observed_stereo_fdk_aac_job_uses_native_aac_without_losing_gpu(self):
  args=self.args()+['-codec:a:0','libfdk_aac','-ac','2','-ab','256000']
  routed=adapter.route(args,self.stream());self.assertTrue(routed['scale1080']);self.assertIn('aac',routed['arguments']);self.assertNotIn('libfdk_aac',routed['arguments'])
  self.assertIn('libfdk_aac',args)
  for extra in (['-vbr','3'],['-profile:a','aac_he']):self.assertIsNone(adapter.route(args+extra,self.stream()))
  args[args.index('-ac')+1]='4';self.assertIsNone(adapter.route(args,self.stream()))
 def test_aac_lc_surround_preserves_negotiated_channels_and_bitrate(self):
  for channels,bitrate in (('6','384000'),('8','512000')):
   args=self.args()
   args[args.index('aac')]='libfdk_aac'
   args[-1:-1]=['-ac:a:0',channels,'-b:a:0',bitrate,'-profile:a:0','aac_low']
   routed=adapter.route(args,self.stream(),audio_streams=[{'index':1,'codec_name':'eac3'}])
   self.assertTrue(routed['scale1080'])
   result=routed['arguments']
   self.assertEqual(result[result.index('-codec:a:0')+1],'aac')
   self.assertEqual(result[result.index('-ac:a:0')+1],channels)
   self.assertEqual(result[result.index('-b:a:0')+1],bitrate)
   self.assertIn('libfdk_aac',args)
 def test_unsupported_selected_audio_decode_uses_full_ffmpeg(self):
  streams=[{'index':1,'codec_name':'ac3'},{'index':2,'codec_name':'truehd'},
           {'index':3,'codec_name':'dts'}]
  args=self.args()
  args[2:2]=['-map','0:0','-map','0:1']
  self.assertIsNotNone(adapter.route(args,self.stream(),audio_streams=streams))
  for selected in ('0:2','0:3','0:a:1'):
   args[args.index('0:1')]=selected
   self.assertIsNone(adapter.route(args,self.stream(),audio_streams=streams))
   args[args.index(selected)]='0:1'
  args[args.index('0:1')]='0:2'
  args[args.index('aac')]='copy'
  self.assertIsNotNone(adapter.route(args,self.stream(),audio_streams=streams))
 def test_main10_keeps_precision_and_software_scale(self):
  stream=self.stream();stream.update(profile='Main 10',pix_fmt='yuv420p10le')
  result=adapter.route(self.args(),stream);self.assertFalse(result['scale1080'])
  self.assertEqual(result['arguments'][result['arguments'].index('-vf')+1],self.args()[self.args().index('-vf')+1])
 def test_main10_vic_requires_capability_and_explicit_eight_bit_sdr_output(self):
  stream=self.stream();stream.update(profile='Main 10',pix_fmt='yuv420p10le')
  result=adapter.route(self.args(),stream,main10_vic=True)
  self.assertTrue(result['scale1080']);self.assertEqual(result['profile'],'Main10 VIC1080p SDR')
  args=self.args();args[args.index('-vf')+1]='scale=1920:1080,format=yuv420p10le'
  self.assertFalse(adapter.route(args,stream,main10_vic=True)['scale1080'])
  stream['color_transfer']='smpte2084';self.assertIsNone(adapter.route(self.args(),stream,main10_vic=True))
 def test_hdr10_requires_the_reviewed_source_profile_and_tone_map(self):
  stream=dict(self.stream(),profile='Main 10',pix_fmt='yuv420p10le',color_transfer='smpte2084',
              color_range='tv',color_primaries='bt2020',color_space='bt2020nc',
              avg_frame_rate='24000/1001',r_frame_rate='24000/1001',
              side_data_list=[{'side_data_type':'Mastering display metadata'}])
  args=self.args()
  args[args.index('-vf')+1]=','.join((adapter.HDR10_TAGS,adapter.JELLYFIN_1080P_SCALE,
                                    adapter.HDR10_TONEMAP))
  self.assertIsNone(adapter.route(args,stream,main10_vic=True))
  self.assertIsNone(adapter.route(args,stream,hdr10=True))
  choice=adapter.route(args,stream,main10_vic=True,hdr10=True)
  self.assertEqual(choice['scale_mode'],'2')
  expected=adapter.HDR10_TONEMAP+':range=limited:apply_dovi=0'
  self.assertEqual(choice['preflight_filter'],expected)
  self.assertEqual(choice['arguments'][choice['arguments'].index('-vf')+1],expected)
  self.assertEqual(choice['arguments'][choice['arguments'].index('-shield_scale1080')+1],'2')
  self.assertIsNotNone(adapter.route(args,dict(stream,avg_frame_rate='12000/499',r_frame_rate='24/1'),
                                     main10_vic=True,hdr10=True))
  for change in ({'avg_frame_rate':'30/1'}, {'r_frame_rate':'0/0'}, {'color_range':'pc'},
                 {'color_transfer':'arib-std-b67'}, {'width':1920},
                 {'side_data_list':[{'side_data_type':'DOVI configuration record'}]}):
   self.assertIsNone(adapter.route(args,dict(stream,**change),main10_vic=True,hdr10=True))
  original=args[args.index('-vf')+1]
  for chain in (original+',subtitles=film.srt', original.replace('hable','bt2390'),
                original+':range=pc', 'scale=1280:720,'+adapter.HDR10_TONEMAP):
   args[args.index('-vf')+1]=chain
   self.assertIsNone(adapter.route(args,stream,main10_vic=True,hdr10=True))
 def test_escaped_expressions_and_audio_are_preserved(self):
  args=self.args();chain=r"setparams=colorspace=bt709,scale=trunc(min(1920\,iw)/2)*2:trunc(ow/a/2)*2,format=yuv420p"
  args[args.index('-vf')+1]=chain;args+=['-af','volume=2,aresample=async=1']
  result=adapter.route(args,self.stream());self.assertIsNotNone(result);self.assertFalse(result['scale1080'])
  self.assertEqual(result['arguments'][result['arguments'].index('-vf')+1],chain)
  self.assertEqual(result['arguments'][-2:],['-af','volume=2,aresample=async=1'])
 def test_installer_and_runtime_harness_require_explicit_device_flags(self):
  for script,keys,flag in [('benchmark-hevc-ssh.py',('host','identity','known-hosts','input','output'),'--run-on-shield'),('backup-jellyfin-ssh.py',('host','identity','known-hosts','output'),'--backup-live'),('install-hevc-runtime-ssh.py',('host','identity','known-hosts','archive','output'),'--install-on-shield'),('run-hevc-runtime-ssh.py',('host','identity','known-hosts','build','input','reference','output'),'--run-on-shield')]:
   args=[script]
   for key in keys:args+=['--'+key,'unused']
   if script.startswith('run-'):args+=['--frames','1','--format','yuv420p']
   with patch.object(sys,'argv',args),patch('subprocess.run',side_effect=AssertionError('No implicit SSH')),contextlib.redirect_stderr(io.StringIO()) as errors:
    with self.assertRaises(SystemExit) as raised:runpy.run_path(str(ROOT/'debian'/script),run_name='__main__')
   self.assertEqual(raised.exception.code,2);self.assertIn(flag,errors.getvalue())
 def test_offline_staging_selects_only_requested_adapter_and_refuses_custom_defaults(self):
  archive=ROOT/'build/hevc-runtime-20261117/addon-final/shield-hevc-runtime.tar.gz'
  if not archive.exists():self.skipTest('Optional package unavailable')
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
   root=Path(temporary)/'root';(root/'etc/default').mkdir(parents=True);(root/'etc/debian_version').write_text('13')
   (root/'etc/jellyfin').mkdir();(root/'etc/jellyfin/encoding.xml').write_text('<EncodingOptions><Unrelated>preserved</Unrelated><HardwareAccelerationType>vaapi</HardwareAccelerationType></EncodingOptions>')
   (root/'etc/modprobe.d').mkdir();(root/'etc/modprobe.d/91-shield-decoder-manual.conf').write_text('blacklist tegra_drm\ninstall tegra_drm /bin/false\n')
   defaults=root/'etc/default/jellyfin';defaults.write_text('JELLYFIN_FFMPEG_OPT="--ffmpeg=/usr/lib/jellyfin-ffmpeg/ffmpeg"\n')
   run=subprocess.run(['python3',str(ROOT/'debian/stage-hevc-runtime.py'),'--root',str(root),'--archive',str(archive),'--select-jellyfin'],capture_output=True,text=True)
   self.assertEqual(run.returncode,0,run.stderr);self.assertTrue((root/'opt/shield-hevc/bin/ffmpeg').is_file());self.assertIn('--ffmpeg=/opt/shield-hevc/bin/ffmpeg',defaults.read_text())
   self.assertIn('tegra_drm',(root/'etc/modules-load.d/shield-hevc.conf').read_text());self.assertFalse((root/'etc/modprobe.d/91-shield-decoder-manual.conf').exists())
   encoding=ET.parse(root/'etc/jellyfin/encoding.xml').getroot()
   self.assertEqual(encoding.findtext('Unrelated'),'preserved');self.assertEqual(encoding.findtext('HardwareAccelerationType'),'none');self.assertEqual(encoding.findtext('EncoderPreset'),'ultrafast');self.assertEqual(encoding.findtext('EncodingThreadCount'),'4');self.assertEqual(encoding.findtext('TranscodingTempPath'),'/var/cache/jellyfin/transcodes')
   self.assertEqual((root/'etc/jellyfin/encoding.xml').stat().st_mode&0o777,0o640)
   other=Path(temporary)/'custom';(other/'etc/default').mkdir(parents=True);(other/'etc/debian_version').write_text('13');(other/'etc/default/jellyfin').write_text('JELLYFIN_FFMPEG_OPT="--ffmpeg=/custom/ffmpeg"\n')
   run=subprocess.run(['python3',str(ROOT/'debian/stage-hevc-runtime.py'),'--root',str(other),'--archive',str(archive),'--select-jellyfin'],capture_output=True,text=True)
   self.assertNotEqual(run.returncode,0);self.assertFalse((other/'opt/shield-hevc').exists());self.assertIn('/custom/ffmpeg',(other/'etc/default/jellyfin').read_text())
 def test_unknown_decoder_guard_refuses_before_staging(self):
  archive=ROOT/'build/hevc-delivery-20261117/addon-cached-uv/shield-hevc-runtime.tar.gz'
  if not archive.exists():self.skipTest('Optional package unavailable')
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
   root=Path(temporary);(root/'etc/default').mkdir(parents=True);(root/'etc/jellyfin').mkdir();(root/'etc/modprobe.d').mkdir()
   (root/'etc/debian_version').write_text('13');(root/'etc/default/jellyfin').write_text('JELLYFIN_FFMPEG_OPT="--ffmpeg=/usr/lib/jellyfin-ffmpeg/ffmpeg"\n')
   guard=root/'etc/modprobe.d/91-shield-decoder-manual.conf';guard.write_text('custom administrator policy\n')
   result=subprocess.run(['python3',str(ROOT/'debian/stage-hevc-runtime.py'),'--root',str(root),'--archive',str(archive),'--select-jellyfin'],capture_output=True,text=True)
   self.assertNotEqual(result.returncode,0);self.assertIn('unrecognized custom decoder guard',result.stderr)
   self.assertEqual(guard.read_text(),'custom administrator policy\n');self.assertFalse((root/'opt/shield-hevc').exists())
 def test_launcher_admits_the_requested_input_seek_and_falls_back_before_exec(self):
  class Executed(Exception):pass
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
   base=Path(temporary);(base/'bin').mkdir();(base/'manifest.json').write_text('{"files":{}}')
   launcher=base/'bin/ffmpeg';launcher.write_text((ROOT/'debian/jellyfin/hevc_launcher.py').read_text());source=base/'input.mp4';source.write_bytes(b'not decoded by this mock')
   args=['-ss','4.004']+self.args();args[args.index('-i')+1]=str(source)
   for admitted in (True,False):
    calls=[];executions=[]
    def run(command,**kwargs):
     calls.append(command)
     if command[0]==adapter.FULL_FFPROBE:return types.SimpleNamespace(stdout=json.dumps({'streams':[dict(self.stream(),codec_type='video')]}))
     return types.SimpleNamespace(returncode=0 if admitted else 1,stderr=b'Shield HEVC NVDEC active:' if admitted else b'unsupported seek')
    def execute(*args):executions.append(args);raise Executed()
    with patch.dict(sys.modules,{'hevc_adapter':adapter}),patch.object(sys,'argv',[str(launcher)]+args),patch('os.uname',return_value=types.SimpleNamespace(release='7.3.3-shield-vic-test')),patch('subprocess.run',side_effect=run),patch('os.execve',side_effect=execute),patch('os.execv',side_effect=execute),contextlib.redirect_stderr(io.StringIO()):
     with self.assertRaises(Executed):runpy.run_path(str(launcher),run_name='__main__')
    self.assertIn('-shield_scale1080',calls[1]);self.assertEqual(calls[1][calls[1].index('-ss')+1],'4.004');self.assertLess(calls[1].index('-ss'),calls[1].index('-i'))
    self.assertEqual(executions[0][0],str(base/'bin/ffmpeg-hevc') if admitted else adapter.FULL_FFMPEG)
 def test_live_api_client_requires_explicit_flag_before_reading_auth(self):
  with patch.object(sys,'argv',['hevc-api-client.py']),patch('builtins.input',side_effect=AssertionError('No implicit prompt')):
   with self.assertRaisesRegex(SystemExit,'requires --run-live-test'):runpy.run_path(str(ROOT/'debian/jellyfin/hevc-api-client.py'),run_name='__main__')
 def test_package_is_only_optional_opt_assets_with_hashes(self):
  candidate=os.environ.get('SHIELD_HEVC_TEST_BUILD')
  base=Path(candidate).resolve(strict=True) if candidate else ROOT/'build/hevc-current-product'
  if not candidate and not (base/'BUILD.json').exists():self.skipTest('Stream-driven build unavailable')
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
   out=Path(temporary)/'addon'
   packaged=subprocess.run(['python3',str(ROOT/'debian/prepare-hevc-runtime-addon.py'),
                            '--build',str(base),'--output',str(out)],capture_output=True,text=True)
   self.assertEqual(packaged.returncode,0,packaged.stderr)
   archive=out/'shield-hevc-runtime.tar.gz';self.assertEqual((out/'SHA256SUMS').read_text().split()[0],hashlib.sha256(archive.read_bytes()).hexdigest())
   with tarfile.open(archive) as tar:
    for entry in tar.getmembers():
     self.assertTrue(entry.name in ('opt','opt/shield-hevc') or entry.name.startswith('opt/shield-hevc/'))
     self.assertTrue(entry.isfile() or entry.isdir());self.assertEqual((entry.uid,entry.gid),(0,0))
    manifest=json.load(tar.extractfile('opt/shield-hevc/manifest.json'));self.assertFalse(manifest['default_service_changed']);self.assertFalse(manifest['identities_included'])
    for name,sha in manifest['files'].items():self.assertEqual(hashlib.sha256(tar.extractfile('opt/shield-hevc/'+name).read()).hexdigest(),sha)
