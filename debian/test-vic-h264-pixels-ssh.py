#!/usr/bin/env python3
"""Explicit SSH-only CPU/NVDEC streamed hash comparison; no implicit hardware use."""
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
    for name in ('host','identity','known-hosts','driver','clip','output'):p.add_argument('--'+name,required=True)
    p.add_argument('--run-on-shield',action='store_true')
    a=p.parse_args()
    if not a.run_on_shield:p.error('Hardware access requires --run-on-shield')
    if not a.host or a.host.startswith('-') or any(c.isspace() for c in a.host):p.error('Invalid SSH target')
    out=Path(a.output).resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh output under build required')
    files={'clip.h264':Path(a.clip).resolve(strict=True),'tegra_drv_video.so':Path(a.driver).resolve(strict=True)}
    for name,f in files.items():
        if not f.is_file() or not f.is_relative_to(ROOT/'build') or f.stat().st_size>(32 if name=='clip.h264' else 6)*1024*1024:p.error('Expected bounded regular build input')
    for f in (a.identity,a.known_hosts):
        if not Path(f).is_file():p.error('SSH identity and authenticated known_hosts required')
    out.mkdir(parents=True)
    remote=(ROOT/'debian/vic-h264-pixel-check.py').read_text()
    command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',
             '-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,
             'sudo -n timeout --kill-after=3 110 python3 -u -c '+shlex.quote(remote)]
    run=subprocess.run(command,input=json.dumps({k:base64.b64encode(f.read_bytes()).decode() for k,f in files.items()}),capture_output=True,text=True,timeout=130)
    (out/'console.log').write_text(run.stdout+run.stderr)
    if run.returncode:raise RuntimeError('Pixel comparison failed; see console.log')
    result=json.loads(run.stdout.strip().splitlines()[-1])
    if result.get('status')!='PASS':raise RuntimeError('Missing passing comparison')
    result['inputs_sha256']={k:hashlib.sha256(f.read_bytes()).hexdigest() for k,f in files.items()}
    result['remote_check_sha256']=hashlib.sha256(remote.encode()).hexdigest()
    (out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['scope'],result['rows'][0]['sha256'])
if __name__=='__main__':main()
