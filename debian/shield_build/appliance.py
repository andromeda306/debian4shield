"""Strict local release specification and reproducible Debian package assembly.

No installation, host service changes, network calls or physical disk access.
"""
import hashlib,json,os,re,shutil,subprocess
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parents[2]
RELOCATIONS=(('/usr/local/sbin/','/usr/sbin/'),('/usr/local/libexec/','/usr/libexec/'),('/usr/local/lib/shield/','/usr/lib/shield/'))
def digest(path):
 with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def relative(value):
 p=PurePosixPath(value)
 if not value or p.is_absolute() or '..' in p.parts or str(p)!=value:raise ValueError('Unsafe relative path: '+str(value))
 return p

def load(path):
 spec=json.loads(path.read_text())
 if 'base' in spec:
  extension=spec;parent=path.parent/relative(extension['base'])
  if parent.resolve()!=ROOT/'debian/appliance/release.json':raise ValueError('Unsupported base specification')
  spec=load(parent);spec['version']=extension['version']
  if set(extension['component_packages'])!={'shield-console','shield-media-runtime'}:raise ValueError('Unknown component packages')
  profile=spec['packages'].pop('shield-appliance')
  spec['packages'].update(extension['component_packages']);spec['packages']['shield-appliance']=profile
  spec['profile_dependencies']=extension.get('profile_dependencies',[])
  profile['depends']=[name+' (= '+spec['version']+')' for name in spec['packages'] if name!='shield-appliance']+spec['profile_dependencies']
  spec['artifact_requirements']=extension['artifact_requirements']
  spec['not_yet_package_owned']=extension['not_yet_package_owned']
  spec['_base_manifest']=str(parent.relative_to(ROOT))
 if spec['schema']!=1 or spec['suite']!='trixie' or spec['architecture']!='arm64' or spec['board']!='nvidia,p2894-0050-a04':raise ValueError('Unsupported appliance target')
 if not re.fullmatch(r'[0-9][A-Za-z0-9.+~:-]*',spec['version']):raise ValueError('Invalid version')
 if type(spec['source_date_epoch'])!=int or spec['source_date_epoch']<0:raise ValueError('Invalid build epoch')
 if set(spec['packages']) not in ({'shield-platform','shield-appliance'},{'shield-platform','shield-console','shield-media-runtime','shield-appliance'}):raise ValueError('Unknown package set')
 if spec['packages']['shield-appliance']['depends']!=[name+' (= '+spec['version']+')' for name in spec['packages'] if name!='shield-appliance']+spec.get('profile_dependencies',[]):raise ValueError('Profile/platform versions must match')
 for definition in spec['packages'].values():
  for dependency in definition['depends']:
   target=dependency.split(' ',1)[0]
   if target in spec['packages'] and dependency!=target+' (= '+spec['version']+')':raise ValueError('Local package dependency version mismatch')
 destinations=set()
 for entry in spec['packages']['shield-platform']['files']:
  source=ROOT/relative(entry['source']);dest=str(relative(entry['destination']))
  if '__pycache__' in source.parts or source.suffix=='.pyc':raise ValueError('Generated cache cannot enter packages')
  if not entry['source'].startswith(('debian/overlay/','debian/shutdown/','rootfs/')):raise ValueError('Unreviewed source location')
  if not source.resolve(strict=True).is_relative_to(ROOT) or source.is_symlink() or not source.is_file():raise ValueError('Redirected/missing source')
  if dest in destinations or not dest.startswith(('etc/','usr/')) or dest.startswith('usr/local/'):raise ValueError('Invalid/duplicate package destination')
  if dest.startswith(('etc/shield/','etc/ssh/ssh_host_')) or 'authorized_keys' in dest or dest in ('etc/machine-id','etc/passwd','etc/shadow'):raise ValueError('Identity/state cannot enter packages')
  destinations.add(dest)
  if entry['relocate_text'] is not True:raise ValueError('Unknown transform')
 return spec

def relocate(text):
 for before,after in RELOCATIONS:text=text.replace(before,after)
 return text

