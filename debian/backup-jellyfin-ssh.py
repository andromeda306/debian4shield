#!/usr/bin/env python3
"""Private online Jellyfin SQLite/config backup and disposable restore check.

No service stop, live restore, media backup or reusable image modification.
Each database is an online SQLite snapshot; configuration must remain unchanged
through collection. Multi-database atomicity is not promised.
"""
import argparse,hashlib,json,os,shlex,sqlite3,subprocess,tarfile,tempfile
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parents[1]
REMOTE=r'''
import hashlib,json,os,pathlib,shutil,sqlite3,subprocess,sys,tarfile,tempfile,time
P=pathlib.Path;assert os.geteuid()==0
assert subprocess.run(['systemctl','is-active','--quiet','jellyfin']).returncode==0
sources=[P('/etc/default/jellyfin'),P('/etc/jellyfin'),P('/var/lib/jellyfin')]
files=[]
for source in sources:
 for p in ([source] if source.is_file() else source.rglob('*')):
  if '.cache' in p.parts:continue
  assert not p.is_symlink(),'Backup requires explicit review of symlinks'
  if p.is_file() and not p.name.endswith(('-wal','-shm','-journal')):files.append(p)
assert len(files)<4096 and sum(p.stat().st_size for p in files)<128*1024**2
config=[p for p in files if str(p).startswith('/etc/')]
def config_state():return {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in config}
before=config_state();deadline=time.monotonic()+90;databases=[]
with tempfile.TemporaryDirectory(prefix='shield-jellyfin-backup-',dir='/run') as temporary:
 root=P(temporary)
 for p in files:
  target=root/p.relative_to('/');target.parent.mkdir(parents=True,exist_ok=True)
  if p.suffix=='.db':
   def progress(*args):
    if time.monotonic()>deadline:raise TimeoutError('SQLite backup deadline')
   with sqlite3.connect('file:'+str(p)+'?mode=ro',uri=True,timeout=5) as source,sqlite3.connect(target) as destination:
    source.backup(destination,pages=256,progress=progress,sleep=.05)
    assert destination.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
   shutil.copystat(p,target);databases.append(str(p.relative_to('/')))
  else:shutil.copy2(p,target)
  identity=p.stat();os.chown(target,identity.st_uid,identity.st_gid)
  assert time.monotonic()<deadline
 assert databases and config_state()==before,'Configuration changed during backup; retry'
 for target in sorted(root.rglob('*')):
  if target.is_dir():
   original=P('/')/target.relative_to(root);identity=original.stat();shutil.copystat(original,target);os.chown(target,identity.st_uid,identity.st_gid)
 ownership={str(p.relative_to(root)):dict(uid=p.stat().st_uid,gid=p.stat().st_gid,mode=p.stat().st_mode&0o7777) for p in root.rglob('*')}
 metadata=dict(ownership=ownership,scope='Private config plus per-database online SQLite snapshot; no atomic multi-db guarantee',databases=databases,files=len(files),media_included=False,cache_included=False)
 (root/'BACKUP.json').write_text(json.dumps(metadata)+'\n')
 with tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz') as archive:
  for p in sorted(root.rglob('*')):
   archive.add(p,arcname=str(p.relative_to(root)),recursive=False)
'''
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('host','identity','known-hosts','output'):p.add_argument('--'+key,required=True)
 p.add_argument('--backup-live',action='store_true');a=p.parse_args()
 if not a.backup_live:p.error('Live access requires --backup-live')
 if a.host.startswith('-') or any(c.isspace() for c in a.host):p.error('Invalid SSH target')
 out=Path(a.output).resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh private output under build required')
 out.mkdir(mode=0o700,parents=True)
 cmd=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=5 110 python3 -c '+shlex.quote(REMOTE)]
 result=subprocess.run(cmd,capture_output=True,timeout=125)
 if result.returncode or not 0<len(result.stdout)<128*1024**2:raise RuntimeError('Private backup failed: '+result.stderr.decode(errors='replace')[-500:])
 archive=out/'jellyfin-private.tar.gz';archive.write_bytes(result.stdout);archive.chmod(0o600)
 with tempfile.TemporaryDirectory(prefix='restore-check-',dir=out) as temporary:
  stage=Path(temporary)
  with tarfile.open(archive) as tar:
   members=tar.getmembers()
   if len(members)>4096 or sum(m.size for m in members)>128*1024**2:raise ValueError('Oversized backup')
   for member in members:
    name=PurePosixPath(member.name)
    if name.is_absolute() or '..' in name.parts or not (member.isfile() or member.isdir()) or not (member.name in ('etc','etc/default','etc/jellyfin','var','var/lib','var/lib/jellyfin','BACKUP.json') or member.name=='etc/default/jellyfin' or member.name.startswith(('etc/jellyfin/','var/lib/jellyfin/'))):raise ValueError('Unexpected backup member')
   tar.extractall(stage,filter='data')
  metadata=json.loads((stage/'BACKUP.json').read_text());assert metadata['databases']
  archived={m.name:m for m in members}
  for name,identity in metadata['ownership'].items():
   item=archived[name];assert (item.uid,item.gid,item.mode)==(identity['uid'],identity['gid'],identity['mode']), 'Ownership/mode changed in backup'
  for name in metadata['databases']:
   database=(stage/name).resolve();assert database.is_relative_to(stage)
   with sqlite3.connect('file:'+str(database)+'?mode=ro',uri=True) as connection:
    assert connection.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
  assert (stage/'etc/jellyfin/system.xml').is_file() and (stage/'etc/jellyfin/encoding.xml').is_file()
 receipt=dict(status='PASS_PRIVATE_ONLINE_BACKUP_AND_DISPOSABLE_RESTORE',sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),bytes=archive.stat().st_size,databases=len(metadata['databases']),files=metadata['files'],live_service_stopped=False,live_restore_performed=False,archive_ownership_checked=True,private_material=True)
 (out/'RESULT.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))
if __name__=='__main__':main()
