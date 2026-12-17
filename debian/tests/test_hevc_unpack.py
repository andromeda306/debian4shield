"""Actual ARM NEON and host scalar conversion vs independent sample reference."""
import shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SOURCE=r'''
#include "hevc/unpack.h"
#include <cassert>
#include <vector>
#include <array>
#include <algorithm>
int main(){
 for(unsigned bits:{8u,10u})for(unsigned width:{2u,18u,32u,144u,1920u,3840u})for(unsigned height:{2u,10u,16u})for(unsigned offset:{0u,1u})for(bool round:{false,true}){
  unsigned bytes=bits==10?2:1,pitch=width*bytes+32;std::vector<uint8_t> y(pitch*height+offset,0xa3),uv(pitch*height/2+offset,0x7a);
  for(size_t i=offset;i<y.size();++i)y[i]=uint8_t(i*37+bits);
  for(size_t i=offset;i<uv.size();++i)uv[i]=uint8_t(i*19+width);
  std::array<std::vector<uint8_t>,3> output,reference;
  int strides[3]={int(width*bytes+24),int(width/2*bytes+24),int(width/2*bytes+24)};uint8_t *planes[3];
  for(unsigned p=0;p<3;++p){output[p].assign(size_t(strides[p])*(p?height/2:height)+64+offset,0xcd);reference[p]=output[p];planes[p]=output[p].data()+32+offset;}
  for(unsigned p=0;p<3;++p)for(unsigned row=0;row<(p?height/2:height);++row)for(unsigned x=0;x<(p?width/2:width);++x){
   const auto *from=(p?uv:y).data()+offset+size_t(row)*pitch+(p?(2*x+p-1)*bytes:x*bytes);auto *to=reference[p].data()+32+offset+size_t(row)*strides[p]+x*bytes;
   if(bits==8)*to=*from;else{unsigned value=unsigned(from[0])+(unsigned(from[1])<<8);value=std::min(1023u,(value+(round?32u:0u))/64);to[0]=value&255;to[1]=value>>8;}
  }
  assert(shield_hevc_unpack(y.data()+offset,uv.data()+offset,pitch,width,height,bits,planes,strides,round));assert(output==reference);
  auto before=output;int invalid[3]={strides[0],0,strides[2]};assert(!shield_hevc_unpack(y.data(),uv.data(),pitch,width,height,bits,planes,invalid));assert(output==before);
 }
}
'''
class HevcUnpackTests(unittest.TestCase):
 def test_scalar_and_actual_arm_neon_preserve_precision_padding_and_unaligned_rows(self):
  if not shutil.which('qemu-aarch64') or not shutil.which('aarch64-linux-gnu-g++'):self.skipTest('ARM64 tools required')
  with tempfile.TemporaryDirectory() as temporary:
   p=Path(temporary);src=p/'unpack.cpp';src.write_text(SOURCE)
   for label,compiler,prefix in [('host','c++',[]),('arm64','aarch64-linux-gnu-g++',['qemu-aarch64','-L','/usr/aarch64-linux-gnu'])]:
    binary=p/label;result=subprocess.run([compiler,'-std=c++17','-O2','-Wall','-Wextra','-Werror','-I',str(ROOT/'debian'),str(src),'-o',str(binary)],capture_output=True,text=True)
    self.assertEqual(result.returncode,0,result.stderr)
    subprocess.run(prefix+[str(binary)],check=True,timeout=20)
