// Two embedded Main8 frames only: IDR then the first P picture, with no B pictures.
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <fcntl.h>
#include <unistd.h>
#include <sys/utsname.h>
#include <vector>
#include "engines/nvdec.h"
#include "decoder-tiled-download.h"
#include "hevc-known-inputs.h"
int main(int argc,char **argv){
 if(argc==2&&!strcmp(argv[1],"--describe")){puts("HEVC_FIRST_IP_ONLY frames=2 width=192 height=192 scratch=880640");return 0;}
 const char *flag=getenv("SHIELD_HEVC_FIRST_IP_TEST");
 if(argc!=2||strcmp(argv[1],"--run-first-ip")||!flag||strcmp(flag,"1")){fputs("Explicit two-frame opt-in required\n",stderr);return 64;}
 struct utsname name{};if(uname(&name)||strcmp(name.release,"7.3.3-shield-vic-test"))return 65;
 int fd=open("/dev/dri/renderD128",O_RDWR|O_CLOEXEC);if(fd<0)return 66;
 DrmDevice dev(fd);close(fd);NvdecDevice decoder(dev);if(decoder.open())return 67;
 GemBuffer first(dev),second(dev),input(dev);GemBuffer *outputs[]={&first,&second};
 if(first.allocate(73728)||second.allocate(73728)||input.allocate(8192))return 68;
 void *bytes=input.map();if(!bytes)return 69;
 for(unsigned frame=0;frame<2;++frame){
  void *pixels=outputs[frame]->map();if(!pixels)return 69;memset(pixels,0,73728);memset(bytes,0,8192);memcpy(bytes,hevc_slice_for(frame),hevc_slice_size(frame));
  NvdecOp op;op.setCodec(NvdecCodec::HEVC);memcpy(op.hevcConfig().data(),hevc_picture_for(frame),276);
  NvdecOp::Surface surf;surf.bo=outputs[frame];surf.width=surf.height=192;surf.pitch=256;op.setOutput(surf);op.setSliceData(&input);op.setSliceDataLength(hevc_slice_size(frame));op.setNumSlices(1);
  if(decoder.run(op))return 70;
  std::vector<uint8_t> linear(73728);if(!shield_download_tiled_nv12(linear.data(),linear.size(),pixels,73728,192,192,256))return 71;
  for(unsigned plane=0;plane<2;++plane)for(unsigned y=0;y<(plane?96u:192u);++y)
   if(fwrite(linear.data()+(plane?49152:0)+y*256,1,192,stdout)!=192)return 72;
 }
 return fflush(stdout)?73:0;
}
