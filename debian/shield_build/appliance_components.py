"""Hash-locked component imports. Only regular files enter package payloads."""
import hashlib,json,tarfile
from pathlib import Path,PurePosixPath

def sha(data):return hashlib.sha256(data).hexdigest()
def path(name):
 p=PurePosixPath(name)
 if p.is_absolute() or '..' in p.parts or str(p)!=name:raise ValueError('Unsafe archive path')
 return name

def regular_archive(archive):
 result={};total=0
 with tarfile.open(archive) as source:
  members=source.getmembers()
  if len(members)>4096:raise ValueError('Archive entry cap')
  for item in members:
   name=path(item.name.rstrip('/'))
   if item.isdir():continue
   if not item.isfile() or item.mode&0o7000 or item.size<0:raise ValueError('Unsupported archive member')
   total+=item.size
   if total>64*1024**2 or name in result:raise ValueError('Oversized/duplicate archive')
   if '__pycache__' in PurePosixPath(name).parts or name.endswith('.pyc'):raise ValueError('Compiled Python cache is not a release input')
   result[name]=(source.extractfile(item).read(),0o755 if item.mode&0o111 else 0o644)
 return result

def payload(archive,prefix,manifest):
 files={name.removeprefix(prefix+'/'):value for name,value in regular_archive(archive).items() if name.startswith(prefix+'/')}
 if manifest not in files:raise ValueError('Missing component manifest')
 record=json.loads(files[manifest][0]);expected=record['files'] if manifest=='manifest.json' else record
 if not isinstance(expected,dict):raise ValueError('Invalid component inventory')
 if set(files)!=set(expected)|{manifest}:raise ValueError('Component inventory mismatch')
 for name,digest in expected.items():
  path(name)
  if sha(files[name][0])!=digest:raise ValueError('Component file changed: '+name)
 for name,(data,_) in files.items():
  if data.startswith(b'\x7fELF') and (data[:6]!=b'\x7fELF\x02\x01' or int.from_bytes(data[18:20],'little')!=183):raise ValueError('Non-ARM64 component ELF')
 return files,record

def stage_console(artifacts,put,root):
 files,inventory=payload(artifacts['console'],'usr/local/lib/shield-web-console','FILES-SHA256.json')
 if json.loads(files['dependencies.lock.json'][0])!=json.loads((root/'debian/web-console/dependencies.lock.json').read_text()):raise ValueError('Console dependency lock changed')
 inputs={}
 sources={name:'debian/web-console/'+name for name in
          ('server.py','static/index.html','static/app.js','static/style.css')}
 sources['media_storage.py']='debian/overlay/usr/local/lib/shield/media_storage.py'
 for name,source in sources.items():
  data=(root/source).read_bytes()
  files[name]=(data,0o644)
  inventory[name]=inputs[source]=sha(data)
 files['FILES-SHA256.json']=((json.dumps(inventory,indent=2)+'\n').encode(),0o644)
 for name,(data,mode) in files.items():put('usr/lib/shield-web-console/'+name,data,mode)
 service=(root/'debian/web-console/shield-web-console.service').read_text().replace('/usr/local/lib/shield-web-console','/usr/lib/shield-web-console').replace('@ADMIN@','shield')
 put('usr/lib/systemd/system/shield-web-console.service',service.encode())
 put('usr/lib/systemd/system-preset/70-shield-console.preset',b'enable shield-web-console.service\n')
 return inputs

def stage_media(artifacts,put,spec,root):
 files,record=payload(artifacts['media'],'opt/shield-hevc','manifest.json')
 if record['kernel']!=spec['kernel'] or record['identities_included'] or record['default_service_changed']:raise ValueError('Unreviewed media profile')
 # The reviewed archive pins the native runtime. Build the Jellyfin
 # entrypoints from this checkout alongside the appliance service.
 inputs={}
 for destination,source,mode in (
     ('bin/ffmpeg','debian/jellyfin/hevc_launcher.py',0o755),
     ('bin/hevc_adapter.py','debian/jellyfin/hevc_adapter.py',0o644)):
  data=(root/source).read_bytes()
  files[destination]=(data,mode)
  record['files'][destination]=inputs[source]=sha(data)
 files['manifest.json']=((json.dumps(record,indent=2)+'\n').encode(),0o644)
 for name,(data,mode) in files.items():put('usr/lib/shield-hevc/'+name,data,mode)
 put('usr/lib/modules-load.d/shield-hevc.conf',b'# Explicit full media appliance profile\ntegra_drm\n')
 prefix='usr/share/doc/shield-media-runtime/'
 with tarfile.open(artifacts['ffmpeg-source']) as source:
  for filename in ('COPYING.GPLv2','COPYING.GPLv3','COPYING.LGPLv2.1','COPYING.LGPLv3'):
   matches=[m for m in source.getmembers() if m.name.endswith('/'+filename)]
   if len(matches)!=1 or not matches[0].isfile() or matches[0].size>1024**2:raise ValueError('Missing FFmpeg license')
   put(prefix+filename,source.extractfile(matches[0]).read())
 for key in ('x264-copyright','drm-copyright','nvdec-header'):put(prefix+key,artifacts[key].read_bytes())
 provenance={'ffmpeg_source_sha256':sha(artifacts['ffmpeg-source'].read_bytes()),'source_recipe':'debian/build-ffmpeg-hevc.py and debian/hevc/ in project repository','note':'Private prototype; complete corresponding source distribution remains a release gate. No NVENC or HDR claim.'}
 put(prefix+'source-provenance.json',(json.dumps(provenance,indent=2)+'\n').encode())
 return inputs
