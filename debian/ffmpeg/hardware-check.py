#!/usr/bin/env python3
"""Remote-only bounded FFmpeg diagnostic; explicit SSH harness supplies JSON."""
import base64,hashlib,json,os,pathlib,re,resource,subprocess,tempfile,time
P=pathlib.Path
request=json.load(__import__('sys').stdin)
assert set(request)==({'files','stage','pipeline','fast_download','staged_fixture'} if request.get('stage')=='full' else {'files','stage','pipeline','fast_download'}) and request['stage'] in ('encode','benchmark','session','seek','soak','full','quiet')
assert request['pipeline'] in ('bridge','standard')
assert request['stage'] not in ('session','seek','soak','full','quiet') or (request['pipeline']=='standard' and request['fast_download'])
assert isinstance(request['fast_download'],bool)
assert not request['fast_download'] or request['pipeline']=='standard'
clip_name='clip.mp4' if request['stage'] in ('session','seek','soak','full') else 'clip.h264'
FILES=request['files'];assert set(FILES)==({'tegra_drv_video.so'} if request['stage']=='full' else {'tegra_drv_video.so',clip_name} if request['pipeline']=='standard' else {'ffmpeg','tegra_drv_video.so',clip_name})
assert all(isinstance(v,str) and len(v)<48*1024*1024 for v in FILES.values())
assert os.uname().release=='7.3.3-shield-vic-test'
def temps():
 for unit in ('darcy-thermal-guard','shield-storage-guard.timer'):
  assert subprocess.run(['systemctl','is-active','--quiet',unit]).returncode==0
 t=[int(p.read_text()) for p in P('/sys/class/thermal').glob('thermal_zone*/temp')];assert t and max(t)<70000;return t
before=subprocess.check_output(['dmesg','--color=never'],text=True);peak=max(temps())
def limits():
 resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024*1024,32*1024*1024));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
