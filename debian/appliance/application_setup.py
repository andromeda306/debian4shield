#!/usr/bin/python3
"""Idempotent application defaults; preserve explicit configuration and identity.

This is first-boot preparation, not a database migration or atomic OS updater.
"""
import argparse,json,os,pwd,tempfile,xml.etree.ElementTree as ET
from pathlib import Path
DEFAULTS={'HardwareAccelerationType':'none','EnableHardwareEncoding':'false','EncoderPreset':'ultrafast','EncodingThreadCount':'4','EnableTonemapping':'false','EnableVppTonemapping':'false','TranscodingTempPath':'/var/cache/jellyfin/transcodes'}

def target(root,name):
 path=root/name
 if path.is_symlink() or not path.resolve().is_relative_to(root):raise ValueError('Redirected configuration/state path')
 return path

def atomic_write(path,data,mode,owner):
 path.parent.mkdir(parents=True,exist_ok=True)
 fd,name=tempfile.mkstemp(prefix='.shield-default-',dir=path.parent)
 try:
  with os.fdopen(fd,'wb') as output:
   output.write(data);output.flush();os.fchmod(output.fileno(),mode);os.fchown(output.fileno(),*owner);os.fsync(output.fileno())
  os.replace(name,path)
  directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
  try:os.fsync(directory)
  finally:os.close(directory)
 finally:
  if os.path.exists(name):os.unlink(name)

def prepare(root,version,owner,allow_system=False):
 root=root.resolve(strict=True)
 if root==Path('/') and not allow_system:raise ValueError('Running system requires explicit --boot')
 encoding=target(root,'etc/jellyfin/encoding.xml');logging=target(root,'etc/jellyfin/logging.json');state=target(root,'var/lib/shield/appliance-setup.json')
 for path in (encoding,logging):
  if path.exists() and (not path.is_file() or path.stat().st_size>1024**2):raise ValueError('Invalid/oversized application configuration')
 # Parse both before writing either. Never repair malformed operator data silently.
 tree=ET.fromstring(encoding.read_bytes()) if encoding.exists() else ET.Element('EncodingOptions')
 if tree.tag!='EncodingOptions':raise ValueError('Unexpected Jellyfin encoding schema')
 config=json.loads(logging.read_bytes()) if logging.exists() else {}
 if not isinstance(config,dict):raise ValueError('Unexpected logging schema')
 changed=[];encoding_changed=False
 for name,value in DEFAULTS.items():
  if tree.find(name) is None:ET.SubElement(tree,name).text=value;encoding_changed=True
 flat=any(key.casefold()=='ffmpeg:imgextractperftradeoff' for key in config)
 section=next((key for key in config if key.casefold()=='ffmpeg'),'FFmpeg');options=config.get(section,{})
 if not isinstance(options,dict):raise ValueError('Unexpected FFmpeg configuration schema')
 logging_changed=not flat and not any(key.casefold()=='imgextractperftradeoff' for key in options)
 if logging_changed:config.setdefault(section,{})['imgExtractPerfTradeoff']=True
 for path,data,write in ((encoding,ET.tostring(tree,encoding='utf-8',xml_declaration=True),encoding_changed),(logging,(json.dumps(config,indent=2)+'\n').encode(),logging_changed)):
  if write:
   old=path.stat() if path.exists() else None
   atomic_write(path,data,old.st_mode&0o777 if old else 0o640,(old.st_uid,old.st_gid) if old else owner);changed.append(str(path.relative_to(root)))
 record={'schema':1,'version':version,'defaults_checked':True,'database_migrations_performed':False}
 encoded=(json.dumps(record,indent=2)+'\n').encode()
 if not state.exists() or state.read_bytes()!=encoded:atomic_write(state,encoded,0o600,(os.geteuid(),os.getegid()))
 return dict(status='PASS_APPLICATION_DEFAULTS',changed=changed,version=version,database_migrations_performed=False)

def main():
 parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group(required=True);group.add_argument('--boot',action='store_true');group.add_argument('--root',type=Path);args=parser.parse_args()
 root=Path('/') if args.boot else args.root
 if args.boot and os.geteuid()!=0:parser.error('Boot preparation requires root')
 account=pwd.getpwnam('jellyfin') if args.boot else None
 metadata=json.loads((root/'usr/lib/shield/appliance-release.json').read_bytes())
 print(json.dumps(prepare(root,metadata['version'],(account.pw_uid,account.pw_gid) if account else (os.geteuid(),os.getegid()),allow_system=args.boot)))
if __name__=='__main__':main()
