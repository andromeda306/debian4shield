#!/usr/bin/env python3
"""Bounded installed HEVC throughput/seek check; explicit SSH opt-in, no install."""
import argparse, base64, hashlib, json, shlex, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
REMOTE = r'''
import base64,hashlib,json,os,pathlib,subprocess,sys,tempfile,time
P=pathlib.Path;r=json.load(sys.stdin)
assert os.uname().release=='7.3.3-shield-vic-test'
assert 0<r['frames']<=3600 and 0<=r['seek']<=120
assert r['mode'] in ('vic','pq-half','decode','cpu')
runtime=next((p for p in (P('/usr/lib/shield-hevc'),P('/opt/shield-hevc')) if (p/'manifest.json').is_file()),None)
assert runtime is not None,'Installed media runtime missing'
def health():
 for unit in ('darcy-thermal-guard','shield-storage-guard.timer'):
  assert subprocess.run(['systemctl','is-active','--quiet',unit]).returncode==0
 values=[int(p.read_text()) for p in P('/sys/class/thermal').glob('thermal_zone*/temp')]
 assert values and max(values)<65000
 assert __import__('shutil').disk_usage('/').free>2*1024**3
 return max(values)
peak=health();before=subprocess.check_output(['dmesg','--color=never'])
clip=base64.b64decode(r['clip'],validate=True)
assert len(clip)<=96*1024**2 and hashlib.sha256(clip).hexdigest()==r['sha256']
with tempfile.TemporaryDirectory(prefix='shield-hevc-benchmark-',dir='/run') as temporary:
 p=P(temporary);p.chmod(0o755);(p/'input.mp4').write_bytes(clip);(p/'input.mp4').chmod(0o644);del clip
 probe=json.loads(subprocess.check_output(['/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-select_streams','v:0','-show_streams','-of','json',str(p/'input.mp4')],timeout=10))['streams'][0]
 assert probe['codec_name']=='hevc' and probe['pix_fmt'] in ('yuv420p','yuv420p10le') and (probe['width'],probe['height'])==(3840,2160)
 if r['mode']=='vic' and probe['pix_fmt']=='yuv420p10le':
  capability=r.get('main10_vic_scaling') if r.get('build_files') else json.loads((runtime/'manifest.json').read_text()).get('main10_vic_scaling',False)
  assert capability,'Main10 VIC requires the explicitly built candidate'
 if r['mode']=='pq-half':
  assert probe['pix_fmt']=='yuv420p10le' and probe.get('color_transfer')=='smpte2084'
 output_pixel='yuv420p' if r['mode']=='vic' else probe['pix_fmt']
 binary=str(runtime/'bin/ffmpeg-direct');extra_environment=[]
 if r.get('build_files'):
  assert set(r['build_files'])=={'ffmpeg','libshield-hevc.so'}
  for name,item in r['build_files'].items():
   data=base64.b64decode(item['data'],validate=True);assert len(data)<16*1024**2 and hashlib.sha256(data).hexdigest()==item['sha256'];(p/name).write_bytes(data);(p/name).chmod(0o755 if name=='ffmpeg' else 0o644)
  binary=str(p/'ffmpeg');extra_environment=['LD_LIBRARY_PATH='+str(p)+':'+str(runtime/'lib')+':/usr/lib/jellyfin-ffmpeg/lib','SHIELD_VIC_HALF_TEST=1','SHIELD_VIC_BILINEAR_TEST=1']
 if r.get('pq_vic'):
  assert r['mode']=='pq-half' and r.get('build_files')
  extra_environment+=['SHIELD_HEVC_PQ_VIC_TEST=1']
 unit='shield-hevc-benchmark-'+p.name.rsplit('-',1)[-1]
 cmd=['systemd-run','--wait','--pipe','--collect','--unit='+unit,'--property=User=shield','--property=SupplementaryGroups=video render','--property=NoNewPrivileges=yes','--property=PrivateNetwork=yes','--property=MemoryMax=768M','--property=MemorySwapMax=0','--property=TasksMax=96','--property=RuntimeMaxSec=600','--property=TimeoutStopSec=5','--property=LimitCORE=0','env',*extra_environment,'SHIELD_HEVC_DOWNLOAD_WORKERS='+str(r.get('download_workers',1)),'SHIELD_HEVC_PROFILE='+('1' if r.get('profile') else '0'),binary,'-nostdin','-hide_banner','-v','warning','-threads','1']
 if r['mode']!='cpu':cmd+=['-shield_nvdec','1']
 if r['mode'] in ('vic','pq-half'):cmd+=['-shield_scale1080','1' if r['mode']=='vic' else '2']
 if r['seek']:cmd+=['-ss',str(r['seek'])]
 cmd+=['-i',str(p/'input.mp4'),'-an','-frames:v',str(r['frames']),'-fps_mode','passthrough']
 if r['encode']:cmd+=['-c:v','libx264','-preset','ultrafast','-threads','4','-crf','23','-x264opts','subme=0:me_range=16:rc_lookahead=10:me=hex:open_gop=0']
 if r['hash_frames']:cmd+=['-pix_fmt',output_pixel,'-f','rawvideo','-']
 else:cmd+=['-progress','pipe:1','-f','null','-']
 with tempfile.TemporaryFile() as errors:
  child=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=errors);started=time.monotonic();samples=[];hashes=[];buffer=bytearray();progress=bytearray();health_errors=[]
  import threading
  done=threading.Event()
  def monitor():
   global peak
   while not done.wait(1):
    try:
     peak=max(peak,health())
     value=subprocess.check_output(['systemctl','show',unit,'-p','MemoryCurrent','--value'],text=True).strip()
     if value.isdigit():samples.append({'elapsed_seconds':time.monotonic()-started,'bytes':int(value)})
    except Exception as error:
     health_errors.append(type(error).__name__+": "+str(error));subprocess.run(['systemctl','stop',unit],capture_output=True);break
  worker=threading.Thread(target=monitor,daemon=True);worker.start()
  try:
   frame_size=(1920*1080 if r['mode'] in ('vic','pq-half') else 3840*2160)*3//2*(2 if output_pixel=='yuv420p10le' else 1)
   while chunk:=child.stdout.read(65536):
    if not r['hash_frames']:
     progress.extend(chunk);assert len(progress)<262144;continue
    buffer.extend(chunk)
    while len(buffer)>=frame_size:
     hashes.append(hashlib.sha256(buffer[:frame_size]).hexdigest());del buffer[:frame_size]
    assert len(hashes)<=r['frames']
   code=child.wait(timeout=10);assert not buffer
  finally:
   done.set();worker.join(timeout=3);subprocess.run(['systemctl','stop',unit],capture_output=True)
   if child.poll() is None:child.kill();child.wait()
  elapsed=time.monotonic()-started;errors.seek(0);log=errors.read(32768).decode(errors='replace')
 completed=len(hashes) if r['hash_frames'] else int(([line.split('=',1)[1] for line in progress.decode().splitlines() if line.startswith('frame=')] or ['0'])[-1])
 result=dict(returncode=code,elapsed_seconds=elapsed,requested_frames=r['frames'],completed_frames=completed,fps=completed/elapsed,health_errors=health_errors,frame_hashes=hashes,peak_memory_bytes=max((x['bytes'] for x in samples),default=0),memory_samples=samples,peak_millicelsius=peak,stderr=log)
profiles=[json.loads(line.split(': ',1)[1]) for line in log.splitlines() if line.startswith('Shield HEVC profile: ')]
result['runtime_profile']=profiles[-1] if profiles else None
result.update(installed_runtime=str(runtime),download_workers=r.get('download_workers',1),mode=r['mode'],pixel_format=probe['pix_fmt'],output_pixel_format=output_pixel,cpu_x264_encoding=r['encode'],seek_seconds=r['seek'],input_sha256=r['sha256'],kernel_unchanged=before==subprocess.check_output(['dmesg','--color=never']),temporary_removed=not P(temporary).exists())
profile=result['runtime_profile'] or {}
hardware_ok=r['mode']=='cpu' or 'Shield HEVC NVDEC active:' in log
if r.get('profile') and r['mode']!='cpu':
 hardware_ok=hardware_ok and profile.get('nvdec_us',0)>0
 if r['mode']=='vic' or r.get('pq_vic'):hardware_ok=hardware_ok and profile.get('vic_us',0)>0
result['status']='PASS_BOUNDED_HEVC_RUN' if code==0 and not health_errors and completed==r['frames'] and result['kernel_unchanged'] and result['temporary_removed'] and (not r['hash_frames'] or len(hashes)==r['frames']) and hardware_ok else 'FAIL_BOUNDED_HEVC_RUN'
print('RESULT='+json.dumps(result),flush=True)
'''
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('host','identity','known-hosts','input','output'):p.add_argument('--'+key,required=True)
    p.add_argument('--build',type=Path,help='Explicit temporary build instead of the installed package');p.add_argument('--mode',choices=('vic','pq-half','decode','cpu'),default='vic')
    p.add_argument('--pq-vic',action='store_true',help='Use the experimental both-byte VIC scaler in pq-half mode')
    p.add_argument('--frames',type=int,default=288);p.add_argument('--seek',type=float,default=0)
    p.add_argument('--download-workers',type=int,choices=(1,2),default=1);p.add_argument('--profile',action='store_true');p.add_argument('--encode',action='store_true');p.add_argument('--hash-frames',action='store_true');p.add_argument('--run-on-shield',action='store_true');a=p.parse_args()
    if a.encode and (a.hash_frames or a.mode!='vic'):p.error('Encoding benchmark requires VIC mode and progress output')
    if a.mode=='pq-half' and not a.build:p.error('PQ half-resolution requires an explicit candidate build')
    if a.pq_vic and a.mode!='pq-half':p.error('PQ VIC requires pq-half mode')
    if not a.run_on_shield:p.error('Hardware access requires --run-on-shield')
    if a.host.startswith('-') or any(c.isspace() for c in a.host):p.error('Invalid SSH target')
    source=Path(a.input).resolve(strict=True);out=Path(a.output).resolve()
    if not source.is_relative_to(ROOT/'build') or not out.is_relative_to(ROOT/'build') or out.exists() or not 0<source.stat().st_size<=96*1024**2 or not 0<a.frames<=3600 or not 0<=a.seek<=120:p.error('Bounded build input and fresh output required')
    data=source.read_bytes();r=dict(clip=base64.b64encode(data).decode(),sha256=hashlib.sha256(data).hexdigest(),frames=a.frames,seek=a.seek,mode=a.mode,hash_frames=a.hash_frames,encode=a.encode,profile=a.profile,download_workers=a.download_workers)
    r['pq_vic']=a.pq_vic
    if a.build:
        build=a.build.resolve(strict=True)
        if not build.is_relative_to(ROOT/'build'):p.error('Experimental build must stay under build/')
        receipt=json.loads((build/'BUILD.json').read_text())
        if a.mode=='pq-half' and receipt.get('pq_half_mode') is not True:p.error('Build receipt lacks PQ half-resolution support')
        if a.pq_vic and receipt.get('main10_vic_scaling') is not True:p.error('Build receipt lacks Main10 VIC support')
        for name,sha in receipt['sha256'].items():
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=sha:p.error('Build input changed: '+name)
        r['build_files']={}
        for name,path in {'ffmpeg':build/'build/ffmpeg','libshield-hevc.so':build/'lib/libshield-hevc.so'}.items():
            content=path.read_bytes()
            if len(content)>=16*1024**2:p.error('Experimental build too large')
            r['build_files'][name]=dict(data=base64.b64encode(content).decode(),sha256=hashlib.sha256(content).hexdigest())
        r['main10_vic_scaling']=bool(receipt.get('main10_vic_scaling'))
    cmd=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=5 630 python3 -u -c '+shlex.quote(REMOTE)]
    out.mkdir(parents=True);run=subprocess.run(cmd,input=json.dumps(r),text=True,capture_output=True,timeout=650)
    (out/'console.log').write_text(run.stdout+run.stderr);rows=[json.loads(x[7:]) for x in run.stdout.splitlines() if x.startswith('RESULT=')]
    if len(rows)!=1:raise RuntimeError('No receipt; see console.log')
    result=rows[0];(out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('stderr','frame_hashes','memory_samples')}))
    if run.returncode or result['status']!='PASS_BOUNDED_HEVC_RUN':raise SystemExit(1)
if __name__=='__main__':main()