rows=[]
with tempfile.TemporaryDirectory(prefix='ffmpeg-vic-',dir='/tmp') as tmp:
 p=P(tmp)
 for name,data in FILES.items():(p/name).write_bytes(base64.b64decode(data,validate=True))
 clip_path=p/clip_name
 if request['stage']=='full':
  spec=request['staged_fixture'];assert set(spec)=={'path','bytes','sha256'}
  clip_path=P(spec['path'])
  assert clip_path.name=='clip.mp4' and clip_path.parent.parent==P('/tmp') and re.fullmatch('ffmpeg-full-fixture-[A-Za-z0-9_]+',clip_path.parent.name)
  assert not clip_path.is_symlink() and not clip_path.parent.is_symlink() and clip_path.is_file()
  assert clip_path.stat().st_size==spec['bytes'] and 0<spec['bytes']<=160*1024*1024
  with clip_path.open('rb') as source:assert hashlib.file_digest(source,'sha256').hexdigest()==spec['sha256']
 if request['pipeline']=='bridge':(p/'ffmpeg').chmod(0o700)
 ffmpeg='/usr/lib/jellyfin-ffmpeg/ffmpeg' if request['pipeline']=='standard' else str(p/'ffmpeg')
 ffmpeg_sha256=hashlib.sha256(P(ffmpeg).read_bytes()).hexdigest()
 assert os.statvfs('/tmp').f_bavail*os.statvfs('/tmp').f_frsize>64*1024*1024,'tmpfs headroom'
 env=dict(os.environ,SHIELD_VIC_LONG_TEST='1' if request['stage'] in ('session','soak','full') else '0',SHIELD_VIC_VPP_FAST_DOWNLOAD='1' if request['fast_download'] else '0',SHIELD_VIC_VPP_TRACE='1' if request['fast_download'] and request['stage']!='quiet' else '0',SHIELD_VIC_VPP_TEST='1' if request['pipeline']=='standard' else '0',SHIELD_VIC_FFMPEG_TEST='1',SHIELD_H264_NONIDR_I_TEST='1',SHIELD_VIC_HALF_TEST='1',SHIELD_VIC_BILINEAR_TEST='1',SHIELD_VIC_SUSTAINED_TEST='1',SHIELD_NVDEC_STATUS_TRACE='0' if request['stage']=='quiet' else '1',SHIELD_H264_HD_TEST='1',SHIELD_H264_BENCH_TEST='1',LD_PRELOAD='/opt/shield-decoder-test/lib/libva.so.2:/opt/shield-decoder-test/lib/libva-drm.so.2:/opt/shield-decoder-test/lib/libdrm.so.2',LD_LIBRARY_PATH='/opt/shield-decoder-test/lib:/usr/lib/jellyfin-ffmpeg/lib',LIBVA_DRIVER_NAME='tegra',LIBVA_DRIVERS_PATH=str(p))
 cpu_env=dict(os.environ,SHIELD_VIC_VPP_FAST_DOWNLOAD='1' if request['fast_download'] else '0',SHIELD_VIC_VPP_TRACE='1' if request['fast_download'] and request['stage']!='quiet' else '0',SHIELD_VIC_VPP_TEST='1' if request['pipeline']=='standard' else '0',LD_LIBRARY_PATH='/opt/shield-decoder-test/lib:/usr/lib/jellyfin-ffmpeg/lib')
 cpu_env.pop('LD_PRELOAD',None)
 for key in list(cpu_env):
  if key.startswith('SHIELD_'):cpu_env.pop(key)
 def run(cmd,child_env,deadline=90):
  global peak
  start=time.monotonic();ru=resource.getrusage(resource.RUSAGE_CHILDREN)
  child=subprocess.Popen(cmd,env=child_env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,preexec_fn=limits)
  memory=[]
  try:
   while True:
    try:out,err=child.communicate(timeout=2);break
    except subprocess.TimeoutExpired:
     peak=max(peak,max(temps()));assert time.monotonic()-start<deadline,'child deadline'
     status=P('/proc')/str(child.pid)/'status'
     try:status_text=status.read_text()
     except FileNotFoundError:
      if child.poll() is not None:continue
      raise
     rss_match=re.search(r'^VmRSS:\s+(\d+)',status_text,re.M)
     if rss_match is None:
      if child.poll() is not None:continue
      raise RuntimeError('No RSS counter for a running child')
     rss=int(rss_match.group(1))
     available=int(re.search(r'^MemAvailable:\s+(\d+)',P('/proc/meminfo').read_text(),re.M).group(1))
     assert rss<1200*1024 and available>384*1024,'memory headroom'
     memory.append({'seconds':time.monotonic()-start,'rss_kib':rss,'available_kib':available})
   assert child.returncode==0,err[-6000:]
  finally:
   if child.poll() is None:child.kill();child.communicate()
  after=subprocess.check_output(['dmesg','--color=never'],text=True);assert after.startswith(before),'kernel log window lost'
  assert not re.search(r'fault|timeout|timed out|BUG:|WARNING:|resetting|I/O error',after[len(before):],re.I),'new kernel fault'
  now=resource.getrusage(resource.RUSAGE_CHILDREN)
  return out,err,time.monotonic()-start,now.ru_utime+now.ru_stime-ru.ru_utime-ru.ru_stime,memory
 seek_pixels={}
 if request['stage']=='seek':
  for gpu in (False,True):
   target=p/('seek-gpu.nv12' if gpu else 'seek-cpu.nv12')
   cmd=[ffmpeg,'-nostdin','-hide_banner','-v','warning','-xerror','-threads','1' if gpu else '4']
   if gpu:cmd+=['-hwaccel','vaapi','-hwaccel_device','/dev/dri/renderD128','-hwaccel_output_format','vaapi']
   cmd+=['-ss','5','-i',str(clip_path),'-an','-vf','hwdownload,format=nv12' if gpu else 'format=nv12','-frames:v','2','-fps_mode','passthrough','-f','rawvideo',str(target)]
   _,trace,_,_,_=run(cmd,env if gpu else cpu_env,40)
   assert target.stat().st_size==2*3840*2160*3//2,'seek pixel bytes'
   seek_pixels['gpu' if gpu else 'cpu']=hashlib.sha256(target.read_bytes()).hexdigest()
   if gpu:
    decoded=re.findall(r'NVDEC_STATUS correct=(\d+) expected=(\d+) errors=(\d+) status=([0-9a-f]+) slice=([0-9a-f]+)',trace)
    assert len(decoded)>=2 and all(a==b=='32400' and c=='0' and int(d,16)==int(e,16)==0 for a,b,c,d,e in decoded),'seek decode status'
   target.unlink()
  assert seek_pixels['gpu']==seek_pixels['cpu'],'seek CPU/GPU pixels differ'
 count=96 if request['stage'] in ('encode','seek','quiet') else 6912 if request['stage']=='soak' else 2880 if request['stage']=='session' else 480
 source_counts={}
 if request['stage']=='full':
  po,_,_,_,_=run(['/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-count_packets','-select_streams','v:0','-show_entries','stream=codec_name,width,height,nb_frames,nb_read_packets','-of','json',str(clip_path)],cpu_env,30)
  source_counts=json.loads(po)['streams'][0]
  assert source_counts['codec_name']=='h264' and source_counts['width']==3840 and source_counts['height']==2160
  count=int(source_counts['nb_frames']);assert count==int(source_counts['nb_read_packets']) and 1<count<7000
 modes=('hybrid-ultrafast',) if request['stage'] in ('encode','session','seek','soak','full','quiet') else ('gpu-scale-download','hybrid-ultrafast','cpu-ultrafast')
 for mode in modes:
  temps();gpu=mode!='cpu-ultrafast'
  cmd=[ffmpeg,'-nostdin','-hide_banner','-v','warning','-xerror','-threads','1' if gpu else '4','-filter_threads','2']
  if gpu:cmd+=['-hwaccel','vaapi','-hwaccel_device','/dev/dri/renderD128','-hwaccel_output_format','vaapi']
  else:cmd+=['-hwaccel','none']
  if request['stage'] in ('session','soak'):cmd+=['-stream_loop','13' if request['stage']=='soak' else '5']
  if request['stage']=='seek':cmd+=['-ss','5']
  if request['stage'] not in ('session','seek','soak','full'):cmd+=['-framerate','24000/1001']
  cmd+=['-i',str(clip_path),'-an','-vf',('scale_vaapi=w=1920:h=1080:format=nv12:mode=fast,hwdownload,format=nv12' if request['pipeline']=='standard' else 'scale_shield') if gpu else 'scale=1920:1080:flags=area,format=nv12']
  if request['stage']!='full':cmd+=['-frames:v',str(count)]
  cmd+=['-fps_mode','passthrough','-progress','pipe:1','-nostats']
  if mode=='gpu-scale-download':cmd+=['-c:v','wrapped_avframe','-f','null','-']
  else:
   cmd+=['-threads','4','-c:v','libx264','-preset','ultrafast','-crf','23']
   cmd+=['-f','matroska',str(p/'encoded.mkv')] if request['stage'] in ('encode','seek','quiet') else ['-f','null','-']
  out,err,seconds,cpu,memory=run(cmd,env if gpu else cpu_env,270 if request['stage']=='soak' else 150 if request['stage'] in ('session','full') else 90)
  frames=re.findall(r'^frame=(\d+)',out,re.M);assert frames and int(frames[-1])==count,'output frame count'
  statuses=re.findall(r'NVDEC_STATUS correct=(\d+) expected=(\d+) errors=(\d+) status=([0-9a-f]+) slice=([0-9a-f]+)',err)
  if gpu and request['stage']!='quiet':assert len(statuses)>=count and all(int(a)==32400 and int(b)==32400 and int(c)==0 and int(d,16)==0 and int(e,16)==0 for a,b,c,d,e in statuses),'decode status'
  fast_frames=err.count('VPP_FAST_DOWNLOAD width=1920 height=1080 workers=2')
  if request['stage']=='quiet':assert not any(marker in err for marker in ('H264_PROOF','NVDEC_STATUS','VPP_FAST_DOWNLOAD')),'per-frame trace remained enabled'
  if gpu and request['fast_download'] and request['stage']!='quiet':
   assert fast_frames>=count,'fast readback not reached'
   assert err.count('VPP_FAST_DOWNLOAD width=1920 height=1080 workers=2 cpu_image=1')>=count,'CPU-backed image path not reached'
  row={'trace_quiet':request['stage']=='quiet','diagnostic_stderr_bytes':len(err.encode()),'source_counts':source_counts,'unlooped_to_eof':request['stage']=='full','seek_pixels':seek_pixels,'seek_seconds':5 if request['stage']=='seek' else None,'memory_samples':memory,'repeated_input':request['stage'] in ('session','soak'),'fast_download_frames':fast_frames,'mode':mode,'frames':count,'seconds':seconds,'fps':count/seconds,'cpu_seconds':cpu,'validated_decode_submissions':len(statuses),'encoder':'CPU x264 ultrafast CRF23' if mode!='gpu-scale-download' else 'none'}
  if request['stage'] in ('encode','seek','quiet'):
   probe=['/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=codec_name,width,height,nb_read_frames,avg_frame_rate','-of','json',str(p/'encoded.mkv')]
   po,pe,_,_,_=run(probe,None,30);stream=json.loads(po)['streams'][0]
   assert stream['codec_name']=='h264' and stream['width']==1920 and stream['height']==1080 and int(stream['nb_read_frames'])==count,stream
   row['independently_decoded_output']=stream;row['output_bytes']=(p/'encoded.mkv').stat().st_size
   row['output_sha256']=hashlib.sha256((p/'encoded.mkv').read_bytes()).hexdigest()
   if request['pipeline']=='standard':
    decoded,_,_,_,_=run([ffmpeg,'-nostdin','-v','error','-i',str(p/'encoded.mkv'),'-map','0:v:0','-f','framemd5','-'],cpu_env,30)
    hashes='\n'.join(x for x in decoded.splitlines() if x and not x.startswith('#'))
    row['decoded_frame_hashes_sha256']=hashlib.sha256(hashes.encode()).hexdigest()
  rows.append(row);print('FFMPEG_ROW='+json.dumps(row),flush=True)
print('FFMPEG_RESULT='+json.dumps({'status':'PASS','stage':request['stage'],'pipeline':request['pipeline'],'fast_download':request['fast_download'],'runtime_ffmpeg_sha256':ffmpeg_sha256,'rows':rows,'peak_millicelsius':peak,'temporary_directory_removed':not P(tmp).exists(),'scope':'real FFmpeg GPU decode/VIC scale with CPU download and optional software H264 encoding; no NVENC'}),flush=True)
