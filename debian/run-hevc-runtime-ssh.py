#!/usr/bin/env python3
"""Explicit bounded acceptance of the stream-driven FFmpeg package, without installing it."""
import argparse,base64,hashlib,json,shlex,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REMOTE=r'''
import base64,hashlib,json,math,os,pathlib,subprocess,sys,tempfile,time
P=pathlib.Path;request=json.load(sys.stdin)
assert os.uname().release=='7.3.3-shield-vic-test'
assert subprocess.check_output(['findmnt','-n','-o','FSTYPE','/tmp'],text=True).strip()=='tmpfs'
assert P('/dev/dri/renderD128').exists()
def guard():
 for unit in ('darcy-thermal-guard','shield-storage-guard.timer'):assert subprocess.run(['systemctl','is-active','--quiet',unit]).returncode==0
 values=[int(x.read_text()) for x in P('/sys/class/thermal').glob('thermal_zone*/temp')];assert values and max(values)<65000
 return max(values)
peak=guard();before=subprocess.check_output(['dmesg','--color=never']);installed=P('/opt/shield-decoder-experiments/h264-download/tegra_drv_video.so');installed_sha=hashlib.sha256(installed.read_bytes()).hexdigest()
assert request['format'] in ('yuv420p','yuv420p10le') and 0<request['frames']<=96 and 0<request['expected_bytes']<=32*1024*1024
with tempfile.TemporaryDirectory(prefix='hevc-runtime-',dir='/tmp') as temporary:
 p=P(temporary);p.chmod(0o755)
 assert set(request['files'])=={'ffmpeg','libshield-hevc.so','input.mp4'}
 for name,encoded in request['files'].items():
  data=base64.b64decode(encoded,validate=True);assert len(data)<=16*1024*1024 and hashlib.sha256(data).hexdigest()==request['sha256'][name]
  (p/name).write_bytes(data);(p/name).chmod(0o755 if name=='ffmpeg' else 0o644)
 unit='shield-hevc-runtime-'+p.name.rsplit('-',1)[-1]
 command=['systemd-run','--wait','--pipe','--collect','--unit='+unit,'--property=User=shield','--property=SupplementaryGroups=video render','--property=NoNewPrivileges=yes','--property=PrivateNetwork=yes','--property=MemoryMax=512M','--property=MemorySwapMax=0','--property=TasksMax=64','--property=RuntimeMaxSec=30','--property=TimeoutStopSec=5','--property=LimitCORE=0','env',*(['SHIELD_VIC_HALF_TEST=1','SHIELD_VIC_BILINEAR_TEST=1'] if request['scale1080'] else []),'LD_LIBRARY_PATH='+str(p)+':/opt/shield-decoder-test/lib:/usr/lib/jellyfin-ffmpeg/lib',str(p/'ffmpeg'),'-nostdin','-hide_banner','-v','warning','-xerror','-threads','1','-shield_nvdec','1','-shield_max_frames','96',*(['-shield_scale1080','1'] if request['scale1080'] else []),'-i',str(p/'input.mp4'),'-an','-frames:v',str(request['frames']),'-pix_fmt',request['format'],'-fps_mode','passthrough','-f','rawvideo','-']
 child=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE);started=time.monotonic()
 try:
  while True:
   try:out,err=child.communicate(timeout=1);break
   except subprocess.TimeoutExpired:peak=max(peak,guard());assert time.monotonic()-started<40
 finally:
  subprocess.run(['systemctl','stop',unit],capture_output=True)
  if child.poll() is None:child.kill();child.communicate()
 result=dict(returncode=child.returncode,bytes=len(out),sha256=hashlib.sha256(out).hexdigest(),stderr=err.decode(errors='replace')[-32768:],elapsed_seconds=time.monotonic()-started)
after=subprocess.check_output(['dmesg','--color=never']);result.update(peak_millicelsius=peak,temporary_removed=not P(temporary).exists(),kernel_unchanged=before==after,installed_driver_unchanged=hashlib.sha256(installed.read_bytes()).hexdigest()==installed_sha)
pixels_ok=result['sha256']==request['reference_sha256']
if request['scale1080']:
 reference=base64.b64decode(request['quality_reference'],validate=True)
 assert len(reference)==3110400*request['frames'] and hashlib.sha256(reference).hexdigest()==request['reference_sha256']
 scores=[]
 if len(out)==len(reference):
  for frame in range(request['frames']):
   for lo,hi in ((frame*3110400,frame*3110400+2073600),(frame*3110400+2073600,(frame+1)*3110400)):
    mse=sum((a-b)**2 for a,b in zip(out[lo:hi],reference[lo:hi]))/(hi-lo)
    scores.append(100 if not mse else 10*math.log10(255*255/mse))
 pixels_ok=len(scores)==2*request['frames'] and min(scores)>=40
 result['cpu_area_psnr_y_uv']=scores
result['status']='PASS_STREAM_DRIVEN_HARDWARE_DECODE' if result['returncode']==0 and result['bytes']==request['expected_bytes'] and pixels_ok and 'Shield HEVC NVDEC active:' in result['stderr'] and result['temporary_removed'] and result['kernel_unchanged'] and result['installed_driver_unchanged'] else 'FAIL_STREAM_DRIVEN_HARDWARE_DECODE'
if before!=after:result['kernel_delta']=after[len(before):].decode(errors='replace') if after.startswith(before) else 'Kernel ring changed'
print('RUNTIME_RESULT='+json.dumps(result),flush=True)
'''
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('host','identity','known-hosts','build','input','reference','output'):p.add_argument('--'+name,required=True)
 p.add_argument('--scale1080',action='store_true');p.add_argument('--frames',type=int,required=True);p.add_argument('--format',choices=('yuv420p','yuv420p10le'),required=True);p.add_argument('--run-on-shield',action='store_true');a=p.parse_args()
 if not a.run_on_shield:p.error('Hardware access requires --run-on-shield')
 if not a.host or a.host.startswith('-') or any(x.isspace() for x in a.host):p.error('Invalid SSH target')
 base=Path(a.build).resolve(strict=True);clip=Path(a.input).resolve(strict=True);reference=Path(a.reference).resolve(strict=True);out=Path(a.output).resolve()
 if any(not x.is_relative_to(ROOT/'build') for x in (base,clip,reference,out)) or out.exists() or not 0<a.frames<=96:p.error('Bounded build inputs and fresh output required')
 receipt=json.loads((base/'BUILD.json').read_text())
 for name,sha in receipt['sha256'].items():
  if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=sha:p.error('Build input changed: '+name)
 files={'ffmpeg':base/'build/ffmpeg','libshield-hevc.so':base/'lib/libshield-hevc.so','input.mp4':clip}
 if any(x.stat().st_size>16*1024*1024 for x in files.values()) or reference.stat().st_size>32*1024*1024:p.error('Artifact/reference size limit')
 request=dict(files={k:base64.b64encode(v.read_bytes()).decode() for k,v in files.items()},sha256={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in files.items()},frames=a.frames,format=a.format,expected_bytes=reference.stat().st_size,reference_sha256=hashlib.sha256(reference.read_bytes()).hexdigest(),scale1080=a.scale1080,quality_reference=base64.b64encode(reference.read_bytes()).decode() if a.scale1080 else '')
 out.mkdir(parents=True);command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=5 55 python3 -u -c '+shlex.quote(REMOTE)]
 result=subprocess.run(command,input=json.dumps(request),capture_output=True,text=True,timeout=70);(out/'console.log').write_text(result.stdout+result.stderr)
 rows=[json.loads(x.split('=',1)[1]) for x in result.stdout.splitlines() if x.startswith('RUNTIME_RESULT=')]
 if len(rows)!=1:raise RuntimeError('Remote runtime failed before receipt; see console.log')
 receipt=rows[0];receipt['artifacts']=request['sha256'];(out/'RESULT.json').write_text(json.dumps(receipt,indent=2)+'\n');print(receipt['status'])
 if result.returncode or receipt['status']!='PASS_STREAM_DRIVEN_HARDWARE_DECODE':raise SystemExit(1)
if __name__=='__main__':main()
