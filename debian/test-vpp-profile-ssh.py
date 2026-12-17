#!/usr/bin/env python3
"""Explicit optional add-on acceptance in private mounts; no global installation."""
import argparse,base64,hashlib,json,shlex,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('host','identity','known-hosts','archive','clip','output'):p.add_argument('--'+name,required=True)
 p.add_argument('--run-on-shield',action='store_true');a=p.parse_args()
 if not a.run_on_shield:p.error('Hardware access requires --run-on-shield')
 if not a.host or a.host.startswith('-') or any(x.isspace() for x in a.host):p.error('Invalid SSH target')
 out=Path(a.output).resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh build output required')
 files={key:Path(getattr(a,key)).resolve(strict=True) for key in ('archive','clip')}
 for name,path in files.items():
  if not path.is_relative_to(ROOT/'build') or not path.is_file() or path.stat().st_size>(8 if name=='archive' else 32)*1024*1024:p.error('Bounded build files required')
 for name in ('identity','known_hosts'):
  if not Path(getattr(a,name)).is_file():p.error('Authenticated SSH files required')
 source=(ROOT/'debian/jellyfin/profile-hardware-check.py').read_text();out.mkdir(parents=True)
 command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=5 240 python3 -u -c '+shlex.quote(source)]
 result=subprocess.run(command,input=json.dumps({k:base64.b64encode(v.read_bytes()).decode() for k,v in files.items()}),capture_output=True,text=True,timeout=260)
 (out/'console.log').write_text(result.stdout+result.stderr)
 if result.returncode:raise RuntimeError('Profile acceptance failed; see console.log')
 rows=[json.loads(x.split('=',1)[1]) for x in result.stdout.splitlines() if x.startswith('PROFILE_RESULT=')];assert len(rows)==1 and rows[0]['status']=='PASS_PRIVATE_NAMESPACE'
 receipt=rows[0];receipt['inputs_sha256']={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in files.items()};receipt['remote_sha256']=hashlib.sha256(source.encode()).hexdigest();(out/'RESULT.json').write_text(json.dumps(receipt,indent=2)+'\n');print(receipt['status'])
if __name__=='__main__':main()
