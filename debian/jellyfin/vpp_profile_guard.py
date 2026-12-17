"""Fail-closed policy for the optional, finite H264 4K-to-1080p experiment."""
import hashlib,json,math,os,subprocess
from fractions import Fraction
from pathlib import Path
FFMPEG_SHA='8c8dec30164a279cbc53e2a25a0ef77fdc4d8df2c6b295ba282f838f885954f1'
def validate_stream(stream):
 expected={'codec_name':'h264','pix_fmt':'yuv420p','width':3840,'height':2160,'field_order':'progressive','sample_aspect_ratio':'1:1','color_space':'bt709','color_transfer':'bt709','color_primaries':'bt709'}
 for name,value in expected.items():
  if stream.get(name)!=value:raise ValueError('Unsupported experimental input: '+name)
 if stream.get('profile') not in ('High','Main','Constrained Baseline'):raise ValueError('Unsupported H264 profile')
 rate=Fraction(stream.get('avg_frame_rate','0'));frames=int(stream.get('nb_frames',0));duration=float(stream.get('duration',0))
 if not 0<rate<=24 or not 0<frames<=6912 or not 0<duration<=288.3 or not math.isfinite(duration):raise ValueError('Input exceeds finite frame/rate/duration test envelope')
 if stream.get('color_range') not in (None,'unknown','tv'):raise ValueError('Colour range conversion not supported')
 if stream.get('side_data_list'):raise ValueError('Unreviewed video side data; HDR/Dolby Vision not supported')
 return {'frames':frames,'duration':duration,'rate':str(rate),'scope':'finite SDR H264 4K to1080p only'}
def validate_hls_output(arguments):
 def option(name):
  if arguments.count(name)!=1:raise ValueError('Required reviewed HLS option: '+name)
  return arguments[arguments.index(name)+1]
 if option('-f')!='hls' or float(option('-hls_time'))!=4 or option('-hls_segment_type')!='mpegts':raise ValueError('Only the reviewed four-second MPEGTS HLS output is supported')
 if not 0<int(option('-maxrate'))<=20000000:raise ValueError('Unsupported HLS bitrate')
 base=Path('/var/cache/jellyfin/transcodes').resolve()
 segment=Path(option('-hls_segment_filename'));playlist=Path(arguments[-1])
 if not segment.is_absolute() or not playlist.is_absolute() or segment.resolve().parent!=base or playlist.resolve().parent!=base or not segment.name.endswith('%d.ts') or playlist.suffix!='.m3u8':raise ValueError('Output must stay inside the bounded transcode directory')
 return base
def check_storage():
 for path,maximum,minimum in [('/var/cache/jellyfin/transcodes',256,64),('/var/log/jellyfin',32,1)]:
  kind=subprocess.check_output(['findmnt','-n','-o','FSTYPE','--target',path],text=True,timeout=5).strip()
  stats=os.statvfs(path)
  if kind!='tmpfs' or stats.f_blocks*stats.f_frsize>maximum*1024*1024 or stats.f_bavail*stats.f_frsize<minimum*1024*1024:raise ValueError('Required bounded RAM storage/headroom missing: '+path)
def check_command(arguments,profile):
 for i,arg in enumerate(arguments[:-1]):
  if arg.startswith(('-c:v','-codec:v')) and arguments[i+1] not in ('libx264','copy'):raise ValueError('This profile does not support hardware encoding')
 modes=[i for i,value in enumerate(arguments) if value=='-hwaccel' or value.startswith('-hwaccel:')]
 if len(modes)>1 or any(arguments[i]!='-hwaccel' for i in modes):raise ValueError('A single unqualified hardware acceleration option is required')
 gpu_options=any('vaapi' in value.lower() for value in arguments)
 if not modes:
  if gpu_options:raise ValueError('GPU filters require explicit reviewed VAAPI decoding')
  return None # Ordinary CPU/remux/query commands retain their arguments.
 index=modes[0]
 if index+1>=len(arguments):raise ValueError('Missing hardware acceleration value')
 mode=arguments[index+1]
 if mode=='none':
  if gpu_options:raise ValueError('GPU filters require explicit reviewed VAAPI decoding')
  return None
 if mode!='vaapi':raise ValueError('Only the reviewed VAAPI decode path is supported')
 if os.uname().release!='7.3.3-shield-vic-test':raise ValueError('Unverified kernel for this experimental profile')
 manifest=json.loads((profile/'manifest.json').read_text())
 for name,expected in manifest['files'].items():
  with (profile/name).open('rb') as source:
   if hashlib.file_digest(source,'sha256').hexdigest()!=expected:raise ValueError('Experimental artifact changed: '+name)
 with Path('/usr/lib/jellyfin-ffmpeg/ffmpeg').open('rb') as source:
  if hashlib.file_digest(source,'sha256').hexdigest()!=FFMPEG_SHA:raise ValueError('FFmpeg changed; revalidate the experimental profile')
 if arguments.count('-i')!=1:raise ValueError('A single local input is required')
 item=arguments[arguments.index('-i')+1]
 if item.startswith('file:'):item=item[5:]
 source=Path(item)
 if not source.is_absolute() or not source.is_file():raise ValueError('A regular local media file is required')
 result=subprocess.run(['/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-select_streams','v:0','-show_streams','-of','json',str(source)],capture_output=True,text=True,timeout=15,check=True)
 streams=json.loads(result.stdout)['streams']
 if len(streams)!=1:raise ValueError('Expected one selected video stream')
 result=validate_stream(streams[0]);validate_hls_output(arguments);check_storage();return result
