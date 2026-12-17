#!/usr/bin/env python3
"""Create tiny synthetic HEVC Main/Main10 CPU fixtures; never accesses hardware."""
import argparse,array,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--sysroot',type=Path,required=True);p.add_argument('--size',type=int,choices=(64,192),default=64);p.add_argument('--four-k-idr',action='store_true');a=p.parse_args()
 out=a.output.resolve();stage=a.sysroot.resolve(strict=True)
 if not out.is_relative_to(ROOT/'build') or out.exists() or not stage.is_relative_to(ROOT/'build'):p.error('Fresh build output and existing build sysroot required')
 ffmpeg=stage/'usr/lib/jellyfin-ffmpeg/ffmpeg';probe=stage/'usr/lib/jellyfin-ffmpeg/ffprobe'
 if digest(ffmpeg)!='8c8dec30164a279cbc53e2a25a0ef77fdc4d8df2c6b295ba282f838f885954f1':p.error('Unreviewed FFmpeg build')
 out.mkdir(parents=True)
 prefix=['qemu-aarch64','-L',str(stage),'-E','LD_LIBRARY_PATH='+str(stage/'usr/lib/jellyfin-ffmpeg/lib')+':'+str(stage/'usr/lib/aarch64-linux-gnu')]
 def run(executable,args,log):
  result=subprocess.run(prefix+[str(executable)]+args,capture_output=True,text=True,timeout=90)
  (out/log).write_text(result.stdout+result.stderr)
  if result.returncode:raise RuntimeError('CPU fixture command failed: '+log)
  return result.stdout
 rows=[]
 for bits in (8,10):
  width,height,frames=(3840,2160,1) if a.four_k_idr else (a.size,a.size,8);values=[]
  for frame in range(frames):
   values += [(16+(x+3*y+7*frame)%220) if bits==8 else (64+(x+3*y+7*frame)%876) for y in range(height) for x in range(width)]
   for sign in (1,-1):values += [(128 if bits==8 else 512)+sign*((x+y+frame)%21) for y in range(height//2) for x in range(width//2)]
  if bits==8:raw=bytes(values)
  else:
   packed=array.array('H',values)
   if sys.byteorder!='little':packed.byteswap()
   raw=packed.tobytes()
  source=out/f'source-{bits}.yuv';source.write_bytes(raw);video=out/f'hevc-main{bits}.mp4';decoded=out/f'decoded-{bits}.yuv'
  pixel='yuv420p' if bits==8 else 'yuv420p10le';profile='main' if bits==8 else 'main10'
  options='pools=none:frame-threads=1:wpp=0:bframes=0:keyint=8:min-keyint=8:scenecut=0:repeat-headers=1:sao=0:deblock=0:weightp=0:ref=1:ctu=32'
  run(ffmpeg,['-nostdin','-hide_banner','-v','warning','-f','rawvideo','-pixel_format',pixel,'-video_size',f'{width}x{height}','-framerate','24','-i',str(source),'-frames:v','8','-c:v','libx265','-preset','ultrafast','-crf','18','-profile:v',profile,'-x265-params',options,'-tag:v','hvc1','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-movflags','+faststart',str(video)],f'encode-{bits}.log')
  info=json.loads(run(probe,['-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=codec_name,profile,width,height,pix_fmt,nb_read_frames,color_space,color_transfer,color_primaries','-of','json',str(video)],f'probe-{bits}.log'))['streams'][0]
  assert info['codec_name']=='hevc' and info['profile']==('Main' if bits==8 else 'Main 10') and int(info['nb_read_frames'])==frames and info['pix_fmt']==pixel,info
  run(ffmpeg,['-nostdin','-hide_banner','-v','error','-i',str(video),'-map','0:v:0','-pix_fmt',pixel,'-f','rawvideo',str(decoded)],f'decode-{bits}.log')
  assert decoded.stat().st_size==len(raw)
  packet=out/f'first-main{bits}.hevc';first=out/f'first-decoded-{bits}.yuv'
  run(ffmpeg,['-nostdin','-hide_banner','-v','error','-i',str(video),'-map','0:v:0','-frames:v','1','-c:v','copy','-bsf:v','hevc_mp4toannexb','-f','hevc',str(packet)],f'extract-first-{bits}.log')
  run(ffmpeg,['-nostdin','-hide_banner','-v','error','-i',str(packet),'-frames:v','1','-pix_fmt',pixel,'-f','rawvideo',str(first)],f'decode-first-{bits}.log')
  assert first.read_bytes()==decoded.read_bytes()[:len(raw)//frames]
  rows.append({'first_packet':packet.name,'first_packet_sha256':digest(packet),'first_decoded_sha256':digest(first),'bits':bits,'stream':info,'video':video.name,'video_sha256':digest(video),'source_sha256':digest(source),'decoded_sha256':digest(decoded),'decoded_bytes':decoded.stat().st_size,'ten_bit_low_bits_exercised':bits==10 and any(x&3 for x in values)})
 receipt={'status':'PASS_CPU_FIXTURES_ONLY','ffmpeg_sha256':digest(ffmpeg),'rows':rows,'size':a.size,'width':width,'height':height,'frames':frames,'scope':'synthetic finite SDR plus isolated first-IRAP packet; no HEVC hardware, 4K or HDR claim'}
 (out/'FIXTURES.json').write_text(json.dumps(receipt,indent=2)+'\n');print(receipt['status'])
if __name__=='__main__':main()
