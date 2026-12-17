#!/usr/bin/env python3
"""Explicit bounded hardware format probe; RAM staging, no install or decoder changes."""
import argparse,base64,hashlib,json,shlex,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REMOTE=r'''
import base64,hashlib,json,pathlib,subprocess,sys,tempfile,time
P=pathlib.Path;r=json.load(sys.stdin)
for unit in ('darcy-thermal-guard','shield-storage-guard.timer'):assert subprocess.run(['systemctl','is-active','--quiet',unit]).returncode==0
values=[int(p.read_text()) for p in P('/sys/class/thermal').glob('thermal_zone*/temp')];assert values and max(values)<60000
before=subprocess.check_output(['dmesg','--color=never']);started=time.monotonic()
with tempfile.TemporaryDirectory(prefix='shield-vic-plane-',dir='/tmp') as temporary:
 p=P(temporary);p.chmod(0o755)
 assert set(r['files'])=={'vic-plane-probe','libdrm.so.2'}
 for name,item in r['files'].items():
  data=base64.b64decode(item['data'],validate=True);assert len(data)<2*1024**2 and hashlib.sha256(data).hexdigest()==item['sha256'];(p/name).write_bytes(data);(p/name).chmod(0o755 if name=='vic-plane-probe' else 0o644)
 unit='shield-vic-plane-'+p.name.rsplit('-',1)[-1]
 command=['systemd-run','--wait','--pipe','--collect','--unit='+unit,'--property=User=shield','--property=SupplementaryGroups=video render','--property=NoNewPrivileges=yes','--property=PrivateNetwork=yes','--property=MemoryMax=256M','--property=MemorySwapMax=0','--property=TasksMax=32','--property=RuntimeMaxSec=20','--property=TimeoutStopSec=5','--property=LimitCORE=0','env','LD_LIBRARY_PATH='+str(p),'SHIELD_VIC_HALF_TEST=1','SHIELD_VIC_BILINEAR_TEST=1',str(p/'vic-plane-probe'),'--run-on-shield']+(['--uv'] if r['uv'] else [])+(['--four-k'] if r['four_k'] else [])+(['--half'] if r['half'] else [])
 try:run=subprocess.run(command,text=True,capture_output=True,timeout=30)
 finally:subprocess.run(['systemctl','stop',unit],capture_output=True)
 result=dict(returncode=run.returncode,stdout=run.stdout,stderr=run.stderr,elapsed_seconds=time.monotonic()-started)
result.update(kernel_unchanged=before==subprocess.check_output(['dmesg','--color=never']),temporary_removed=not P(temporary).exists())
rows=[json.loads(line) for line in run.stdout.splitlines() if line.startswith('{')];result['plane_result']=rows[-1] if rows else None
result['status']='PASS_ISOLATED_VIC_PLANE' if run.returncode==0 and result['kernel_unchanged'] and result['temporary_removed'] and rows and rows[-1]['status']=='PASS_VIC_BYTE_PLANE' else 'FAIL_ISOLATED_VIC_PLANE'
print('RESULT='+json.dumps(result),flush=True)
'''
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('host','identity','known-hosts','build','output'):p.add_argument('--'+key,required=True)
 for flag in ('uv','four-k','half','run-on-shield'):p.add_argument('--'+flag,action='store_true')
 a=p.parse_args()
 if not a.run_on_shield:p.error('Hardware access requires --run-on-shield')
 if a.half and not a.four_k:p.error('Half-scaling probe requires4K input')
 if a.host.startswith('-') or any(c.isspace() for c in a.host):p.error('Invalid SSH host')
 build=Path(a.build).resolve(strict=True);out=Path(a.output).resolve()
 if not build.is_relative_to(ROOT/'build') or not out.is_relative_to(ROOT/'build') or out.exists():p.error('Build inputs and fresh build output required')
 receipt=json.loads((build/'BUILD.json').read_text())
 for name,sha in receipt['sha256'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha,name
 files={'vic-plane-probe':build/'vic-plane-probe','libdrm.so.2':ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu/libdrm.so.2'}
 request=dict(files={k:dict(data=base64.b64encode(v.read_bytes()).decode(),sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in files.items()},uv=a.uv,four_k=a.four_k,half=a.half)
 cmd=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=5 40 python3 -u -c '+shlex.quote(REMOTE)]
 out.mkdir(parents=True);run=subprocess.run(cmd,input=json.dumps(request),text=True,capture_output=True,timeout=55);(out/'console.log').write_text(run.stdout+run.stderr);rows=[json.loads(x[7:]) for x in run.stdout.splitlines() if x.startswith('RESULT=')]
 if len(rows)!=1:raise RuntimeError('No probe receipt; inspect private console.log')
 result=rows[0];(out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ('stdout','stderr')}))
 if run.returncode or result['status']!='PASS_ISOLATED_VIC_PLANE':raise SystemExit(1)
if __name__=='__main__':main()
