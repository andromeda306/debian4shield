#!/usr/bin/env python3
"""Prepare explicit native-VM bootstrap inputs; no rootfs clone or device operations."""
import argparse,hashlib,json,shutil,tarfile
from pathlib import Path
from shield_build.appliance import ROOT,digest,relative

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('packages','modules','kernel-build','firmware','decoder-firmware','wifi-firmware','output'):p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--factory-base',type=Path,help='Optional explicitly checked uninitialized factory archive; never a running/live backup')
 a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh build output required')
 packages=a.packages.resolve(strict=True);module=a.modules.resolve(strict=True);kernel=a.kernel_build.resolve(strict=True)
 receipt=json.loads((packages/'BUILD.json').read_text());recipe=json.loads((ROOT/'debian/appliance/bootstrap.json').read_text());meta=json.loads((module/'BUILD-METADATA.json').read_text())
 expected={'kernel_release':(kernel/'include/config/kernel.release').read_text().strip(),'config_sha256':digest(kernel/'.config'),'kernel_image_sha256':digest(kernel/'arch/arm64/boot/Image.gz')}
 if meta!=expected or meta['kernel_release']!=recipe['kernel']:p.error('Kernel/module/profile mismatch')
 if set(receipt['packages'])!={'shield-platform','shield-console','shield-media-runtime','shield-appliance'}:p.error('Full appliance package set required')
 for name,sha in receipt['inputs'].items():
  if digest(ROOT/relative(name))!=sha:p.error('Package input changed: '+name)
 files={}
 for line in (module/'SHA256SUMS').read_text().splitlines():
  sha,name=line.split(None,1);source=module/relative(name)
  if digest(source)!=sha:p.error('Module source changed')
  if name.startswith('usr/lib/modules/'):files[name]=source
 roots={'firmware':a.firmware,'decoder-firmware':a.decoder_firmware,'wifi-firmware':a.wifi_firmware}
 for entry in recipe['firmware']:
  source=roots[entry['input']]/relative(entry['source'])
  if source.is_symlink() or digest(source)!=entry['sha256']:p.error('Firmware input changed: '+entry['source'])
  files[entry['target']]=source
  if 'board_alias' in entry:
   target=Path(entry['target']);alias=target.with_name(target.stem+'.'+entry['board_alias']+target.suffix);files[str(alias)]=source
 if a.factory_base:
  from shield_build.appliance_image import check_archive
  base=a.factory_base.resolve(strict=True)
  if not base.is_relative_to(ROOT/'build') or a.factory_base.is_symlink():p.error('Factory base must be a regular local build archive')
  checked=check_archive(base)
  if checked['kernel']!=recipe['kernel']:p.error('Factory base kernel mismatch')
  recipe['factory_base_sha256']=digest(base)
 out.mkdir();(out/'packages').mkdir()
 if a.factory_base:
  import subprocess
  subprocess.run(['cp','--reflink=auto','--sparse=always','--',str(base),str(out/'factory-base.tar')],check=True)
 for item in receipt['packages'].values():
  source=packages/item['file']
  if digest(source)!=item['sha256']:p.error('Package changed')
  shutil.copy2(source,out/'packages'/source.name)
 shutil.copy2(packages/'BUILD.json',out/'packages/BUILD.json')
 hardware={name:digest(source) for name,source in files.items()}
 with tarfile.open(out/'hardware.tar','w') as archive:
  for name,source in sorted(files.items()):
   item=tarfile.TarInfo(name);item.size=source.stat().st_size;item.mode=0o644;item.uid=item.gid=0;item.mtime=0
   with source.open('rb') as data:archive.addfile(item,data)
 (out/'hardware-manifest.json').write_text(json.dumps(dict(kernel=meta,files=hardware),indent=2)+'\n')
 (out/'bootstrap.json').write_text(json.dumps(recipe,indent=2)+'\n');shutil.copy2(ROOT/'debian/overlay/etc/apt/sources.list.d/debian.sources',out/'debian.sources');shutil.copy2(ROOT/'debian/samba/smb.conf.in',out/'smb.conf.in');shutil.copy2(ROOT/'debian/wifi.network',out/'wifi.network')
 # Build-time transforms for vendor conffiles; never a runtime overlay replay.
 for name,source in {'configure-resources.sh':'debian/configure-resources.sh','apt.logrotate':'debian/overlay/etc/logrotate.d/apt','dpkg.logrotate':'debian/overlay/etc/logrotate.d/dpkg',
                     'console-setup':'debian/appliance/console-setup'}.items():shutil.copy2(ROOT/source,out/name)
 (out/'INPUTS.json').write_text(json.dumps({str(path.relative_to(out)):digest(path) for path in sorted(out.rglob('*')) if path.is_file()},indent=2)+'\n')
 print(out)
if __name__=='__main__':main()
