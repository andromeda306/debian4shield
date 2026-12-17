// Isolated documented-format probe, never a generic decoder or Jellyfin backend.
#include "vic-byte-planes.h"
#include <cassert>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>
#include <fcntl.h>
#include <unistd.h>
#include <sys/utsname.h>
static unsigned value(unsigned x,unsigned y,bool uv){
 if(!uv)return 64+(x*3+y*5)%876;
 return (x&1)?128+((x/2)*7+y*11)%768:256+((x/2)*5+y*7)%512;
}
int main(int argc,char **argv){
 bool run=false,describe=false,fourk=false,uv=false,half=false;
 for(int i=1;i<argc;++i){
  if(!strcmp(argv[i],"--run-on-shield"))run=true;else if(!strcmp(argv[i],"--describe"))describe=true;
  else if(!strcmp(argv[i],"--four-k"))fourk=true;else if(!strcmp(argv[i],"--uv"))uv=true;else if(!strcmp(argv[i],"--half"))half=true;else return 64;
 }
 if(!run&&!describe)return 64;
 unsigned width=fourk?3840:192,height=fourk?2160:192;ShieldVicBytePlan p;
 if(!shield_vic_byte_plan(width,height,uv,half,p))return 64;
 if(describe){printf("{\"input_bytes\":%u,\"output_bytes\":%u,\"input_offset\":%u,\"width\":%u,\"height\":%u,\"out_width\":%u,\"out_height\":%u,\"source_format\":%u,\"output_format\":%u}\n",p.input.bytes,p.output.bytes,p.input_offset,p.width,p.height,p.out_width,p.out_height,uv?34:6,uv?7:1);return 0;}
 utsname kernel{};if(uname(&kernel)||strcmp(kernel.release,"7.3.3-shield-vic-test"))return 65;
 FILE *soc=fopen("/sys/devices/soc0/soc_id","r");char id[16]{};if(!soc)return 65;fread(id,1,sizeof(id)-1,soc);fclose(soc);if(strcmp(id,"33\n"))return 65;
 int fd=open("/dev/dri/renderD128",O_RDWR|O_CLOEXEC);if(fd<0)return 66;DrmDevice device(fd);close(fd);if(!device.isNewApi())return 66;
 GemBuffer input(device),output(device);if(input.allocate(p.input.bytes)||output.allocate(p.output.bytes))return 67;
 std::vector<uint8_t> tiled(p.input.bytes,0);
 for(unsigned plane=0;plane<2;++plane)for(unsigned y=0;y<(plane?height/2:height);++y)for(unsigned x=0;x<width;++x){
  unsigned bx=x*2;size_t a=(plane?p.input.chroma_offset:0)+(y/16)*size_t(p.input.pitch)*16+(bx/64)*1024+((y%16)/8)*512+((bx%64)/32)*256+((y%8)/2)*64+((bx%32)/16)*32+(y%2)*16+bx%16;
  uint16_t word=value(x,y,plane)<<6;memcpy(tiled.data()+a,&word,2);
 }
 void *source=input.map(),*target=output.map();if(!source||!target)return 67;memcpy(source,tiled.data(),tiled.size());memset(target,0,p.output.bytes);
 VicDevice vic(device);if(vic.open())return 68;VicOp operation;shield_vic_byte_op(operation,input,output,p,uv);
 int error=vic.run(operation);if(error){printf("{\"status\":\"VIC_EXECUTION_FAILED\",\"error\":%d}\n",error);return 69;}
 auto *pixels=static_cast<const uint8_t*>(target);uint64_t squared=0,absolute=0,bad=0;unsigned maximum=0,min_sample=255,max_sample=0;const unsigned components=uv?2:1;
 for(unsigned y=0;y<p.out_height;++y)for(unsigned x=0;x<p.out_width;++x)for(unsigned component=0;component<components;++component){
  unsigned sum=0,count=half?4:1;
  for(unsigned dy=0;dy<(half?2u:1u);++dy)for(unsigned dx=0;dx<(half?2u:1u);++dx){unsigned sx=x*(half?2:1)+dx,sy=y*(half?2:1)+dy;sum+=value(uv?sx*2+component:sx,sy,uv)>>2;}
  unsigned expected=(sum+count/2)/count,sample=pixels[size_t(y)*p.output_pitch_bytes+x*components+component];unsigned delta=sample>expected?sample-expected:expected-sample;squared+=uint64_t(delta)*delta;absolute+=delta;bad+=delta!=0;maximum=std::max(maximum,delta);min_sample=std::min(min_sample,sample);max_sample=std::max(max_sample,sample);
 }
 const uint64_t samples=uint64_t(p.out_width)*p.out_height*components;double psnr=squared?10*log10(255.0*255.0*samples/squared):100;
 bool ok=half?psnr>=40:bad==0;
 printf("{\"status\":\"%s\",\"plane\":\"%s\",\"half\":%s,\"samples\":%llu,\"psnr\":%.6f,\"mean_abs_error\":%.6f,\"max_error\":%u,\"different_samples\":%llu,\"min_sample\":%u,\"max_sample\":%u}\n",ok?"PASS_VIC_BYTE_PLANE":"FAIL_VIC_BYTE_PLANE",uv?"uv":"luma",half?"true":"false",(unsigned long long)samples,psnr,double(absolute)/samples,maximum,(unsigned long long)bad,min_sample,max_sample);
 return ok?0:70;
}
