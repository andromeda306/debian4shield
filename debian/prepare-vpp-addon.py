#!/usr/bin/env python3
"""Package the optional finite VPP experiment locally; never install or enable it."""
import argparse,hashlib,json,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DRIVER_SHA='ef8b84e1a6bf020a8daf7dde8efbed31a3cc0615074783bb0fa2ca8c05b41b6c'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('driver','runtime-root','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();driver=a.driver.resolve(strict=True);stage=a.runtime_root.resolve(strict=True);out=a.output.resolve()
 if any(not x.is_relative_to(ROOT/'build') for x in (driver,stage,out)) or out.exists():p.error('Build inputs and fresh build output required')
 if digest(driver)!=DRIVER_SHA:p.error('Verified quiet-proof driver required')
 home=out/'rootfs/opt/shield-vpp-lab';(home/'bin').mkdir(parents=True);(home/'lib').mkdir()
 def copy(source,target,mode=0o644):
  data=source.read_bytes();target.write_bytes(data);target.chmod(mode)
 copy(driver,home/'lib/tegra_drv_video.so')
 for name in ('libva.so.2','libva-drm.so.2','libdrm.so.2'):
  source=stage/'opt/shield-decoder-test/lib'/name;data=source.read_bytes()
  if data[:5]!=b'\x7fELF\x02' or int.from_bytes(data[18:20],'little')!=183:p.error('Runtime is not ARM64 ELF: '+name)
  copy(source,home/'lib'/name)
 copy(ROOT/'debian/jellyfin/vpp-launcher.py',home/'bin/launcher.py')
 copy(ROOT/'debian/jellyfin/vpp_profile_guard.py',home/'bin/vpp_profile_guard.py')
 launcher='''#!/usr/bin/python3
import runpy,sys
from pathlib import Path
from vpp_profile_guard import check_command
try:check_command(sys.argv[1:],Path(__file__).resolve().parent.parent)
except Exception as error:raise SystemExit('Experimental VPP refused: '+str(error))
runpy.run_path(str(Path(__file__).parent/'launcher.py'),run_name='__main__')
'''
 (home/'bin/ffmpeg').write_text(launcher);(home/'bin/ffmpeg').chmod(0o755)
 (home/'bin/ffprobe').write_text('#!/bin/sh\nexec /usr/lib/jellyfin-ffmpeg/ffprobe "$@"\n');(home/'bin/ffprobe').chmod(0o755)
 flags=['SHIELD_JELLYFIN_VPP_TEST','SHIELD_H264_NONIDR_I_TEST','SHIELD_H264_HD_TEST','SHIELD_H264_BENCH_TEST','SHIELD_VIC_SUSTAINED_TEST','SHIELD_VIC_VPP_TEST','SHIELD_VIC_HALF_TEST','SHIELD_VIC_BILINEAR_TEST','SHIELD_VIC_VPP_FAST_DOWNLOAD','SHIELD_VIC_LONG_TEST']
 env=dict.fromkeys(flags,'1');env.update({'SHIELD_NVDEC_STATUS_TRACE':'0','SHIELD_VIC_VPP_TRACE':'0','LIBVA_DRIVER_NAME':'tegra','LIBVA_DRIVERS_PATH':'/opt/shield-vpp-lab/lib','LD_LIBRARY_PATH':'/opt/shield-vpp-lab/lib:/usr/lib/jellyfin-ffmpeg/lib','LD_PRELOAD':':'.join('/opt/shield-vpp-lab/lib/'+x for x in ('libva.so.2','libva-drm.so.2','libdrm.so.2'))})
 # The reviewed quiet-proof build makes successful proof/status/download traces opt-in; error reporting remains unconditional.
 (home/'bin/ffmpeg-env.json').write_text(json.dumps(env,indent=2)+'\n')
 manifest={'scope':'EXPERIMENTAL finite SDR H264 4K->1080p; not movie-length support','kernel':'7.3.3-shield-vic-test','maximum_frames':6912,'maximum_seconds':288.3,'requires_tmpfs_transcodes':True,'quiet_proof':True,'default_service_changed':False,'files':{str(x.relative_to(home)):digest(x) for x in sorted(home.rglob('*')) if x.is_file()}}
 (home/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 archive=out/'shield-vpp-experiment.tar.gz'
 with tarfile.open(archive,'w:gz') as tar:
  for source in sorted((out/'rootfs').rglob('*')):
   info=tar.gettarinfo(str(source),arcname=str(source.relative_to(out/'rootfs')));info.uid=info.gid=0;info.uname=info.gname='root';info.mtime=0
   if source.is_file():
    with source.open('rb') as data:tar.addfile(info,data)
   else:tar.addfile(info)
 (out/'SHA256SUMS').write_text(digest(archive)+'  '+archive.name+'\n')
 (out/'README.md').write_text('''# Optional finite VPP experiment — not installed

The archive contains only /opt/shield-vpp-lab assets. No service, global library,
firmware, kernel, partition or identity changes. Direct Play/default CPU service
stays unchanged. Do not select this as the normal Jellyfin FFmpeg until a separate
reviewed hardware acceptance. The diagnostic input envelope is SDR H264 yuv420p,
3840x2160 progressive, BT709, <=24fps, <=6912 frames and <=288.3 seconds.
HEVC, HDR/Dolby Vision, other geometry and hardware encoding are not enabled.
The exact reviewed 1080p filter chain is required; unsupported GPU jobs are refused
before backend loading. Long movies should use the normal Direct Play/CPU profile.

Prepared locally only. A future deployment needs the matching tested VIC kernel,
installed pinned Jellyfin FFmpeg, runtime hashes checked and attended rollback.
Rollback: retain the normal service's original /usr/lib/jellyfin-ffmpeg/ffmpeg
path/configuration; no boot-slot change is involved in this userspace add-on.
Successful per-frame proof/status/download traces are disabled; errors remain
visible. GPU jobs require the existing private tmpfs transcode/log mounts
(256/32 MiB with headroom) and the reviewed four-second MPEGTS HLS output.
No test-only authentication or identity files are included. Integrity verification is not hardware or production acceptance.
''')
 print(archive)
if __name__=='__main__':main()
