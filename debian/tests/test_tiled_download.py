from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]

class TiledDownloadTest(unittest.TestCase):
    def test_visible_pixels_padding_and_rejected_bounds(self):
        code = r'''
#include "decoder-tiled-download.h"
#include <cassert>
#include <vector>
#include <thread>
#include <array>
int main() {
 for(auto shape : {std::pair<unsigned,unsigned>{2,2},{66,18},{126,30},{128,80},{716,236},{1920,1080},{3840,2160}}) {
  auto [w,h]=shape; ShieldNv12Layout l{},t{};
  assert(shield_nv12_layout(w,h,l));
  assert(shield_decoder_tiled_surface_layout(w,h,1,t));
  std::vector<uint8_t> source(t.bytes),out(l.bytes,0xcd),expected(l.bytes,0xcd);
  // Independent coordinate-to-address equation for Tegra block-linear layout.
  for(unsigned p=0;p<2;++p) for(unsigned y=0;y<(p?h/2:h);++y) for(unsigned x=0;x<w;++x) {
   size_t plane=p?l.chroma_offset:0;
   size_t a=plane+(y/16)*size_t(l.pitch)*16+(x/64)*1024+
     ((y%16)/8)*512+((x%64)/32)*256+((y%8)/2)*64+((x%32)/16)*32+(y%2)*16+x%16;
   uint8_t v=(x*17+y*31+p*53)%251;
   source.at(a)=v;expected.at(plane+y*size_t(l.pitch)+x)=v;
  }
  assert(shield_download_tiled_nv12(out.data(),out.size(),source.data(),source.size(),w,h,l.pitch));
  assert(out==expected);
  for(unsigned workers : {2,4}) {
   std::fill(out.begin(),out.end(),0xcd);
   std::array<std::thread,4> threads;
   for(unsigned i=0;i<workers;++i) threads[i]=std::thread([&,i] {
    assert(shield_download_tiled_nv12(out.data(),out.size(),source.data(),source.size(),w,h,l.pitch,i,workers));
   });
   for(unsigned i=0;i<workers;++i)threads[i].join();
   assert(out==expected);
  }
  assert(!shield_download_tiled_nv12(out.data(),out.size(),source.data(),source.size(),w,h,l.pitch,0,0));
  assert(!shield_download_tiled_nv12(out.data(),out.size(),source.data(),source.size(),w,h,l.pitch,4,4));
  assert(!shield_download_tiled_nv12(out.data(),out.size(),source.data(),source.size(),w,h,l.pitch,0,5));
  assert(!shield_download_tiled_nv12(out.data(),out.size()-1,source.data(),source.size(),w,h,l.pitch));
  assert(!shield_download_tiled_nv12(out.data(),out.size(),source.data(),source.size()-1,w,h,l.pitch));
  assert(!shield_download_tiled_nv12(out.data(),out.size(),source.data(),source.size(),w,h,l.pitch+256));
  assert(!shield_download_tiled_nv12(out.data(),out.size(),source.data(),source.size(),w-1,h,l.pitch));
 }
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'check.cpp';source.write_text(code)
            for compiler, runner in [('g++', []), ('aarch64-linux-gnu-g++', ['qemu-aarch64','-L','/usr/aarch64-linux-gnu'])]:
                binary=Path(tmp)/compiler
                subprocess.run([compiler,'-std=c++17','-pthread','-O2','-Wall','-Wextra','-Werror','-I'+str(ROOT/'debian'),str(source),'-o',str(binary)],check=True,capture_output=True)
                subprocess.run(runner+[str(binary)],check=True,timeout=20)
