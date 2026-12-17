"""Private offline state snapshots and compatibility-checked restore staging.

Never applies state to an installed OS or claims atomic cross-database updates.
"""
import hashlib,json,os,shutil,sqlite3,tempfile,time
from contextlib import closing
from pathlib import Path
from .appliance import ROOT,relative
from .appliance_account import account,check_mapping,admin_name
from .appliance_conffiles import baselines,plan

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def versions(root,packages):
 status=root/'var/lib/dpkg/status';result={}
 if status.exists():
  for stanza in status.read_text().split('\n\n'):
   values=dict(line.split(': ',1) for line in stanza.splitlines() if ': ' in line and not line.startswith(' '))
   if values.get('Package') in packages and values.get('Status')=='install ok installed':result[values['Package']]=values.get('Version')
 if set(result)!=set(packages) or not all(result.values()):raise ValueError('Application versions required for state compatibility')
 return result

def safe_file(root,path):
 if path.is_symlink() or not path.resolve().is_relative_to(root) or not path.is_file() or path.stat().st_mode&0o7000:raise ValueError('Unreviewed state path')
 return path

def jellyfin_identity(root, names):
 """Capture the service IDs needed to interpret Jellyfin file ownership."""
 if not any(name.startswith(('var/lib/jellyfin/', 'etc/jellyfin/')) for name in names):
  return None
 path=safe_file(root,root/'etc/passwd')
 if path.stat().st_size>4*1024**2:raise ValueError('Oversized offline passwd')
 rows=[line.split(':') for line in path.read_text().splitlines() if line.startswith('jellyfin:')]
 if len(rows)!=1 or len(rows[0])!=7:raise ValueError('Unique offline Jellyfin service account required')
 uid,gid=map(int,rows[0][2:4])
 if not (0<uid<65534 and 0<gid<65534):raise ValueError('Invalid Jellyfin service IDs')
 return dict(uid=uid,gid=gid)

def private_output(output):
 output=output.resolve()
 if not output.is_relative_to(ROOT/'build') or output.exists():raise ValueError('Fresh private build output required')
 output.parent.mkdir(parents=True,exist_ok=True)
 return output

def publish(stage,output):
 for path in stage.rglob('*'):
  if path.is_file():
   with path.open('rb') as source:os.fsync(source.fileno())
 for path in sorted([p for p in stage.rglob('*') if p.is_dir()]+[stage],key=lambda p:len(p.parts),reverse=True):
  fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
  try:os.fsync(fd)
  finally:os.close(fd)
 os.rename(stage,output)
 fd=os.open(output.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)

def collect(root,policy):
 files={}
 for name in policy['trees']:
  base=root/relative(name)
  if base.is_symlink():raise ValueError('Symlink state tree')
  if base.exists():
   for p in base.rglob('*'):
    if p.is_symlink() or not (p.is_dir() or p.is_file()):raise ValueError('Nonregular state entry')
    if p.is_file():files[str(p.relative_to(root))]=safe_file(root,p)
 for name in policy['files']:
  p=root/relative(name)
  if p.exists() or p.is_symlink():files[name]=safe_file(root,p)
 for pattern in policy['globs']:
  for p in root.glob(pattern):files[str(p.relative_to(root))]=safe_file(root,p)
 if policy.get('administrator_authorized_keys'):
  name=admin_name(root)
  if name:
   path=root/'home'/name/'.ssh/authorized_keys'
   if path.exists() or path.is_symlink():files[str(path.relative_to(root))]=safe_file(root,path)
 return files

def snapshot(root,output,policy):
 root=root.resolve(strict=True);output=private_output(output)
 if root==Path('/') or not root.is_relative_to(ROOT/'build') or output.is_relative_to(root):raise ValueError('Explicit offline build root required')
 app_versions=versions(root,policy['application_packages']);administrator=account(root);files=collect(root,policy)
 service_identity=jellyfin_identity(root,files)
 if len(files)>policy['max_files'] or sum(p.stat().st_size for p in files.values())>policy['max_bytes']:raise ValueError('State snapshot budget exceeded')
 before={name:sha(p) for name,p in files.items()};owners={name:dict(uid=p.stat().st_uid,gid=p.stat().st_gid,mode=p.stat().st_mode&0o777) for name,p in files.items()}
 with tempfile.TemporaryDirectory(prefix='.state-candidate-',dir=output.parent) as temporary:
  stage=Path(temporary);stage.chmod(0o700);payload=stage/'payload';payload.mkdir(mode=0o700)
  for name,p in files.items():
   target=payload/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
  databases=[]
  for name in list(files):
   target=payload/name
   if not target.exists():continue
   with target.open('rb') as f:header=f.read(16)
   if header==b'SQLite format 3\x00':
    descriptor,temporary_database=tempfile.mkstemp(prefix='.sqlite-normalized-',dir=stage);os.close(descriptor);normalized=Path(temporary_database)
    deadline=time.monotonic()+30
    def progress(*args):
     if time.monotonic()>deadline:raise TimeoutError('SQLite snapshot deadline')
    with closing(sqlite3.connect(target,timeout=5)) as source,closing(sqlite3.connect(normalized)) as dest:
     source.backup(dest,pages=256,progress=progress);checks=dest.execute('PRAGMA quick_check').fetchall()
     if checks!=[('ok',)]:raise ValueError('Invalid database snapshot')
    shutil.copystat(target,normalized);normalized.replace(target);databases.append(name)
    for suffix in ('-wal','-shm','-journal'):
     extra=Path(str(target)+suffix)
     if extra.exists():extra.unlink()
  if administrator!=account(root):raise ValueError('Offline administrator changed during snapshot')
  if service_identity!=jellyfin_identity(root,files):raise ValueError('Jellyfin service identity changed during snapshot')
  if before!={name:sha(p) for name,p in collect(root,policy).items()}:raise ValueError('Offline source changed during snapshot')
  if sum(p.stat().st_size for p in payload.rglob('*') if p.is_file())>policy['max_bytes']:raise ValueError('Normalized snapshot exceeds budget')
  inventory={str(p.relative_to(payload)):dict(sha256=sha(p),**owners[str(p.relative_to(payload))]) for p in payload.rglob('*') if p.is_file()}
  metadata=dict(schema=1,configuration_baselines=baselines(root,inventory),administrator=administrator,jellyfin_identity=service_identity,application_versions=app_versions,files=inventory,databases=databases,policy=policy,ownership_applied=False,pending=policy['pending'])
  (stage/'STATE.json').write_text(json.dumps(metadata,indent=2,sort_keys=True)+'\n');(stage/'STATE.json').chmod(0o600)
  publish(stage,output)
 return dict(status='PASS_PRIVATE_OFFLINE_STATE_SNAPSHOT',files=len(inventory),databases=len(databases),private_material=True,output=str(output),live_access=False)

