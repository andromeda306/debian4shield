#!/usr/bin/env python3
"""Explicit hardware test of isolated FFmpeg; never installs the candidate."""
import argparse,base64,hashlib,json,re,shlex,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('host','identity','known-hosts','driver','clip','output'):p.add_argument('--'+key,required=True)
 p.add_argument('--ffmpeg')
 p.add_argument('--fast-download',action='store_true')
 p.add_argument('--pipeline',choices=('bridge','standard'),default='bridge')
 p.add_argument('--stage',choices=('encode','benchmark','session','seek','soak','full','quiet'),default='encode')
 p.add_argument('--run-on-shield',action='store_true');a=p.parse_args()
 if not a.run_on_shield:p.error('Hardware access requires --run-on-shield')
 if a.stage in ('session','seek','soak','full','quiet') and (a.pipeline!='standard' or not a.fast_download):p.error('Container stages require standard VPP and fast download')
 if a.fast_download and a.pipeline!='standard':p.error('Fast download requires standard VPP pipeline')
 if not a.host or a.host.startswith('-') or any(x.isspace() for x in a.host):p.error('Invalid SSH target')
 out=Path(a.output).resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh output under build required')
 clip_name='clip.mp4' if a.stage in ('session','seek','soak','full') else 'clip.h264'
 files={'tegra_drv_video.so':Path(a.driver).resolve(strict=True),clip_name:Path(a.clip).resolve(strict=True)}
 if a.pipeline=='bridge':
  if not a.ffmpeg:p.error('Bridge pipeline requires --ffmpeg')
  files['ffmpeg']=Path(a.ffmpeg).resolve(strict=True)
 for name,f in files.items():
  if not f.is_file() or not f.is_relative_to(ROOT/'build') or f.stat().st_size>(160 if a.stage=='full' and name=='clip.mp4' else 32 if name in ('clip.h264','clip.mp4') else 8)*1024*1024:p.error('Bounded regular build inputs required')
 if clip_name=='clip.mp4':
  with files[clip_name].open('rb') as fixture:
   if fixture.read(8)[4:8]!=b'ftyp':p.error('Container stages require an MP4 fixture')
 for f in (a.identity,a.known_hosts):
  if not Path(f).is_file():p.error('SSH identity and authenticated known_hosts required')
 remote=(ROOT/'debian/ffmpeg/hardware-check.py').read_text();out.mkdir(parents=True)
 command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=3 300 python3 -u -c '+shlex.quote(remote)]
 staged=None
 def digest(path):
  with path.open('rb') as source:return hashlib.file_digest(source,'sha256').hexdigest()
 payload={'stage':a.stage,'pipeline':a.pipeline,'fast_download':a.fast_download,'files':{k:base64.b64encode(f.read_bytes()).decode() for k,f in files.items() if not(a.stage=='full' and k==clip_name)}}
 try:
  if a.stage=='full':
   setup="import pathlib,subprocess,tempfile,os;assert subprocess.check_output(['findmnt','-n','-o','FSTYPE','/tmp'],text=True).strip()=='tmpfs';s=os.statvfs('/tmp');assert s.f_bavail*s.f_frsize>230*1024*1024;print(tempfile.mkdtemp(prefix='ffmpeg-full-fixture-',dir='/tmp'))"
   created=subprocess.check_output(command[:-1]+['python3 -c '+shlex.quote(setup)],text=True,timeout=20).strip()
   if not re.fullmatch(r'/tmp/ffmpeg-full-fixture-[A-Za-z0-9_]+',created):raise RuntimeError('Unexpected fixture directory')
   staged=created
   subprocess.run(['scp']+command[1:-2]+[str(files[clip_name]),a.host+':'+staged+'/clip.mp4'],check=True,timeout=90)
   payload['staged_fixture']={'path':staged+'/clip.mp4','bytes':files[clip_name].stat().st_size,'sha256':digest(files[clip_name])}
  run=subprocess.run(command,input=json.dumps(payload),capture_output=True,text=True,timeout=320)
 finally:
  if staged:
   cleanup=subprocess.run(command[:-1]+['rm -f -- '+shlex.quote(staged+'/clip.mp4')+' && rmdir -- '+shlex.quote(staged)],capture_output=True,text=True,timeout=20)
   (out/'fixture-cleanup.log').write_text(str(cleanup.returncode)+'\n'+cleanup.stdout+cleanup.stderr)
   if cleanup.returncode:raise RuntimeError('Fixture cleanup failed; inspect fixture-cleanup.log')
 (out/'console.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise RuntimeError('Hardware test failed; see console.log')
 results=[json.loads(line.split('=',1)[1]) for line in run.stdout.splitlines() if line.startswith('FFMPEG_RESULT=')]
 if len(results)!=1 or results[0].get('status')!='PASS':raise RuntimeError('No passing result')
 result=results[0];result['inputs_sha256']={k:digest(f) for k,f in files.items()};result['remote_check_sha256']=hashlib.sha256(remote.encode()).hexdigest();result['staged_fixture_cleanup_verified']=cleanup.returncode==0 if staged else None
 (out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
 for row in result['rows']:print(row['mode'],row['fps'],'fps')
if __name__=='__main__':main()
