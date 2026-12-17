"""Persistent downloader partitions, tail rows, padding, rejection and reuse."""
import shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SOURCE=r'''
#include "hevc/download.h"
#include <cassert>
#include <vector>
int main(){
 ShieldHevcDownload pool;
 for(auto shape:{std::pair<unsigned,unsigned>{2,2},{66,18},{288,192},{7680,64},{7680,2160}}){
  auto[w,h]=shape;ShieldNv12Layout l{},t{};assert(shield_nv12_layout(w,h,l));assert(shield_decoder_tiled_surface_layout(w,h,1,t));
  std::vector<uint8_t> source(t.bytes),expected(l.bytes,0xcd),output(l.bytes,0xcd);
  for(unsigned p=0;p<2;++p)for(unsigned y=0;y<(p?h/2:h);++y)for(unsigned x=0;x<w;++x){
   size_t plane=p?l.chroma_offset:0;
   size_t address=plane+(y/16)*size_t(l.pitch)*16+(x/64)*1024+((y%16)/8)*512+((x%64)/32)*256+((y%8)/2)*64+((x%32)/16)*32+(y%2)*16+x%16;
   uint8_t value=(x*17+y*31+p*53)%251;source.at(address)=value;expected.at(plane+y*size_t(l.pitch)+x)=value;
  }
  for(unsigned iteration=0;iteration<3;++iteration){
   std::fill(output.begin(),output.end(),0xcd);assert(pool.run(output.data(),output.size(),source.data(),source.size(),w,h,l.pitch));assert(output==expected);
   auto before=output;assert(!pool.run(output.data(),output.size()-1,source.data(),source.size(),w,h,l.pitch));assert(output==before);
  }
 }
}
'''
class HevcDownloadTests(unittest.TestCase):
 def test_real_host_and_arm_worker_reuse_and_rejection(self):
  if not shutil.which('qemu-aarch64'):self.skipTest('ARM64 emulator required')
  with tempfile.TemporaryDirectory() as temporary:
   p=Path(temporary);src=p/'download.cpp';src.write_text(SOURCE)
   for compiler,prefix in [('c++',[]),('aarch64-linux-gnu-g++',['qemu-aarch64','-L','/usr/aarch64-linux-gnu'])]:
    binary=p/compiler;run=subprocess.run([compiler,'-std=c++17','-O2','-pthread','-Wall','-Wextra','-Werror','-I',str(ROOT/'debian'),str(src),'-o',str(binary)],text=True,capture_output=True);self.assertEqual(run.returncode,0,run.stderr)
    subprocess.run(prefix+[str(binary)],check=True,timeout=30)
