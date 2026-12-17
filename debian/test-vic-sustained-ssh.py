#!/usr/bin/env python3
"""Explicit hardware experiment: opt-in SSH, strict host keys, bounded RAM-only run."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('host','identity','known-hosts','driver','probe','clip','output'):
        p.add_argument('--'+name,required=True)
    p.add_argument('--bilinear',action='store_true')
    p.add_argument('--nonidr-i',action='store_true',help='Only with the separately reviewed experimental DSO')
    p.add_argument('--mode',choices=('copy','no-download','copy2'),default='copy')
    p.add_argument('--frames',type=int,default=2304)
    p.add_argument('--repeats',type=int,default=49)
    p.add_argument('--run-on-shield',action='store_true',help='Required explicit hardware opt-in')
    a=p.parse_args()
    if not 48<=a.frames<=2304 or not 1<=a.repeats<=49:p.error('Invalid bounded frame/repeat count')
    if not a.run_on_shield:p.error('Hardware access requires --run-on-shield')
    if a.host.startswith('-') or not a.host or any(c.isspace() for c in a.host):p.error('Invalid SSH target')
    out=Path(a.output).resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh build output required')
    files={'probe':Path(a.probe).resolve(strict=True),'tegra_drv_video.so':Path(a.driver).resolve(strict=True),'clip.h264':Path(a.clip).resolve(strict=True)}
    for f in files.values():
        if not f.is_file() or not f.is_relative_to(ROOT/'build') or f.stat().st_size>(32 if f==files['clip.h264'] else 6)*1024*1024:p.error('Expected bounded regular build inputs')
    for f in (a.identity,a.known_hosts):
        if not Path(f).is_file():p.error('SSH identity and authenticated known_hosts required')
    out.mkdir(parents=True)
    remote=(ROOT/'debian/vic-sustained-hardware-check.py').read_text()
    command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',
             '-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,
             'sudo -n timeout --kill-after=3 210 python3 -u -c '+shlex.quote(remote)]
    payload={'files':{k:base64.b64encode(f.read_bytes()).decode() for k,f in files.items()},'bilinear':a.bilinear,'mode':a.mode,'frames':a.frames,'repeats':a.repeats,'nonidr_i':a.nonidr_i}
    try:
        run=subprocess.run(command,input=json.dumps(payload),capture_output=True,text=True,timeout=230)
    except subprocess.TimeoutExpired as e:
        (out/'FAILURE.txt').write_text('Host SSH timeout; remote timeout remains bounded.\n')
        raise RuntimeError('SSH timeout') from e
    (out/'console.log').write_text(run.stdout+run.stderr)
    if run.returncode:raise RuntimeError('Remote test failed; see console.log')
    results=[json.loads(x.split('=',1)[1]) for x in run.stdout.splitlines() if x.startswith('SUSTAINED_RESULT=')]
    if len(results)!=1 or results[0].get('status')!='PASS':raise RuntimeError('Missing successful result')
    result=results[0]
    result['inputs_sha256']={k:hashlib.sha256(f.read_bytes()).hexdigest() for k,f in files.items()}
    result['remote_check_sha256']=hashlib.sha256(remote.encode()).hexdigest()
    (out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    for r in result['rows']:print(r['frames'],r['end_to_end_fps'],'fps')
if __name__=='__main__':main()
