#!/usr/bin/env python3
"""Opt-in CPU-only HDR neutral-patch smoke; never enables GPU HDR/Jellyfin settings."""
import argparse,array,base64,hashlib,json,shlex,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FILTERS={
 'zscale':'zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0:peak=100,zscale=t=bt709:m=bt709:range=full,format=yuv420p',
 'tonemapx':'tonemapx=tonemap=bt2390:desat=0:peak=100:t=bt709:m=bt709:p=bt709:format=yuv420p:range=full',
 'tonemapx-hable':'tonemapx=tonemap=hable:desat=0:peak=100:t=bt709:m=bt709:p=bt709:format=yuv420p:range=full',
}
def fixture():
 nits=[0,1,10,100,1000,10000]
 def pq(n):
  p=(n/10000)**(2610/16384)
  return ((3424/4096+(2413/128)*p)/(1+(2392/128)*p))**(2523/32)
 codes=[round(64+876*pq(n)) for n in nits]
 samples=array.array('H',[codes[x//32] for x in range(192)]*192+[512]*(192*192//2))
 if __import__('sys').byteorder!='little':samples.byteswap()
 return samples.tobytes(),codes,nits
REMOTE=r'''

import base64,json,pathlib,tempfile,subprocess,hashlib
r=json.load(__import__('sys').stdin);data=base64.b64decode(r['data']);assert len(data)==110592
before=subprocess.check_output(['dmesg','--color=never'])
with tempfile.TemporaryDirectory(prefix='shield-hdr-cpu-',dir='/run') as t:
 p=pathlib.Path(t);p.chmod(0o755);(p/'input.yuv').write_bytes(data)
 command=['systemd-run','--wait','--pipe','--collect','--unit=shield-hdr-cpu-reference','--property=User=shield','--property=NoNewPrivileges=yes','--property=PrivateNetwork=yes','--property=MemoryMax=256M','--property=MemorySwapMax=0','--property=RuntimeMaxSec=15','--property=LimitCORE=0','/usr/lib/jellyfin-ffmpeg/ffmpeg','-nostdin','-hide_banner','-v','error','-threads','1','-f','rawvideo','-pixel_format','yuv420p10le','-video_size','192x192','-i',str(p/'input.yuv'),'-filter_threads','1','-vf','setparams=range=limited:color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc,'+r['filter'],'-frames:v','1','-an','-f','rawvideo','-']
 done=subprocess.run(command,capture_output=True,timeout=20);raw=done.stdout;assert done.returncode==0 and len(raw)==55296,done.stderr[-1000:]
 y=[raw[96*192+16+i*32] for i in range(6)];uv=raw[192*192:];result=dict(status='PENDING_CPU_HDR_NEUTRAL_SMOKE',input_codes=r['codes'],nits=r['nits'],output_y=y,uv_min=min(uv),uv_max=max(uv),output_sha256=hashlib.sha256(raw).hexdigest(),kernel_unchanged=before==subprocess.check_output(['dmesg','--color=never']),gpu_used=False,scope='Synthetic neutral PQ patches only; no gamut/color/visual/conformance/performance proof')
 result['neutral_smoke_passed']=y==sorted(y) and y[0]<=2 and y[-1]>=250 and min(uv)>=127 and max(uv)<=129
result['status']='PASS_CPU_HDR_NEUTRAL_SMOKE' if result['neutral_smoke_passed'] and result['kernel_unchanged'] else 'FAIL_CPU_HDR_NEUTRAL_SMOKE'
print(json.dumps(result))

'''

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('host','identity','known-hosts','output'):p.add_argument('--'+name,required=True)
 p.add_argument('--implementation',choices=FILTERS,default='zscale');p.add_argument('--run-on-shield',action='store_true');a=p.parse_args()
 if not a.run_on_shield:p.error('Live access requires --run-on-shield')
 if not a.host or a.host.startswith('-') or any(c.isspace() for c in a.host):p.error('Invalid SSH target')
 out=Path(a.output).resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh build evidence directory required')
 data,codes,nits=fixture();out.mkdir(parents=True)
 request=dict(data=base64.b64encode(data).decode(),codes=codes,nits=nits,filter=FILTERS[a.implementation])
 command=['ssh','-o','BatchMode=yes','-o','ConnectTimeout=8','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=2 25 python3 -c '+shlex.quote(REMOTE)]
 r=subprocess.run(command,input=json.dumps(request),text=True,capture_output=True,timeout=35)
 (out/'console.log').write_text(r.stdout+r.stderr)
 if r.returncode:raise RuntimeError('Remote CPU smoke failed; see console.log')
 result=json.loads(r.stdout);result.update(implementation=a.implementation,input_sha256=hashlib.sha256(data).hexdigest(),filter=FILTERS[a.implementation])
 (out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
 if result['status']!='PASS_CPU_HDR_NEUTRAL_SMOKE':raise SystemExit(1)
if __name__=='__main__':main()
