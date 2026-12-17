#!/usr/bin/env python3
"""Bounded read-only host-side soak monitor; never reboots or starts workloads.

Requires explicit access, fresh build output, a verified SSH host key and an
awake host. Normal runs last24/72 hours, one sample/minute. --smoke-check takes
only two samples and cannot produce a soak PASS. Shield writes are limited to
ordinary SSH/journal accounting; evidence stays on the host with a20MiB cap.
"""
import argparse,datetime,json,os,shlex,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
STORAGE_PATTERN = (
    r'EXT4-fs.*(?:recovery|recovering journal|journal replay|error|aborted)'
    r'|(?:mmc[0-9]+|mmcblk[0-9]+(?:p[0-9]+)?)[: ].*(?:error|timeout|timed out)'
    r'|(?:buffer )?I/O error'
    r'|JBD2.*(?:abort|error)'
)
REMOTE='STORAGE_PATTERN = '+repr(STORAGE_PATTERN)+'\n'+r'''
import hashlib,json,os,pathlib,re,subprocess,time,urllib.request
P=pathlib.Path
root_stat = os.statvfs('/')
root_dev = os.stat('/').st_dev
root_block = P(f'/sys/dev/block/{os.major(root_dev)}:{os.minor(root_dev)}').resolve(strict=True)
r={'boot_token':hashlib.sha256(P('/proc/sys/kernel/random/boot_id').read_bytes()).hexdigest(),'kernel':os.uname().release,'uptime_seconds':float(P('/proc/uptime').read_text().split()[0]),'root_free_bytes':root_stat.f_bavail*root_stat.f_frsize,'temperatures_millicelsius':[int(p.read_text()) for p in P('/sys/class/thermal').glob('thermal_zone*/temp')]}
r['root_block'] = root_block.name
r['root_writable'] = not (root_stat.f_flag & os.ST_RDONLY)
r['units']={}
for name in ('jellyfin','shield-web-console','darcy-thermal-guard','shield-storage-guard.timer'):
 lines=subprocess.check_output(['systemctl','show',name,'-p','ActiveState','-p','NRestarts','-p','MemoryCurrent'],text=True,timeout=3).splitlines();r['units'][name]=dict(x.split('=',1) for x in lines)
r['failed_units']=subprocess.check_output(['systemctl','--failed','--no-legend','--plain'],text=True,timeout=3).strip().splitlines()[:8]
r['journal_allocated_bytes'] = 0
for base in ('/var/log/journal', '/run/log/journal'):
 for path in P(base).rglob('*.journal*'):
  try:
   r['journal_allocated_bytes'] += path.stat().st_blocks * 512
  except FileNotFoundError:
   # Journald may rotate or vacuum after the directory is read.
   pass
log=subprocess.check_output(['dmesg','--color=never'],text=True,timeout=3)
r['gpu_fault_messages']=len([line for line in log.splitlines() if re.search(r'(nvdec|host1x|vic|smmu|gpu).*(fault|timed out|timeout|error)',line,re.I)])
r['storage_fault_messages'] = sum(bool(re.search(STORAGE_PATTERN, line, re.I))
                                  for line in log.splitlines())
start=time.monotonic()
try:r['jellyfin_http']=urllib.request.urlopen('http://127.0.0.1:8096/System/Info/Public',timeout=4).status
except Exception:r['jellyfin_http']=0
r['http_seconds']=time.monotonic()-start
print(json.dumps(r))
'''
def assess(record,baseline=None):
    if 'error' in record:return ['SSH/sample unavailable']
    errors=[]
    if not record['root_writable']:errors.append('Root filesystem is read-only')
    if baseline and record['root_block']!=baseline['root_block']:errors.append('Root block device changed')
    if record['storage_fault_messages']:errors.append('Kernel storage errors or journal replay')
    if record['root_free_bytes']<2*1024**3:errors.append('Root below2GiB restart reserve')
    temperatures=record['temperatures_millicelsius']
    if not temperatures or max(temperatures)>=65000:errors.append('Thermal bound/sensor failure')
    for name,unit in record['units'].items():
        if unit.get('ActiveState')!='active':errors.append(name+' inactive')
        if baseline and int(unit.get('NRestarts','0'))>int(baseline['units'][name].get('NRestarts','0')):errors.append(name+' restarted')
    if record['failed_units']:errors.append('Failed systemd units')
    if record['journal_allocated_bytes']>192*1024**2:errors.append('Journal budget exceeded')
    if record['gpu_fault_messages']:errors.append('Kernel GPU fault messages present')
    if record['jellyfin_http']!=200:errors.append('Jellyfin HTTP unavailable')
    if baseline and (record['kernel']!=baseline['kernel'] or record.get('boot_token')!=baseline.get('boot_token') or record['uptime_seconds']<baseline['uptime_seconds']):errors.append('Reboot/kernel changed')
    return errors

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('host','identity','known-hosts','output'):p.add_argument('--'+key,required=True)
    p.add_argument('--hours',type=int,choices=(24,72),default=24);p.add_argument('--smoke-check',action='store_true');p.add_argument('--monitor-shield',action='store_true');a=p.parse_args()
    if not a.monitor_shield:p.error('Live access requires --monitor-shield')
    if a.host.startswith('-') or any(c.isspace() for c in a.host):p.error('Invalid SSH target')
    out=Path(a.output).resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh host build output required')
    out.mkdir(mode=0o700,parents=True)
    duration=2 if a.smoke_check else a.hours*3600;interval=1 if a.smoke_check else 60
    command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=2 15 python3 -c '+shlex.quote(REMOTE)]
    started=time.monotonic();deadline=started+duration;baseline=None;previous=None;previous_wall=None;count=0;bad=0;maximum_bytes=20*1024**2
    with (out/'samples.jsonl').open('w') as log:
        while time.monotonic()<deadline:
            wall=time.time()
            try:
                result=subprocess.run(command,capture_output=True,text=True,timeout=20)
                if result.returncode or len(result.stdout)>16384:raise RuntimeError('SSH/sample failed')
                record=json.loads(result.stdout);alerts=assess(record,baseline)
                if previous and record['uptime_seconds']<previous['uptime_seconds']:alerts.append('Uptime decreased')
                if baseline is None:baseline=record
                previous=record
            except (OSError,ValueError,KeyError,subprocess.SubprocessError,RuntimeError) as error:record={'error':type(error).__name__};alerts=['SSH/sample unavailable']
            if previous_wall is not None and wall-previous_wall>interval*2+20:alerts.append('Sampling gap/host sleep')
            previous_wall=wall;record.update(host_time=datetime.datetime.now(datetime.timezone.utc).isoformat(),alerts=alerts)
            encoded=json.dumps(record,sort_keys=True)+'\n'
            if len(encoded)>4096 or log.tell()+len(encoded)>maximum_bytes:raise RuntimeError('Evidence size cap reached')
            log.write(encoded);log.flush();os.fsync(log.fileno());count+=1;bad+=bool(alerts)
            if a.smoke_check and count==2:break
            remaining=deadline-time.monotonic()
            wait=started+count*interval-time.monotonic()
            if remaining>0 and wait>0:time.sleep(min(wait,remaining))
    adequate=count>=2 if a.smoke_check else count>=duration//interval*.95
    status=('PASS_MONITOR_SMOKE' if a.smoke_check else 'PASS_BOUNDED_SOAK') if adequate and not bad else 'FAIL_MONITOR_HEALTH_OR_COVERAGE'
    receipt=dict(status=status,samples=count,unhealthy_samples=bad,elapsed_seconds=time.monotonic()-started,requested_hours=None if a.smoke_check else a.hours,soak_acceptance=not a.smoke_check and status=='PASS_BOUNDED_SOAK',remote_reboots_or_workloads_started=False,evidence_cap_bytes=maximum_bytes)
    (out/'RESULT.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))
    if status.startswith('FAIL'):raise SystemExit(1)
if __name__=='__main__':main()
