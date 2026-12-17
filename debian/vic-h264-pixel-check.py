#!/usr/bin/env python3
"""Remote opt-in streamed CPU/NVDEC pixel check; called explicitly by the SSH harness."""
import base64,hashlib,json,os,pathlib,re,resource,selectors,subprocess,tempfile,time
import sys
FILES=json.load(sys.stdin)
assert set(FILES)=={'clip.h264','tegra_drv_video.so'}
assert len(FILES['clip.h264'])<48*1024*1024 and len(FILES['tegra_drv_video.so'])<8*1024*1024
P=pathlib.Path
assert os.uname().release=='7.3.3-shield-vic-test'
assert P('/dev/dri/renderD128').exists(),'activate reviewed diagnostic DRM first'
assert subprocess.run(['systemctl','is-active','--quiet','shield-storage-guard.timer']).returncode==0
def temperatures():
 assert subprocess.run(['systemctl','is-active','--quiet','darcy-thermal-guard']).returncode==0
 t=[int(p.read_text()) for p in P('/sys/class/thermal').glob('thermal_zone*/temp')];assert max(t)<70000;return t
before=subprocess.check_output(['dmesg','--color=never'],text=True);rows=[]
with tempfile.TemporaryDirectory(prefix='vic-nonidr-pixels-',dir='/tmp') as tmp:
 p=P(tmp)
 for name,data in FILES.items():(p/name).write_bytes(base64.b64decode(data,validate=True))
 env=dict(os.environ,SHIELD_H264_NONIDR_I_TEST='1',SHIELD_VIC_SUSTAINED_TEST='1',SHIELD_VIC_HALF_TEST='1',SHIELD_NVDEC_STATUS_TRACE='1',SHIELD_H264_HD_TEST='1',SHIELD_H264_BENCH_TEST='1',LD_PRELOAD='/opt/shield-decoder-test/lib/libva.so.2:/opt/shield-decoder-test/lib/libva-drm.so.2:/opt/shield-decoder-test/lib/libdrm.so.2',LD_LIBRARY_PATH='/opt/shield-decoder-test/lib:/usr/lib/jellyfin-ffmpeg/lib',LIBVA_DRIVER_NAME='tegra',LIBVA_DRIVERS_PATH=str(p))
 def limits():resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024*1024,2*1024*1024));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 for mode in ('cpu','gpu'):
  temperatures();cmd=['/usr/lib/jellyfin-ffmpeg/ffmpeg','-nostdin','-hide_banner','-v','error','-xerror','-threads','4' if mode=='cpu' else '1','-filter_threads','1']
  if mode=='cpu':cmd+=['-hwaccel','none']
  else:cmd+=['-hwaccel','vaapi','-hwaccel_device','/dev/dri/renderD128','-hwaccel_output_format','vaapi']
  cmd+=['-i',str(p/'clip.h264'),'-an','-vf','format=nv12' if mode=='cpu' else 'hwdownload,format=nv12','-frames:v','48','-fps_mode','passthrough','-f','rawvideo','-']
  start=time.monotonic();last_check=0;digest=hashlib.sha256();count=0
  with (p/'stderr.log').open('wb') as err:
   child=subprocess.Popen(cmd,env=None if mode=='cpu' else env,stdout=subprocess.PIPE,stderr=err,preexec_fn=limits)
   select=selectors.DefaultSelector();select.register(child.stdout,selectors.EVENT_READ)
   try:
    while select.get_map():
     if time.monotonic()-last_check>=2:
      temperatures();last_check=time.monotonic()
     assert time.monotonic()-start<45,'pixel test timeout'
     for key,_ in select.select(timeout=1):
      block=os.read(key.fd,1024*1024)
      if not block:select.unregister(key.fileobj);continue
      digest.update(block);count+=len(block);assert count<=3840*2160*3//2*48,'unexpected output'
    assert child.wait(timeout=3)==0,(p/'stderr.log').read_text()[-3000:]
   finally:
    if child.poll() is None:child.kill();child.wait()
    child.stdout.close();select.close()
  stderr=(p/'stderr.log').read_text()
  if mode=='gpu':
   status=re.findall(r'NVDEC_STATUS correct=(\d+) expected=(\d+) errors=(\d+) status=([0-9a-f]+) slice=([0-9a-f]+)',stderr)
   assert len(status)>=48 and all(int(a)==32400 and int(b)==32400 and int(c)==0 and int(d,16)==0 and int(e,16)==0 for a,b,c,d,e in status),'decode status'
  assert count==3840*2160*3//2*48
  rows.append({'mode':mode,'bytes':count,'sha256':digest.hexdigest(),'seconds':time.monotonic()-start})
 assert rows[0]['sha256']==rows[1]['sha256'],'decoded pixels differ'
 assert subprocess.check_output(['dmesg','--color=never'],text=True)==before,'new kernel messages'
 print(json.dumps({'status':'PASS','scope':'48 full-size frames across observed non-IDR-I boundary; CPU vs NVDEC byte-exact','rows':rows,'temperatures':temperatures(),'gpu_status_submissions':len(status)}))
