#!/usr/bin/env python3
"""Prepare a fixed Main8 IDR+first-P test, from real FFmpeg trace; no devices."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('fixtures','picture','sysroot','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();paths={k:getattr(a,k).resolve() for k in ('fixtures','picture','sysroot','output')}
 if any(not v.is_relative_to(ROOT/'build') for v in paths.values()) or paths['output'].exists():p.error('Build inputs and fresh output required')
 base=paths['fixtures'];stage=paths['sysroot'];out=paths['output'];video=base/'hevc-main8.mp4';picture=paths['picture']/'arm64.bin'
 assert hashlib.sha256(video.read_bytes()).hexdigest()=='dc7c8d4f5e5ebfcbbbb8dd4f3c9f966e7d7c99af3fa551c1a2bb3b0df025ffaf'
 assert hashlib.sha256(picture.read_bytes()).hexdigest()=='53afae21a71ae62c4eb9d492af6e982e8a1700e2a4255588245f8efb1e4c513a'
 ffmpeg=stage/'usr/lib/jellyfin-ffmpeg/ffmpeg';assert hashlib.sha256(ffmpeg.read_bytes()).hexdigest()=='8c8dec30164a279cbc53e2a25a0ef77fdc4d8df2c6b295ba282f838f885954f1'
 out.mkdir(parents=True);stream=out/'stream.hevc'
 command=['qemu-aarch64','-L',str(stage),'-E','LD_LIBRARY_PATH='+str(stage/'usr/lib/jellyfin-ffmpeg/lib')+':'+str(stage/'usr/lib/aarch64-linux-gnu'),str(ffmpeg),'-nostdin','-hide_banner','-i',str(video),'-map','0:v:0','-c:v','copy','-bsf:v','hevc_mp4toannexb,trace_headers','-f','hevc',str(stream)]
 r=subprocess.run(command,capture_output=True,text=True,check=True,timeout=30);(out/'trace.log').write_text(r.stderr)
 blocks=re.split(r'\[trace_headers[^\]]*\] Packet:',r.stderr)[1:];assert len(blocks)==8
 first_p=blocks[1].split('Slice Segment Header',1)[1];fields={};positions={}
 for m in re.finditer(r'\]\s+(\d+)\s+(\S+)\s+([01]+)\s+=\s+(-?\d+)',first_p):
  pos,name,bits,value=m.groups();fields[name]=int(value);positions[name]=(int(pos),len(bits))
 for name,expected in {'nal_unit_type':1,'slice_type':1,'slice_pic_order_cnt_lsb':1,'short_term_ref_pic_set_sps_flag':0,'num_negative_pics':1,'num_positive_pics':0,'delta_poc_s0_minus1[0]':0,'used_by_curr_pic_s0_flag[0]':1,'num_ref_idx_active_override_flag':0,'slice_temporal_mvp_enabled_flag':1}.items():
  # NAL header is emitted before the Slice Segment Header heading.
  if name=='nal_unit_type':continue
  assert fields[name]==expected,(name,fields.get(name))
 start,bits=positions['slice_type'];skip=positions['slice_temporal_mvp_enabled_flag'][0]-(start+bits);assert skip==15
 data=stream.read_bytes();starts=[];i=0
 while i<len(data)-2:
  if data[i:i+4]==b'\0\0\0\1':starts.append((i,4));i+=4
  elif data[i:i+3]==b'\0\0\1':starts.append((i,3));i+=3
  else:i+=1
 slices=[]
 for j,(start,size) in enumerate(starts):
  nal=data[start+size:starts[j+1][0] if j+1<len(starts) else len(data)]
  if (nal[0]>>1)&63<32:slices.append(b'\0\0\0\1'+nal)
 assert len(slices)==8 and ((slices[1][4]>>1)&63)==1
 assert hashlib.sha256(slices[0]).hexdigest()=='37eda539e9ea462e17bfebbd862424b83d4e6df2e8445bb08caa9d35c847f303'
 (out/'slice-0.bin').write_bytes(slices[0]);(out/'slice-1.bin').write_bytes(slices[1])
 header=ROOT/'build/hevc-20261116/source/nvdec_drv.h'
 code='#include <cassert>\n#include <cstdio>\n#include "'+str(header)+'"\nint main(int argc,char **argv){nvdec_hevc_pic_s c{};FILE *f=fopen(argv[1],"rb");assert(f&&fread(&c,1,sizeof(c),f)==sizeof(c));fclose(f);c.stream_len='+str(len(slices[1]))+';c.IDR_picture_flag=c.RAP_picture_flag=0;c.curr_pic_idx=1;c.num_ref_frames=1;c.sw_hdr_skip_length=15;for(unsigned i=0;i<16;++i)c.RefDiffPicOrderCnts[i]=(i==1)?0:1;f=fopen(argv[2],"wb");assert(f&&fwrite(&c,1,sizeof(c),f)==sizeof(c));fclose(f);}\n'
 (out/'prepare.cpp').write_text(code);subprocess.run(['g++',str(out/'prepare.cpp'),'-o',str(out/'prepare')],check=True,capture_output=True,timeout=30);subprocess.run([str(out/'prepare'),str(picture),str(out/'picture-1.bin')],check=True)
 (out/'picture-0.bin').write_bytes(picture.read_bytes())
 receipt={'status':'PASS_HOST_FIRST_P_PLAN_ONLY','frames':2,'poc':[0,1],'current_slots':[0,1],'reference_slots':[[],[0]],'skip_lengths':[0,15],'payload_bytes':list(map(len,slices[:2])),'p_fields':fields,'p_positions':positions,'hardware_jobs':False,'files':{name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ('slice-0.bin','slice-1.bin','picture-0.bin','picture-1.bin')}}
 (out/'IP.json').write_text(json.dumps(receipt,indent=2)+'\n');print(receipt['status'])
if __name__=='__main__':main()
