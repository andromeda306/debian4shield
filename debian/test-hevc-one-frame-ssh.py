#!/usr/bin/env python3
"""Explicit, one-shot HEVC Main8 hardware proof; private RAM staging only."""
import argparse,base64,hashlib,json,shlex,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REMOTE=r'''
import base64,hashlib,json,math,os,pathlib,shutil,subprocess,sys,tempfile,time
P=pathlib.Path;r=json.load(sys.stdin)
assert r['mode'] in ('idr','ip','sequence','main10','4k','4kscale')
assert r['expected_bytes']==(3110400 if r['mode']=='4kscale' else 12441600 if r['mode']=='4k' else 442368 if r['mode']=='sequence' else 110592 if r['mode'] in ('ip','main10') else 55296)
assert os.uname().release=='7.3.3-shield-vic-test'
assert subprocess.check_output(['findmnt','-n','-o','FSTYPE','/tmp'],text=True).strip()=='tmpfs'
assert P('/dev/dri/renderD128').exists()
def guard():
 for unit in ('darcy-thermal-guard','shield-storage-guard.timer'):assert subprocess.run(['systemctl','is-active','--quiet',unit]).returncode==0
 temperatures=[int(x.read_text()) for x in P('/sys/class/thermal').glob('thermal_zone*/temp')];assert temperatures and max(temperatures)<65000
 return max(temperatures)
peak=guard();before=subprocess.check_output(['dmesg','--color=never']);data=base64.b64decode(r['binary'],validate=True)
assert len(data)<(4 if r['mode'] in ('4k','4kscale') else 2)*1024*1024 and hashlib.sha256(data).hexdigest()==r['sha256']
installed=P('/opt/shield-decoder-experiments/h264-download/tegra_drv_video.so');driver_before=hashlib.sha256(installed.read_bytes()).hexdigest()
result={};unit=''
with tempfile.TemporaryDirectory(prefix='hevc-one-frame-',dir='/tmp') as temporary:
 p=P(temporary);p.chmod(0o755);binary=p/'hevc-one-frame';binary.write_bytes(data);binary.chmod(0o755)
 unit='shield-hevc-'+p.name.rsplit('-',1)[-1]
 command=['systemd-run','--wait','--pipe','--collect','--unit='+unit,'--property=User=shield','--property=SupplementaryGroups=video render','--property=NoNewPrivileges=yes','--property=PrivateNetwork=yes','--property=MemoryMax=256M','--property=MemorySwapMax=0','--property=TasksMax=32','--property=RuntimeMaxSec=15','--property=TimeoutStopSec=5','--property=LimitCORE=0','--property=LimitFSIZE=1048576','env',('SHIELD_HEVC_4K_IDR_TEST=1' if r['mode'] in ('4k','4kscale') else 'SHIELD_HEVC_MAIN10_IDR_TEST=1' if r['mode']=='main10' else 'SHIELD_HEVC_FIRST_IP_TEST=1' if r['mode']!='idr' else 'SHIELD_HEVC_ONE_IDR_TEST=1'),'SHIELD_NVDEC_STATUS_TRACE=1',*(['SHIELD_VIC_HALF_TEST=1','SHIELD_VIC_BILINEAR_TEST=1'] if r['mode']=='4kscale' else []),'LD_LIBRARY_PATH=/opt/shield-decoder-test/lib',str(binary),('--run-one-4k' if r['mode'] in ('4k','4kscale') else '--run-one-main10' if r['mode']=='main10' else '--run-first-ip' if r['mode']!='idr' else '--run-one-main8')]
 child=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE);started=time.monotonic()
 try:
  while True:
   try:out,err=child.communicate(timeout=1);break
   except subprocess.TimeoutExpired:peak=max(peak,guard());assert time.monotonic()-started<25,'one-frame deadline'
  result={'returncode':child.returncode,'stdout_bytes':len(out),'stdout_sha256':hashlib.sha256(out).hexdigest(),'stderr':err.decode(errors='replace'),'elapsed_seconds':time.monotonic()-started,'expected_sha256':r['reference_sha256']}
 finally:
  subprocess.run(['systemctl','stop',unit],capture_output=True)
  if child.poll() is None:child.kill();child.communicate()
after=subprocess.check_output(['dmesg','--color=never']);result.update(peak_millicelsius=peak,temporary_removed=not P(temporary).exists(),kernel_log_unchanged=after==before,installed_driver_unchanged=hashlib.sha256(installed.read_bytes()).hexdigest()==driver_before)
pixels_ok=result['stdout_sha256']==r['reference_sha256']
if r['mode']=='4kscale':
 reference=base64.b64decode(r['scaled_reference'],validate=True)
 assert len(reference)==3110400 and hashlib.sha256(reference).hexdigest()==r['reference_sha256']
 scores=[]
 if len(out)==len(reference):
  for lo,hi in ((0,2073600),(2073600,3110400)):
   mse=sum((a-b)**2 for a,b in zip(out[lo:hi],reference[lo:hi]))/(hi-lo)
   scores.append(100 if not mse else 10*math.log10(255*255/mse))
 pixels_ok=len(scores)==2 and min(scores)>=40
 result['cpu_area_psnr_y_uv']=scores
result['status']=('PASS_HARDWARE_4K_TO1080P_FRAME' if r['mode']=='4kscale' else 'PASS_HARDWARE_ONE_4K_MAIN8_IDR' if r['mode']=='4k' else 'PASS_HARDWARE_ONE_MAIN10_IDR' if r['mode']=='main10' else 'PASS_HARDWARE_MAIN8_REFERENCE_SEQUENCE' if r['mode']=='sequence' else 'PASS_HARDWARE_FIRST_MAIN8_IP' if r['mode']=='ip' else 'PASS_HARDWARE_ONE_MAIN8_IDR') if result['returncode']==0 and result['stdout_bytes']==r['expected_bytes'] and pixels_ok and result['kernel_log_unchanged'] and result['temporary_removed'] and result['installed_driver_unchanged'] else 'FAIL_HARDWARE_HEVC_PROOF'
if after!=before:result['kernel_delta']=after[len(before):].decode(errors='replace') if after.startswith(before) else 'Kernel ring changed; retrieve dmesg separately'
print('HEVC_RESULT='+json.dumps(result),flush=True)
'''
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('host','identity','known-hosts','build','reference','output'):p.add_argument('--'+key,required=True)
 p.add_argument('--run-on-shield',action='store_true');p.add_argument('--first-ip',action='store_true');p.add_argument('--reference-sequence',action='store_true');p.add_argument('--main10',action='store_true');p.add_argument('--four-k',action='store_true');p.add_argument('--four-k-scale',action='store_true');a=p.parse_args()
 if sum((a.first_ip,a.reference_sequence,a.main10,a.four_k,a.four_k_scale))>1:p.error('Choose one reference mode')
 if not a.run_on_shield:p.error('Hardware access requires --run-on-shield')
 if not a.host or a.host.startswith('-') or any(c.isspace() for c in a.host):p.error('Invalid SSH target')
 base=Path(a.build).resolve(strict=True);reference=Path(a.reference).resolve(strict=True);out=Path(a.output).resolve()
 if any(not x.is_relative_to(ROOT/'build') for x in (base,reference,out)) or out.exists():p.error('Build inputs and fresh output required')
 receipt=json.loads((base/'BUILD.json').read_text());binary=base/'hevc-one-frame';digest=hashlib.sha256(binary.read_bytes()).hexdigest()
 for name,expected in receipt['sha256'].items():
  if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:p.error('Candidate changed: '+name)
 planar=reference.read_bytes()
 expected_size=3110400 if a.four_k_scale else 12441600 if a.four_k else 110592 if a.main10 else 442368 if a.first_ip or a.reference_sequence else 55296
 expected_sha='8588b17cb8ad4a7c7eaf0c2f0b54ce23a636bd79a69ddd2292441ddc628b3cf6' if a.four_k_scale else '00f69ca251830e6f121a11c7b4a9119a10b92cc426e15c01127691d7cfe628b9' if a.four_k else 'd1df2ebb8123be9ac83857561ac15d8f2c9673c13bf4e6ef2fcfc17b724093cf' if a.main10 else '94d51a1fe0a8d10e5404b1e457241151df9546b50f095ec7bd378eebe695bb40' if a.first_ip or a.reference_sequence else 'f0bace19a1fb680008d040fce123b5a1ff29c0df73df7de073d2c15cba3bed1c'
 if len(planar)!=expected_size or hashlib.sha256(planar).hexdigest()!=expected_sha:p.error('Reviewed Main8 CPU reference required')
 nv12=bytearray()
 if a.four_k_scale:
  nv12.extend(planar)
 elif a.four_k:
  nv12.extend(planar[:8294400])
  for u,v in zip(planar[8294400:10368000],planar[10368000:]):nv12.extend((u,v))
 elif a.main10:
  samples=[int.from_bytes(planar[i:i+2],'little') for i in range(0,len(planar),2)]
  if not all(x<=1023 for x in samples) or not any(x&3 for x in samples):p.error('Main10 precision fixture required')
  for value in samples[:36864]:nv12.extend((value<<6).to_bytes(2,'little'))
  for u,v in zip(samples[36864:46080],samples[46080:]):
   nv12.extend((u<<6).to_bytes(2,'little'));nv12.extend((v<<6).to_bytes(2,'little'))
 else:
  for frame in range(8 if a.reference_sequence else 2 if a.first_ip else 1):
   part=planar[frame*55296:(frame+1)*55296];nv12.extend(part[:36864])
   for u,v in zip(part[36864:46080],part[46080:]):nv12.extend((u,v))
 out.mkdir(parents=True)
 command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=5 40 python3 -u -c '+shlex.quote(REMOTE)]
 run=subprocess.run(command,input=json.dumps(dict(binary=base64.b64encode(binary.read_bytes()).decode(),sha256=digest,reference_sha256=hashlib.sha256(nv12).hexdigest(),expected_bytes=len(nv12),scaled_reference=base64.b64encode(nv12).decode() if a.four_k_scale else '',mode='4kscale' if a.four_k_scale else '4k' if a.four_k else 'main10' if a.main10 else 'sequence' if a.reference_sequence else 'ip' if a.first_ip else 'idr')),capture_output=True,text=True,timeout=55)
 (out/'console.log').write_text(run.stdout+run.stderr)
 rows=[json.loads(x.split('=',1)[1]) for x in run.stdout.splitlines() if x.startswith('HEVC_RESULT=')]
 if rows:
  result=rows[0];result['binary_sha256']=digest;(out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(result['status'])
 else:raise RuntimeError('Remote harness failed before result; inspect console.log')
 if run.returncode or result['status'] not in ('PASS_HARDWARE_ONE_MAIN8_IDR','PASS_HARDWARE_FIRST_MAIN8_IP','PASS_HARDWARE_MAIN8_REFERENCE_SEQUENCE','PASS_HARDWARE_ONE_MAIN10_IDR','PASS_HARDWARE_ONE_4K_MAIN8_IDR','PASS_HARDWARE_4K_TO1080P_FRAME'):raise SystemExit(1)
if __name__=='__main__':main()
