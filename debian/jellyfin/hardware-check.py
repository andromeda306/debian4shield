"""Explicit remote-only bounded Jellyfin lab. No production configuration writes."""
import os,pathlib,subprocess,tempfile,time,json,urllib.request,shutil,sys,base64,shlex,hashlib
request=json.load(sys.stdin)
assert set(request)=={'files','api_client','launcher','session_test','hevc_test'}
assert isinstance(request['hevc_test'],list) and len(request['hevc_test']) in (0,2)
assert set(request['files'])==({'sample.mp4','tegra_drv_video.so'}|{'hevc-main'+str(x['bits'])+'.mp4' for x in request['hevc_test']})
assert isinstance(request['session_test'],bool)
assert os.uname().release=='7.3.3-shield-vic-test'
for guard in ('darcy-thermal-guard','shield-storage-guard.timer'):
 assert subprocess.run(['systemctl','is-active','--quiet',guard]).returncode==0
assert subprocess.run(['systemctl','is-active','--quiet','jellyfin']).returncode!=0
assert shutil.disk_usage('/').free>2400*1024*1024
assert all(isinstance(x,str) and len(x)<44*1024*1024 for x in request['files'].values())
assert all(isinstance(request[k],str) and len(request[k])<32000 for k in ('api_client','launcher'))
p=pathlib.Path(tempfile.mkdtemp(prefix='shield-jellyfin-vpp-',dir='/var/tmp'));unit='shield-jellyfin-vpp-'+p.name.rsplit('-',1)[-1]
try:
 for n in ('data','cache','config','logs','media'):(p/n).mkdir()
 (p/'media/VIC Performance Fixture.mp4').write_bytes(base64.b64decode(request['files']['sample.mp4'],validate=True))
 for fixture in request['hevc_test']:
  assert set(fixture)=={'bits','video_sha256','decoded_sha256','decoded_bytes'} and fixture['bits'] in (8,10)
  bits=fixture['bits'];video=p/('media/HEVC Main'+str(bits)+' Fixture.mp4')
  data=base64.b64decode(request['files']['hevc-main'+str(bits)+'.mp4'],validate=True)
  assert len(data)<=1024*1024 and hashlib.sha256(data).hexdigest()==fixture['video_sha256']
  video.write_bytes(data)
 subprocess.run(['chown','-R','jellyfin:jellyfin',str(p)],check=True);p.chmod(0o755)
 source_probe=json.loads(subprocess.check_output(['runuser','-u','jellyfin','--','/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=codec_name,width,height','-of','json',str(p/'media/VIC Performance Fixture.mp4')],text=True,timeout=20))['streams'][0]
 assert source_probe=={'codec_name':'h264','width':3840,'height':2160},source_probe
 print('LAB_SOURCE='+json.dumps(source_probe),flush=True)
 for fixture in request['hevc_test']:
  bits=fixture['bits'];video=p/('media/HEVC Main'+str(bits)+' Fixture.mp4');pixel='yuv420p' if bits==8 else 'yuv420p10le'
  stream=json.loads(subprocess.check_output(['runuser','-u','jellyfin','--','/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=codec_name,profile,width,height','-of','json',str(video)],text=True,timeout=20))['streams'][0]
  assert stream=={'codec_name':'hevc','profile':'Main' if bits==8 else 'Main 10','width':64,'height':64},stream
  decoded=subprocess.check_output(['runuser','-u','jellyfin','--','/usr/lib/jellyfin-ffmpeg/ffmpeg','-nostdin','-v','error','-hwaccel','none','-i',str(video),'-frames:v','8','-pix_fmt',pixel,'-f','rawvideo','-'],timeout=20)
  assert len(decoded)==fixture['decoded_bytes'] and hashlib.sha256(decoded).hexdigest()==fixture['decoded_sha256']
  print('LAB_HEVC_CPU='+json.dumps({'bits':bits,'frames':8,'sha256':hashlib.sha256(decoded).hexdigest(),'hardware_decode':False}),flush=True)

 cmd=['systemd-run','--collect','--unit='+unit,'--property=PrivateNetwork=yes','--property=NoNewPrivileges=yes','--property=User=jellyfin','--property=SupplementaryGroups=video render','--property=RuntimeMaxSec=300','--property=MemoryMax=1400M','--property=MemorySwapMax=0','--property=TasksMax=256','--property=LimitCORE=0','--property=TimeoutStopSec=30','--property=KillMode=control-group','--property=CPUQuota=350%','/usr/local/libexec/shield-without-thp','/usr/bin/jellyfin','--datadir',str(p/'data'),'--cachedir',str(p/'cache'),'--configdir',str(p/'config'),'--logdir',str(p/'logs'),'--ffmpeg','/usr/lib/jellyfin-ffmpeg/ffmpeg','--nowebclient','--nonetchange']
 (p/'tegra_drv_video.so').write_bytes(base64.b64decode(request['files']['tegra_drv_video.so'],validate=True))
 os.chmod(p/'tegra_drv_video.so',0o644)
 env={'SHIELD_H264_NONIDR_I_TEST':'1','SHIELD_H264_HD_TEST':'1','SHIELD_H264_BENCH_TEST':'1','SHIELD_VIC_SUSTAINED_TEST':'1','SHIELD_NVDEC_STATUS_TRACE':'1','SHIELD_VIC_VPP_TEST':'1','SHIELD_VIC_HALF_TEST':'1','SHIELD_VIC_BILINEAR_TEST':'1','SHIELD_VIC_VPP_FAST_DOWNLOAD':'1','SHIELD_VIC_VPP_TRACE':'1','LD_PRELOAD':'/opt/shield-decoder-test/lib/libva.so.2:/opt/shield-decoder-test/lib/libva-drm.so.2:/opt/shield-decoder-test/lib/libdrm.so.2','LD_LIBRARY_PATH':'/opt/shield-decoder-test/lib:/usr/lib/jellyfin-ffmpeg/lib','LIBVA_DRIVER_NAME':'tegra','LIBVA_DRIVERS_PATH':str(p)}
 env['SHIELD_JELLYFIN_VPP_TEST']='1'
 (p/'ffmpeg-env.json').write_text(json.dumps(env))
 wrapper=p/'ffmpeg'
 wrapper.write_text(request['launcher'])
 wrapper.chmod(0o755)
 for tool in ('ffprobe','vainfo'):
  if pathlib.Path('/usr/lib/jellyfin-ffmpeg/'+tool).exists():(p/tool).symlink_to('/usr/lib/jellyfin-ffmpeg/'+tool)
 cmd[cmd.index('--ffmpeg')+1]=str(wrapper)
 subprocess.run(cmd,check=True)
 pid=subprocess.check_output(['systemctl','show','-p','MainPID','--value',unit],text=True).strip()
 code='''import urllib.request,json
for path in ('/System/Info/Public','/Startup/Configuration','/Startup/User'):
 try:
  r=urllib.request.urlopen('http://127.0.0.1:8096'+path,timeout=3);print(path,r.status,r.read().decode())
 except Exception as e:print(path,type(e).__name__,str(e))
'''
 for i in range(60):
  assert subprocess.run(['systemctl','is-active','--quiet',unit]).returncode==0,'lab exited during startup'
  assert max(int(x.read_text()) for x in pathlib.Path('/sys/class/thermal').glob('thermal_zone*/temp'))<70000
  assert shutil.disk_usage('/').free>2300*1024*1024
  r=subprocess.run(['nsenter','-t',pid,'-n','python3','-c',code],text=True,capture_output=True)
  if '/Startup/Configuration 200' in r.stdout:print(r.stdout);break
  time.sleep(2)
 else:raise RuntimeError('lab not ready')
 print('LAB_READY=true',flush=True)
 setup='HEVC_EXPECTED='+repr(request['hevc_test'])+'\nSESSION_TEST='+repr(request['session_test'])+'\nSERVER_PID='+pid+'\n'+request['api_client'].replace('MEDIA',repr(str(p/'media'))).replace('TRANSCODES',repr(str(p/'cache/transcodes')))
 client=subprocess.Popen(['nsenter','-t',pid,'-n','python3','-u','-c',setup],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 started=time.monotonic()
 try:
  while True:
   try:out,err=client.communicate(timeout=2);break
   except subprocess.TimeoutExpired:
    assert time.monotonic()-started<140,'API deadline'
    assert max(int(x.read_text()) for x in pathlib.Path('/sys/class/thermal').glob('thermal_zone*/temp'))<70000
    assert shutil.disk_usage('/').free>2200*1024*1024
    assert sum(x.stat().st_size for x in p.rglob('*') if x.is_file())<192*1024*1024
 finally:
  if client.poll() is None:client.kill();client.communicate()
 r=subprocess.CompletedProcess(client.args,client.returncode,out,err)
 print(r.stdout,r.stderr,flush=True)
 for logfile in (p/'logs').glob('*'):
  if logfile.is_file():
   print('LAB_LOG='+logfile.name,flush=True);
   assert logfile.stat().st_size<4*1024*1024,'lab log cap'
   contents=logfile.read_text(errors='replace')
   print(contents if logfile.name.startswith('FFmpeg.Transcode') else contents[-24000:],flush=True)
   if logfile.name.startswith('FFmpeg.Transcode'):
    commands=[line for line in contents.splitlines() if line.startswith(str(wrapper)+' ')]
    assert len(commands)==1,'transcode command accounting'
    argv=shlex.split(commands[0]);offset=argv[argv.index('-ss')+1] if '-ss' in argv else '0'
    parts=[float(x) for x in offset.split(':')];seconds=sum(value*60**power for power,value in enumerate(reversed(parts)))
    print('LAB_TRANSCODE='+json.dumps({'seek_seconds':seconds,'adapter':'JELLYFIN_VPP_ADAPTER mode=fast map=read' in contents,'scale_1080':'scale_vaapi=w=1920:h=1080:' in commands[0]}),flush=True)
 assert r.returncode==0,'setup/API failed'

finally:
 subprocess.run(['systemctl','stop',unit],check=False)
 subprocess.run(['journalctl','-u',unit,'--no-pager','-n','70'],check=False)
 shutil.rmtree(p)
 print('LAB_CLEANED=true')