def build(manifest,output,artifacts=None):
 manifest=manifest.resolve(strict=True);output=output.resolve()
 if not manifest.is_relative_to(ROOT/'debian/appliance') or not output.is_relative_to(ROOT/'build') or output.exists():raise ValueError('Need repository specification and fresh build output')
 spec=load(manifest);artifacts=artifacts or {};requirements=spec.get('artifact_requirements',{})
 if set(artifacts)!=set(requirements):raise ValueError('Explicit locked artifacts required: '+', '.join(requirements))
 for name,value in list(artifacts.items()):
  item=Path(value);resolved=item.resolve(strict=True)
  if item.is_symlink() or not resolved.is_relative_to(ROOT/'build') or not resolved.is_file():raise ValueError('Artifact must be a regular build file')
  lock=requirements[name]
  if not re.fullmatch('[0-9a-f]{64}',lock['sha256']) or resolved.stat().st_size>lock['max_bytes'] or digest(resolved)!=lock['sha256']:raise ValueError('Locked artifact changed: '+name)
  artifacts[name]=resolved
 output.mkdir(parents=True);inputs={str(manifest.relative_to(ROOT)):digest(manifest), 'debian/shield_build/appliance.py':digest(Path(__file__)), 'debian/build-appliance-packages.py':digest(ROOT/'debian/build-appliance-packages.py')};package_receipts={};version=spec['version']
 if '_base_manifest' in spec:inputs[spec['_base_manifest']]=digest(ROOT/spec['_base_manifest'])
 for item in artifacts.values():inputs[str(item.relative_to(ROOT))]=digest(item)
 if artifacts:
  from .appliance_components import stage_console,stage_media
  inputs['debian/shield_build/appliance_components.py']=digest(ROOT/'debian/shield_build/appliance_components.py')
  for item in ('debian/web-console/shield-web-console.service','debian/web-console/dependencies.lock.json','debian/appliance/application_setup.py','debian/appliance/shield-appliance-setup.service'):inputs[item]=digest(ROOT/item)
 helper=output/'without-thp';compiler='cc' if os.uname().machine=='aarch64' else 'aarch64-linux-gnu-gcc';source=ROOT/'debian/runtime/without-thp.c'
 subprocess.run([compiler,'-Os','-Wall','-Wextra','-Werror','-Wl,--build-id=none','-s',str(source),'-o',str(helper)],check=True,capture_output=True)
 binary=helper.read_bytes()
 if binary[:6]!=b'\x7fELF\x02\x01' or int.from_bytes(binary[18:20],'little')!=183:raise ValueError('Native helper must be ARM64')
 inputs[str(source.relative_to(ROOT))]=digest(source)
 inputs['LICENSE']=digest(ROOT/'LICENSE')
 for name,definition in spec['packages'].items():
  stage=output/name;stage.mkdir();control=stage/'DEBIAN';control.mkdir()
  def put(destination,data,mode=0o644):
   p=stage/destination
   if p.exists():raise ValueError('Duplicate generated file: '+destination)
   p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);p.chmod(mode)
  if name=='shield-platform':
   for entry in definition['files']:
    p=ROOT/entry['source'];inputs[entry['source']]=digest(p)
    put(entry['destination'],relocate(p.read_text()).encode(),0o755 if p.stat().st_mode&0o111 else 0o644)
   put('usr/libexec/shield-without-thp',binary,0o755)
   put('usr/lib/systemd/system-preset/70-shield-platform.preset',b'enable darcy-thermal-guard.service\nenable shield-storage-guard.timer\nenable shield-capture-boot.service\nenable shield-shutdown-capture.service\n')
  elif name=='shield-console':
   inputs.update(stage_console(artifacts,put,ROOT))
  elif name=='shield-media-runtime':
   inputs.update(stage_media(artifacts,put,spec,ROOT))
  else:
   public={k:spec[k] for k in ('schema','product','version','suite','architecture','board','kernel')}
   public['lifecycle']='package prototype; no atomic updater or state migration'
   public['components']=list(spec['packages'])
   if artifacts:
    command='/usr/libexec/shield-without-thp /usr/bin/jellyfin $JELLYFIN_WEB_OPT --ffmpeg=/usr/lib/shield-hevc/bin/ffmpeg $JELLYFIN_SERVICE_OPT $JELLYFIN_NOWEBAPP_OPT $JELLYFIN_ADDITIONAL_OPTS'
    put('usr/lib/systemd/system/jellyfin.service.d/30-shield-media-runtime.conf',('[Unit]\nRequires=shield-appliance-setup.service\nAfter=shield-appliance-setup.service\n[Service]\nExecStart=\nExecStart='+command+'\n').encode())
    put('usr/lib/modprobe.d/90-shield-gpu-manual.conf',b'blacklist nouveau\ninstall nouveau /bin/false\n')
    put('usr/lib/shield/appliance_setup.py',(ROOT/'debian/appliance/application_setup.py').read_bytes())
    put('usr/lib/systemd/system/shield-appliance-setup.service',(ROOT/'debian/appliance/shield-appliance-setup.service').read_bytes())
    put('usr/lib/systemd/system/shield-web-console.service.d/10-appliance-setup.conf',b'[Unit]\nRequires=shield-appliance-setup.service\nAfter=shield-appliance-setup.service\n')
   put('usr/lib/shield/appliance-release.json',(json.dumps(public,indent=2,sort_keys=True)+'\n').encode())
  put('usr/share/doc/'+name+'/copyright',(ROOT/'LICENSE').read_bytes())
  contents={str(p.relative_to(stage)):dict(sha256=digest(p),mode=oct(p.stat().st_mode&0o777)) for p in sorted(stage.rglob('*')) if p.is_file() and not p.is_relative_to(control)}
  info=dict(package=name,version=version,architecture='arm64',files=contents)
  put('usr/share/doc/'+name+'/file-inventory.json',(json.dumps(info,indent=2,sort_keys=True)+'\n').encode())
  payload=[p for p in sorted(stage.rglob('*')) if p.is_file() and not p.is_relative_to(control)]
  conffiles=[str(p.relative_to(stage)) for p in payload if p.is_relative_to(stage/'etc')]
  if conffiles:(control/'conffiles').write_text(''.join('/'+p+'\n' for p in conffiles))
  (control/'md5sums').write_text(''.join(hashlib.md5(p.read_bytes(),usedforsecurity=False).hexdigest()+'  '+str(p.relative_to(stage))+'\n' for p in payload))
  description={'shield-platform':'Shield platform policy and bounded runtime helpers','shield-console':'Shield local web dashboard and terminal','shield-media-runtime':'Reviewed Shield HEVC media runtime','shield-appliance':'Versioned Debian Shield appliance profile'}[name]
  depends=definition['depends']
  if any('\n' in d or '\r' in d for d in depends):raise ValueError('Invalid dependencies')
  size=sum(p.stat().st_size for p in payload)
  (control/'control').write_text(f'Package: {name}\nVersion: {version}\nArchitecture: arm64\nMaintainer: Debian Shield contributors <maintainers@example.invalid>\nSection: admin\nPriority: optional\nInstalled-Size: {(size+1023)//1024}\nDepends: '+', '.join(depends)+f'\nDescription: {description}\n Local appliance package; not an atomic system updater.\n')
  archive=output/f'{name}_{version}_arm64.deb'
  for item in stage.rglob('*'):
   if item.is_dir():item.chmod(0o755)
   elif item.is_relative_to(control):item.chmod(0o644)
  stage.chmod(0o755)
  env=dict(os.environ,SOURCE_DATE_EPOCH=str(spec['source_date_epoch']))
  subprocess.run(['dpkg-deb','--root-owner-group','--uniform-compression','-Zxz','--build',str(stage),str(archive)],env=env,check=True,capture_output=True)
  package_receipts[name]=dict(file=archive.name,sha256=digest(archive),bytes=archive.stat().st_size,payload_files=len(payload))
 legacy=[]
 for entry in spec['packages']['shield-platform']['files']:
  original=entry['source']
  for prefix in ('debian/overlay/','rootfs/'):
   if original.startswith(prefix):
    path=original.removeprefix(prefix)
    if path.startswith('etc/systemd/system/'):
     legacy.append(dict(path='/'+path,sha256=inputs[original]))
 if artifacts:
  template=(ROOT/'debian/web-console/shield-web-console.service').read_text().replace('@ADMIN@','shield')
  legacy.append(dict(path='/etc/systemd/system/shield-web-console.service',sha256=hashlib.sha256(template.encode()).hexdigest()))
 (output/'LEGACY-UNIT-HASHES.json').write_text(json.dumps(legacy,indent=2)+'\n')
 receipt=dict(status='PASS_PACKAGE_ASSEMBLY',scope='Host-built package artifacts only; install/boot/state/atomic update acceptance separate',version=version,packages=package_receipts,inputs=inputs,compiler=subprocess.check_output([compiler,'--version'],text=True).splitlines()[0],not_yet_package_owned=spec['not_yet_package_owned'],image_build_blockers=spec['image_build_blockers'])
 (output/'BUILD.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');helper.unlink();return receipt
