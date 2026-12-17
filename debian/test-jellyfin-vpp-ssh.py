#!/usr/bin/env python3
"""Opt-in private Jellyfin HLS test. Never enables the production service."""
import argparse,base64,hashlib,json,re,shlex,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('host','identity','known-hosts','driver','clip','output'):p.add_argument('--'+name,required=True)
 p.add_argument('--hevc-fixtures',type=Path,help='Verified synthetic Main/Main10 fixture directory');p.add_argument('--sessions',action='store_true',help='Start/midway/backward/stop/restart API test');p.add_argument('--run-on-shield',action='store_true');a=p.parse_args()
 if not a.run_on_shield:p.error('Hardware access requires --run-on-shield')
 if not a.host or a.host.startswith('-') or any(c.isspace() for c in a.host):p.error('Invalid SSH target')
 out=Path(a.output).resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh output under build required')
 files={'sample.mp4':Path(a.clip).resolve(strict=True),'tegra_drv_video.so':Path(a.driver).resolve(strict=True)}
 hevc=[]
 if a.hevc_fixtures:
  folder=a.hevc_fixtures.resolve(strict=True)
  if not folder.is_relative_to(ROOT/'build'):p.error('HEVC fixtures must be build artifacts')
  receipt=json.loads((folder/'FIXTURES.json').read_text())
  if receipt.get('status')!='PASS_CPU_FIXTURES_ONLY':p.error('Unverified HEVC fixtures')
  for row in receipt['rows']:
   bits=row['bits'];name='hevc-main'+str(bits)+'.mp4';source=folder/name
   if bits not in (8,10) or row['video']!=name or source.stat().st_size>1024*1024 or hashlib.sha256(source.read_bytes()).hexdigest()!=row['video_sha256']:p.error('Invalid HEVC fixture')
   files[name]=source;hevc.append({key:row[key] for key in ('bits','video_sha256','decoded_sha256','decoded_bytes')})
  if sorted(x['bits'] for x in hevc)!=[8,10]:p.error('Main and Main10 fixtures required')
 for name,f in files.items():
  if not f.is_file() or not f.is_relative_to(ROOT/'build') or f.stat().st_size>(32 if name=='sample.mp4' else 8)*1024*1024:p.error('Bounded regular build inputs required')
 for name in ('identity','known_hosts'):
  if not Path(getattr(a,name)).is_file():p.error('Identity and authenticated known_hosts required')
 remote=(ROOT/'debian/jellyfin/hardware-check.py').read_text()
 api=(ROOT/'debian/jellyfin/metadata_ready.py').read_text()+'\n'+(ROOT/'debian/jellyfin/vpp-api-client.py').read_text()
 launcher=(ROOT/'debian/jellyfin/vpp-launcher.py').read_text()
 payload={'files':{k:base64.b64encode(f.read_bytes()).decode() for k,f in files.items()},'api_client':api,'launcher':launcher,'session_test':a.sessions,'hevc_test':hevc}
 command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=5 390 python3 -u -c '+shlex.quote(remote)]
 out.mkdir(parents=True)
 run=subprocess.run(command,input=json.dumps(payload),capture_output=True,text=True,timeout=410)
 (out/'console.log').write_text(run.stdout+run.stderr)
 evidence={'inputs_sha256':{k:hashlib.sha256(f.read_bytes()).hexdigest() for k,f in files.items()},'controller_sha256':hashlib.sha256(remote.encode()).hexdigest(),'client_sha256':hashlib.sha256(api.encode()).hexdigest(),'launcher_sha256':hashlib.sha256(launcher.encode()).hexdigest(),'exit_code':run.returncode}
 for name,marker in [('hls_received','LAB_HLS_RECEIVED=true'),('cleanup','LAB_CLEANED=true'),('vpp_cpu_image','VPP_FAST_DOWNLOAD width=1920 height=1080 workers=2 cpu_image=1'),('nvdec','NVDEC_STATUS correct=32400 expected=32400 errors=0')]:evidence[name]=marker in run.stdout
 evidence['session_test']=a.sessions
 evidence['session_events']=[json.loads(x.split('=',1)[1]) for x in run.stdout.splitlines() if x.startswith('LAB_SESSION=')]
 evidence['probes']=[json.loads(x.split('=',1)[1]) for x in run.stdout.splitlines() if x.startswith('LAB_PROBE=')]
 statuses=re.findall(r'NVDEC_STATUS correct=(\d+) expected=(\d+) errors=(\d+) status=([0-9a-f]+) slice=([0-9a-f]+)',run.stdout)
 evidence['captured_nvdec_statuses']=len(statuses)
 evidence['all_captured_nvdec_correct']=bool(statuses) and all(x==y=='32400' and z=='0' and int(status,16)==int(slice_status,16)==0 for x,y,z,status,slice_status in statuses)
 evidence['transcodes']=[json.loads(x.split('=',1)[1]) for x in run.stdout.splitlines() if x.startswith('LAB_TRANSCODE=')]
 expected_events=[('cancel',0,1,0),('start',0,2,0),('forward',12,2,0),('backward',4,2,0),('restart',0,2,0)]
 observed=[(x['event'],x['offset_seconds'],x['segments'],x['workers_after_stop']) for x in evidence['session_events']]
 evidence['session_sequence_verified']=not a.sessions or (observed==expected_events and evidence['session_events'][0]['workers_before_stop']>0 and sorted(x['seek_seconds'] for x in evidence['transcodes'])==[0,0,0,4,12] and all(x['adapter'] and x['scale_1080'] for x in evidence['transcodes']))
 evidence['hevc_cpu']=[json.loads(x.split('=',1)[1]) for x in run.stdout.splitlines() if x.startswith('LAB_HEVC_CPU=')]
 evidence['hevc_delivery']=[json.loads(x.split('=',1)[1]) for x in run.stdout.splitlines() if x.startswith('LAB_HEVC_DELIVERY=')]
 evidence['hevc_baseline_verified']=not hevc or (sorted(x['bits'] for x in evidence['hevc_cpu'])==[8,10] and sorted(x['bits'] for x in evidence['hevc_delivery'])==[8,10] and all(x['range_status']==206 and x['encoding_workers']==0 for x in evidence['hevc_delivery']))
 evidence['status']='PASS' if run.returncode==0 and all(evidence[k] for k in ('hls_received','cleanup','vpp_cpu_image','nvdec','all_captured_nvdec_correct')) and len(evidence['probes'])>=(9 if a.sessions else 2) and evidence['session_sequence_verified'] and evidence['hevc_baseline_verified'] else 'FAIL'
 evidence['scope']='bounded isolated Jellyfin HLS with GPU decode/VIC and CPU H264 encode; no production configuration change'
 (out/'RESULT.json').write_text(json.dumps(evidence,indent=2)+'\n')
 if evidence['status']!='PASS':raise RuntimeError('Acceptance failed; inspect private console.log and RESULT.json')
 print('PASS isolated Jellyfin HLS; no production enablement')
if __name__=='__main__':main()
