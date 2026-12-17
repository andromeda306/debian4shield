#!/usr/bin/env python3
"""Remote-only bounded experiment. JSON payload on stdin; never used by local tests.
Invoked explicitly by test-vic-sustained-ssh.py. Files live only in temporary RAM.
"""
import base64,hashlib,json,os,pathlib,re,resource,subprocess,tempfile,time
import sys
request=json.load(sys.stdin)
assert set(request)=={'files','bilinear','mode','frames','repeats','nonidr_i'} and isinstance(request['bilinear'],bool)
assert request['mode'] in ('copy','no-download','copy2')
assert isinstance(request['frames'],int) and 48<=request['frames']<=2304
assert isinstance(request['repeats'],int) and 1<=request['repeats']<=49
assert isinstance(request['nonidr_i'],bool)
PAYLOAD=request['files']
assert set(PAYLOAD)=={'probe','tegra_drv_video.so','clip.h264'}
assert all(isinstance(x,str) and len(x)<48*1024*1024 for x in PAYLOAD.values())
P=pathlib.Path
assert os.uname().release=='7.3.3-shield-vic-test'
assert subprocess.run(['systemctl','is-active','--quiet','shield-storage-guard.timer']).returncode==0
def temperatures():
 t=[int(p.read_text()) for p in P('/sys/class/thermal').glob('thermal_zone*/temp')]
 assert t and max(t)<70000,'temperature threshold'
 assert subprocess.run(['systemctl','is-active','--quiet','darcy-thermal-guard']).returncode==0
 return t
def kernel():return subprocess.check_output(['dmesg','--color=never'],text=True).splitlines()
def limits():
 resource.setrlimit(resource.RLIMIT_FSIZE,(1024*1024,1024*1024));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
peak=max(temperatures());subprocess.run(['modprobe','--ignore-install','tegra_drm'],check=True)
for _ in range(50):
 if P('/dev/dri/renderD128').exists():break
 time.sleep(.1)
assert P('/dev/dri/renderD128').exists(),'render node readiness'
before=kernel();rows=[]
with tempfile.TemporaryDirectory(prefix='vic-sustained-',dir='/tmp') as tmp:
 p=P(tmp)
 for name,data in PAYLOAD.items():
  f=p/name;f.write_bytes(base64.b64decode(data,validate=True));f.chmod(0o700 if name=='probe' else 0o600)
 clip=(p/'clip.h264').read_bytes()
 assert len(clip)*request['repeats']<128*1024*1024,'bounded repeated input'
 assert os.statvfs('/tmp').f_bavail*os.statvfs('/tmp').f_frsize>len(clip)*request['repeats']+16*1024*1024,'tmpfs headroom'
 with (p/'long.h264').open('wb') as f:
  for _ in range(request['repeats']):f.write(clip)
 env=dict(os.environ,SHIELD_H264_NONIDR_I_TEST='1' if request['nonidr_i'] else '0',SHIELD_VIC_PROFILE_MODE=request['mode'],SHIELD_VIC_BILINEAR_TEST='1' if request['bilinear'] else '0',SHIELD_VIC_SUSTAINED_TEST='1',SHIELD_VIC_HALF_TEST='1',SHIELD_NVDEC_STATUS_TRACE='1',SHIELD_H264_HD_TEST='1',SHIELD_H264_BENCH_TEST='1',LD_PRELOAD='/opt/shield-decoder-test/lib/libva.so.2:/opt/shield-decoder-test/lib/libva-drm.so.2:/opt/shield-decoder-test/lib/libdrm.so.2',LD_LIBRARY_PATH='/opt/shield-decoder-test/lib:/usr/lib/jellyfin-ffmpeg/lib',LIBVA_DRIVER_NAME='tegra',LIBVA_DRIVERS_PATH=str(p))
 for key in ('SHIELD_CPU_DETILE','SHIELD_CPU_DETILE_THREADS'):env.pop(key,None)
 for count in (48,request['frames']):
  temperatures();started=time.monotonic();ru=resource.getrusage(resource.RUSAGE_CHILDREN)
  child=subprocess.Popen([str(p/'probe'),str(p/'long.h264'),str(count),'-'],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,preexec_fn=limits)
  samples=[]
  try:
   while True:
    try:stdout,stderr=child.communicate(timeout=2);break
    except subprocess.TimeoutExpired:
     t=temperatures();peak=max(peak,max(t));samples.append({'seconds':time.monotonic()-started,'temperatures':t,'vic_rate':P('/sys/kernel/debug/clk/vic03/clk_rate').read_text().strip()})
     if time.monotonic()-started>170:raise RuntimeError('workload timeout')
   assert child.returncode==0,stderr[-2000:]
  finally:
   if child.poll() is None:child.kill();child.communicate()
  elapsed=time.monotonic()-started;afterru=resource.getrusage(resource.RUSAGE_CHILDREN)
  details=json.loads(stdout.strip().splitlines()[-1])
  assert details.get('profile_mode')==request['mode'],'probe mode mismatch'
  assert details.get('download')==(request['mode']!='no-download'),'download mode mismatch'
  assert details.get('copy_workers')==({'copy':1,'copy2':2,'no-download':0}[request['mode']]),'worker mode mismatch'
  status=re.findall(r'NVDEC_STATUS correct=(\d+) expected=(\d+) errors=(\d+) status=([0-9a-f]+) slice=([0-9a-f]+)',stderr)
  assert len(status)>=count and all(int(a)==32400 and int(b)==32400 and int(c)==0 and int(d,16)==0 and int(e,16)==0 for a,b,c,d,e in status),'decode status'
  now=kernel();assert now[:len(before)]==before,'kernel window lost'
  faults=[x for x in now[len(before):] if re.search(r'fault|timeout|timed out|BUG:|WARNING:|resetting|I/O error',x,re.I)]
  assert not faults,faults
  row={'frames':count,'wall_seconds':elapsed,'end_to_end_fps':count/elapsed,'cpu_seconds':afterru.ru_utime+afterru.ru_stime-ru.ru_utime-ru.ru_stime,'details':details,'windows':[{'frames':int(a),'seconds':float(b),'fps':float(c)} for a,b,c in re.findall(r'SUSTAINED_WINDOW frames=(\d+) seconds=([0-9.]+) fps=([0-9.]+)',stderr)],'samples':samples,'validated_decode_submissions':len(status)}
  rows.append(row);print('SUSTAINED_ROW='+json.dumps(row),flush=True)
print('SUSTAINED_RESULT='+json.dumps({'status':'PASS','rows':rows,'peak_millicelsius':peak,'temp_removed':not P(tmp).exists(),'nonidr_i_enabled':request['nonidr_i'],'mode':request['mode'],'frames_requested':request['frames'],'repeats':request['repeats'],'filter':'bilinear' if request['bilinear'] else 'nearest','scope':'Bounded H264 input in one decoder session; no encoding; no-download mode omits CPU download'}),flush=True)
