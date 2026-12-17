#!/usr/bin/env python3
"""Prepare eight embedded Main8 I/P pictures and explicit reference slots, host only."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('ip-plan','base-picture','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();parent=a.ip_plan.resolve(strict=True);base=a.base_picture.resolve(strict=True);out=a.output.resolve()
 if any(not x.is_relative_to(ROOT/'build') for x in (parent,base,out)) or out.exists():p.error('Build inputs and fresh output required')
 assert hashlib.sha256((parent/'stream.hevc').read_bytes()).hexdigest()=='5f4a94e6fa66533e5a1d610d2d54f665c30da718c5ec3d96e7a0bb0939ccb697'
 assert hashlib.sha256(base.read_bytes()).hexdigest()=='53afae21a71ae62c4eb9d492af6e982e8a1700e2a4255588245f8efb1e4c513a'
 trace=(parent/'trace.log').read_text();blocks=re.split(r'\[trace_headers[^\]]*\] Packet:',trace)[1:];assert len(blocks)==8
 metadata=[]
 for index,block in enumerate(blocks):
  segment=block.split('Slice Segment Header',1)[1];fields={};positions={}
  for m in re.finditer(r'\]\s+(\d+)\s+(\S+)\s+([01]+)\s+=\s+(-?\d+)',segment):
   pos,name,bits,value=m.groups();fields[name]=int(value);positions[name]=(int(pos),len(bits))
  if index:
   for name,expected in {'slice_type':1,'slice_pic_order_cnt_lsb':index,'short_term_ref_pic_set_sps_flag':0,'num_negative_pics':min(index,2),'num_positive_pics':0,'num_ref_idx_active_override_flag':0,'slice_temporal_mvp_enabled_flag':1}.items():assert fields[name]==expected,(index,name)
   for ref in range(min(index,2)):assert fields[f'delta_poc_s0_minus1[{ref}]']==0 and fields[f'used_by_curr_pic_s0_flag[{ref}]']==1
   start,bits=positions['slice_type'];skip=positions['slice_temporal_mvp_enabled_flag'][0]-start-bits;assert skip==(15 if index==1 else 17)
  else:assert fields['slice_type']==2;skip=0
  refs=[(index-j-1)%3 for j in range(min(index,2))];metadata.append(dict(frame=index,current_slot=index%3,reference_slots=refs,skip_length=skip))
 data=(parent/'stream.hevc').read_bytes();starts=[];i=0
 while i<len(data)-2:
  if data[i:i+4]==b'\0\0\0\1':starts.append((i,4));i+=4
  elif data[i:i+3]==b'\0\0\1':starts.append((i,3));i+=3
  else:i+=1
 slices=[]
 for j,(start,size) in enumerate(starts):
  nal=data[start+size:starts[j+1][0] if j+1<len(starts) else len(data)]
  if ((nal[0]>>1)&63)<32:
   assert ((nal[0]>>1)&63)==(20 if not slices else 1)
   slices.append(b'\0\0\0\1'+nal)
 assert len(slices)==8
 out.mkdir(parents=True)
 for i,data in enumerate(slices):(out/f'slice-{i}.bin').write_bytes(data)
 header=ROOT/'build/hevc-20261116/source/nvdec_drv.h'
 code='#include <cassert>\n#include <cstdio>\n#include <cstring>\n#include "'+str(header)+'"\nint main(int argc,char **argv){nvdec_hevc_pic_s base{};FILE *f=fopen(argv[1],"rb");assert(f&&fread(&base,1,sizeof(base),f)==sizeof(base));fclose(f);int last[3]={-1,-1,-1};\n'
 for row,data in zip(metadata,slices):
  i=row['frame'];cur=row['current_slot'];refs=row['reference_slots'];scratch=min(refs) if refs else cur
  code+='{nvdec_hevc_pic_s c=base;c.stream_len='+str(len(data))+';c.curr_pic_idx='+str(cur)+';c.IDR_picture_flag=c.RAP_picture_flag='+str(int(i==0))+';c.num_ref_frames='+str(len(refs))+';c.sw_hdr_skip_length='+str(row['skip_length'])+';'
  if refs:
   code+='for(unsigned j=0;j<16;++j)c.RefDiffPicOrderCnts[j]='+str(i)+'-last['+str(scratch)+'];c.RefDiffPicOrderCnts['+str(cur)+']=0;'
   for slot in refs:code+='c.RefDiffPicOrderCnts['+str(slot)+']='+str(i)+'-last['+str(slot)+'];'
   code+='unsigned refs[]={'+','.join(map(str,refs))+'};for(unsigned j=0;j<16;++j)c.initreflistidxl0[j]=c.initreflistidxl1[j]=refs[j%'+str(len(refs))+'];'
  code+='char name[4096];snprintf(name,sizeof(name),"%s/picture-'+str(i)+'.bin",argv[2]);f=fopen(name,"wb");assert(f&&fwrite(&c,1,sizeof(c),f)==sizeof(c));fclose(f);last['+str(cur)+']='+str(i)+';}\n'
 code+='}\n';(out/'prepare.cpp').write_text(code)
 for name,compiler in [('native','g++'),('arm64','aarch64-linux-gnu-g++')]:
  dest=out/name;dest.mkdir();binary=out/('prepare-'+name)
  subprocess.run([compiler,str(out/'prepare.cpp'),'-o',str(binary)],check=True,capture_output=True,timeout=30)
  run=(['qemu-aarch64','-L','/usr/aarch64-linux-gnu'] if name=='arm64' else [])+[str(binary),str(base),str(dest)];subprocess.run(run,check=True,timeout=10)
 for i in range(8):
  a=(out/'native'/f'picture-{i}.bin').read_bytes();assert a==(out/'arm64'/f'picture-{i}.bin').read_bytes();(out/f'picture-{i}.bin').write_bytes(a)
 r=dict(status='PASS_HOST_REFERENCE_SEQUENCE_ONLY',frames=8,metadata=metadata,hardware_jobs=False,files={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in out.glob('*.bin')})
 (out/'SEQUENCE.json').write_text(json.dumps(r,indent=2)+'\n');print(r['status'])
if __name__=='__main__':main()