def restore_stage(snapshot_dir,target_root,output):
 snapshot_dir=snapshot_dir.resolve(strict=True);target_root=target_root.resolve(strict=True);output=private_output(output)
 if not all(p.is_relative_to(ROOT/'build') for p in (snapshot_dir,target_root)) or output.is_relative_to(target_root) or output.is_relative_to(snapshot_dir):raise ValueError('Offline private build inputs required')
 record=snapshot_dir/'STATE.json'
 if record.is_symlink() or not record.is_file() or record.stat().st_size>4*1024**2:raise ValueError('Invalid state manifest')
 metadata=json.loads(record.read_bytes());policy=json.loads((ROOT/'debian/appliance/state-policy.json').read_text())
 if metadata['policy']!=policy:raise ValueError('State policy differs from reviewed policy')
 if metadata['schema']!=1 or versions(target_root,policy['application_packages'])!=metadata['application_versions']:raise ValueError('Application state version mismatch; migration required')
 check_mapping(metadata.get('administrator'),account(target_root))
 payload=snapshot_dir/'payload'
 if admin_name(payload)!=(metadata['administrator']['name'] if metadata.get('administrator') else None):raise ValueError('Administrator marker differs from account metadata')
 nodes=list(payload.rglob('*'))
 if payload.is_symlink() or any(p.is_symlink() or not (p.is_file() or p.is_dir()) for p in nodes):raise ValueError('Nonregular restore entry')
 actual={str(p.relative_to(payload)) for p in nodes if p.is_file()}
 if len(actual)>policy['max_files'] or sum(p.stat().st_size for p in nodes if p.is_file())>policy['max_bytes']:raise ValueError('Restore budget exceeded')
 if actual!=set(metadata['files']):raise ValueError('Snapshot inventory mismatch')
 if actual!=set(collect(payload,policy)):raise ValueError('Snapshot contains paths outside reviewed state policy')
 identity=jellyfin_identity(target_root,actual)
 if identity is not None and 'jellyfin_identity' not in metadata:
  raise ValueError('Snapshot lacks Jellyfin service identity; recreate from the offline source')
 if identity!=metadata.get('jellyfin_identity'):
  raise ValueError('Jellyfin service IDs differ; explicit ownership migration required')
 for name,entry in metadata['files'].items():
  path=payload/relative(name);safe_file(payload,path)
  if sha(path)!=entry['sha256']:raise ValueError('Snapshot file changed')
  if not (0<=entry['uid']<2**32 and 0<=entry['gid']<2**32 and 0<=entry['mode']<=0o777):raise ValueError('Invalid ownership metadata')
 keep_defaults=plan(metadata['files'],metadata.get('configuration_baselines',{}),target_root,baselines(target_root,metadata['files']))
 with tempfile.TemporaryDirectory(prefix='.restore-candidate-',dir=output.parent) as temporary:
  stage=Path(temporary);stage.chmod(0o700);shutil.copytree(payload,stage/'payload',symlinks=False)
  for name,entry in metadata['files'].items():
   if sha(stage/'payload'/name)!=entry['sha256']:raise ValueError('Snapshot changed during restore staging')
  for name,expected in keep_defaults.items():
   candidate=target_root/name
   if sha(candidate)!=expected:raise ValueError('Candidate configuration changed during staging')
   shutil.copy2(candidate,stage/'payload'/name)
   if sha(stage/'payload'/name)!=expected:raise ValueError('Candidate configuration changed during staging')
   metadata['files'][name]['sha256']=expected
   metadata['files'][name].update(mode=candidate.stat().st_mode&0o777,uid=candidate.stat().st_uid,gid=candidate.stat().st_gid)
  metadata['configuration_baselines']=baselines(target_root,metadata['files'])
  metadata['configuration_defaults_retained']=sorted(keep_defaults)
  metadata['source_snapshot_manifest_sha256']=sha(record)
  (stage/'STATE.json').write_text(json.dumps(metadata,indent=2,sort_keys=True)+'\n');(stage/'STATE.json').chmod(0o600)
  publish(stage,output)
 return dict(status='PASS_OFFLINE_RESTORE_STAGING',files=len(actual),candidate_defaults_retained=sorted(keep_defaults),application_versions_checked=True,installed_target_modified=False,ownership_applied=False,pending=metadata['pending'])
