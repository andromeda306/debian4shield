#!/usr/bin/env python3
"""Private lab FFmpeg adapter: only the reviewed 4K-to-1080p filter chain."""
import json,os,resource,sys
from pathlib import Path
EXPECTED='setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709,scale_vaapi=w=1920:h=1080:format=nv12:extra_hw_frames=24,hwmap,format=nv12'
def adapt(arguments):
 result=list(arguments);changed=False
 for i,value in enumerate(result):
  if value in ('-vf','-filter:v','-filter:v:0'):
   if i+1>=len(result):raise ValueError('Missing filter expression')
   chain=result[i+1]
   if 'scale_vaapi' not in chain:continue
   if chain!=EXPECTED:raise ValueError('Unreviewed Jellyfin VPP geometry/filter chain')
   result[i+1]=chain.replace(':extra_hw_frames=24',':extra_hw_frames=24:mode=fast').replace(',hwmap,',',hwmap=mode=read,')
   changed=True
 return result,changed
def main():
 config=json.loads((Path(__file__).parent/'ffmpeg-env.json').read_text())
 if config.get('SHIELD_JELLYFIN_VPP_TEST')!='1':raise SystemExit('Explicit lab configuration required')
 args,changed=adapt(sys.argv[1:])
 if changed:print('JELLYFIN_VPP_ADAPTER mode=fast map=read',file=sys.stderr,flush=True)
 environment=dict(os.environ,**config);environment.pop('SHIELD_CPU_DETILE',None)
 resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024*1024,32*1024*1024))
 os.execve('/usr/lib/jellyfin-ffmpeg/ffmpeg',['/usr/lib/jellyfin-ffmpeg/ffmpeg']+args,environment)
if __name__=='__main__':main()
