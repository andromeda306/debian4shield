#!/usr/bin/env python3
"""Install only the optional versioned /opt HEVC package; never change Jellyfin settings."""
import argparse,base64,hashlib,json,shlex,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REMOTE=r'''
import base64,hashlib,json,os,pathlib,shutil,sys,tarfile,tempfile
P=pathlib.Path;r=json.load(sys.stdin)
assert os.geteuid()==0 and os.uname().release=='7.3.3-shield-vic-test'
assert shutil.disk_usage('/').free>2*1024*1024*1024+32*1024*1024
assert P('/opt').is_dir() and P('/opt').resolve()==P('/opt')
data=base64.b64decode(r['archive'],validate=True);assert len(data)<16*1024*1024 and hashlib.sha256(data).hexdigest()==r['sha256']
version=P('/opt')/('shield-hevc-'+r['sha256'][:12]);link=P('/opt/shield-hevc')
previous=P('/opt')/('shield-hevc-'+r['previous'][:12]) if r['previous'] else None
if link.exists() or link.is_symlink():
 assert link.is_symlink() and link.lstat().st_uid==0
 assert link.resolve()==version or (previous and previous.is_dir() and link.resolve()==previous),'Existing installation differs; expected previous archive hash required'
with tempfile.TemporaryDirectory(prefix='shield-hevc-install-',dir='/tmp') as temporary:
 p=P(temporary);archive=p/'addon.tar.gz';archive.write_bytes(data)
 with tarfile.open(archive) as tar:
  members=tar.getmembers();assert len(members)<64 and sum(x.size for x in members)<32*1024*1024
  for item in members:
   path=pathlib.PurePosixPath(item.name)
   assert not path.is_absolute() and '..' not in path.parts and (item.isfile() or item.isdir()) and not item.mode&0o7000
   assert item.name in ('opt','opt/shield-hevc') or item.name.startswith('opt/shield-hevc/')
  tar.extractall(p/'root',filter='data')
 source=p/'root/opt/shield-hevc';manifest=json.loads((source/'manifest.json').read_text())
 assert not manifest['default_service_changed'] and not manifest['identities_included']
 expected=set(manifest['files'])|{'manifest.json'}
 assert {str(x.relative_to(source)) for x in source.rglob('*') if x.is_file()}==expected
 for name,sha in manifest['files'].items():
  path=pathlib.PurePosixPath(name);assert not path.is_absolute() and '..' not in path.parts
  assert hashlib.sha256((source/name).read_bytes()).hexdigest()==sha
 if version.exists():
  assert version.is_dir() and not version.is_symlink()
  assert (version/'manifest.json').read_bytes()==(source/'manifest.json').read_bytes()
  for name,sha in manifest['files'].items():assert hashlib.sha256((version/name).read_bytes()).hexdigest()==sha
 else:shutil.copytree(source,version)
 if not link.is_symlink():link.symlink_to(version.name)
 elif link.resolve()!=version:
  assert previous and link.resolve()==previous
  temporary_link=P('/opt')/('.shield-hevc-'+r['sha256'][:12]);assert not temporary_link.exists() and not temporary_link.is_symlink()
  temporary_link.symlink_to(version.name)
  try:temporary_link.replace(link)
  finally:
   if temporary_link.is_symlink():temporary_link.unlink()
print('INSTALL_RESULT='+json.dumps(dict(status='INSTALLED_OPTIONAL_HEVC_RUNTIME',path=str(link),version_path=str(version),archive_sha256=r['sha256'],jellyfin_configuration_changed=False,default_ffmpeg_changed=False)),flush=True)
'''
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('host','identity','known-hosts','archive','output'):p.add_argument('--'+key,required=True)
 p.add_argument('--install-on-shield',action='store_true');p.add_argument('--replace-link-from',default='');a=p.parse_args()
 if a.replace_link_from and (len(a.replace_link_from)!=64 or any(c not in '0123456789abcdef' for c in a.replace_link_from)):p.error('Previous archive SHA256 required')
 if not a.install_on_shield:p.error('Installation requires --install-on-shield')
 if not a.host or a.host.startswith('-') or any(c.isspace() for c in a.host):p.error('Invalid SSH target')
 archive=Path(a.archive).resolve(strict=True);out=Path(a.output).resolve()
 if not archive.is_relative_to(ROOT/'build') or not out.is_relative_to(ROOT/'build') or out.exists() or archive.stat().st_size>=16*1024*1024:p.error('Build archive and fresh output required')
 digest=hashlib.sha256(archive.read_bytes()).hexdigest()
 if (archive.parent/'SHA256SUMS').read_text().split()[0]!=digest:p.error('Archive checksum mismatch')
 out.mkdir(parents=True);command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','UserKnownHostsFile='+str(Path(a.known_hosts).resolve()),'-i',str(Path(a.identity).resolve()),a.host,'sudo -n timeout --kill-after=5 60 python3 -u -c '+shlex.quote(REMOTE)]
 result=subprocess.run(command,input=json.dumps(dict(archive=base64.b64encode(archive.read_bytes()).decode(),sha256=digest,previous=a.replace_link_from)),capture_output=True,text=True,timeout=75);(out/'console.log').write_text(result.stdout+result.stderr)
 rows=[json.loads(x.split('=',1)[1]) for x in result.stdout.splitlines() if x.startswith('INSTALL_RESULT=')]
 if result.returncode or len(rows)!=1:raise RuntimeError('Installation refused/failed; see console.log')
 (out/'RESULT.json').write_text(json.dumps(rows[0],indent=2)+'\n');print(rows[0]['status'])
if __name__=='__main__':main()
