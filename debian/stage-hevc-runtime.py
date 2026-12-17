#!/usr/bin/env python3
"""Stage the optional HEVC package into a build tree; never touches a live root."""
import argparse,hashlib,json,os,shutil,tarfile,tempfile
import xml.etree.ElementTree as ET
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--archive',type=Path,required=True);p.add_argument('--select-jellyfin',action='store_true');a=p.parse_args()
 root=a.root.resolve(strict=True);archive=a.archive.resolve(strict=True)
 if not root.is_relative_to(ROOT/'build') or root==ROOT/'build' or not (root/'etc/debian_version').is_file():p.error('A Debian staging tree under build/ is required')
 if not archive.is_relative_to(ROOT/'build') or not archive.is_file():p.error('A build archive is required')
 expected={line.split()[1]:line.split()[0] for line in (archive.parent/'SHA256SUMS').read_text().splitlines()}
 if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected.get(archive.name):p.error('Archive integrity check failed')
 destination=root/'opt/shield-hevc'
 if (root/'opt').is_symlink() or not destination.resolve().is_relative_to(root) or destination.is_symlink():p.error('Refusing redirected optional-profile path')
 defaults=root/'etc/default/jellyfin';replacement=None;encoding=None;encoding_tree=None;module_load=None;manual_guard=None
 if a.select_jellyfin:
  if defaults.is_symlink() or not defaults.resolve().is_relative_to(root):p.error('Refusing redirected Jellyfin defaults')
  original=defaults.read_text();old='JELLYFIN_FFMPEG_OPT="--ffmpeg=/usr/lib/jellyfin-ffmpeg/ffmpeg"';new='JELLYFIN_FFMPEG_OPT="--ffmpeg=/opt/shield-hevc/bin/ffmpeg"'
  if original.count(old)!=1:p.error('Expected unchanged distro FFmpeg setting; refusing an existing custom selection')
  replacement=original.replace(old,new)
  encoding=root/'etc/jellyfin/encoding.xml'
  if not encoding.parent.is_dir() or encoding.is_symlink() or not encoding.resolve().is_relative_to(root):p.error('A non-redirected Jellyfin configuration directory is required')
  encoding_tree=ET.parse(encoding) if encoding.exists() else ET.ElementTree(ET.Element('EncodingOptions'))
  if encoding_tree.getroot().tag!='EncodingOptions':p.error('Unexpected Jellyfin encoding configuration')
  module_load=root/'etc/modules-load.d/shield-hevc.conf'
  if module_load.is_symlink() or not module_load.resolve().is_relative_to(root):p.error('Refusing redirected module-load configuration')
  manual_guard=root/'etc/modprobe.d/91-shield-decoder-manual.conf'
  if manual_guard.is_symlink() or not manual_guard.resolve().is_relative_to(root):p.error('Refusing redirected manual decoder guard')
  if manual_guard.exists() and manual_guard.read_text()!='blacklist tegra_drm\ninstall tegra_drm /bin/false\n':p.error('Refusing an unrecognized custom decoder guard')
  # The selected profile uses private NVDEC decoding and CPU x264, not VAAPI.
  for key,value in {'HardwareAccelerationType':'none','EnableHardwareEncoding':'false','EncoderPreset':'ultrafast','EncodingThreadCount':'4','EnableTonemapping':'false','EnableVppTonemapping':'false','TranscodingTempPath':'/var/cache/jellyfin/transcodes'}.items():
   item=encoding_tree.getroot().find(key)
   if item is None:item=ET.SubElement(encoding_tree.getroot(),key)
   item.text=value
 with tempfile.TemporaryDirectory(dir=ROOT/'build',prefix='hevc-stage-') as temporary:
  stage=Path(temporary)
  with tarfile.open(archive) as tar:
   members=tar.getmembers()
   if len(members)>=64 or sum(x.size for x in members)>=32*1024*1024:p.error('Oversized addon')
   for item in members:
    path=PurePosixPath(item.name)
    if path.is_absolute() or '..' in path.parts or not (item.isfile() or item.isdir()) or item.mode&0o7000 or not (item.name in ('opt','opt/shield-hevc') or item.name.startswith('opt/shield-hevc/')):p.error('Invalid optional addon member')
   tar.extractall(stage,filter='data')
  source=stage/'opt/shield-hevc';manifest=json.loads((source/'manifest.json').read_text())
  for name,sha in manifest['files'].items():
   path=PurePosixPath(name)
   if path.is_absolute() or '..' in path.parts or hashlib.sha256((source/name).read_bytes()).hexdigest()!=sha:p.error('Payload integrity check failed')
  if destination.exists():p.error('Optional profile already exists; use a fresh staging tree')
  shutil.copytree(source,destination)
 if replacement is not None:
  identity=encoding.stat() if encoding.exists() else encoding.parent.stat()
  encoding_tree.write(encoding,encoding='utf-8',xml_declaration=True)
  os.chown(encoding,identity.st_uid,identity.st_gid);os.chmod(encoding,0o640)
  if manual_guard.exists():manual_guard.unlink()
  module_load.parent.mkdir(exist_ok=True)
  module_load.write_text('# Opt-in HEVC server profile; nouveau remains disabled.\ntegra_drm\n')
  defaults.write_text(replacement)
 print('STAGED_OPTIONAL_HEVC_RUNTIME'+(' AND_SELECTED_JELLYFIN_ADAPTER' if a.select_jellyfin else ''))
if __name__=='__main__':main()
