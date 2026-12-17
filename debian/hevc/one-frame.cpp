// Explicit one-job executable. Inputs are embedded and validated by the host builder.
#include <cassert>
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
int main(int argc,char **argv) {
    if(argc==2 && !strcmp(argv[1],"--describe")) {
        printf("HEVC_MAIN8_ONE_IDR_ONLY picture=%zu payload=%zu scratch=880640 surfaces=17 width=192 height=192\n",sizeof(hevc_picture),sizeof(hevc_slice));
        return 0;
    }
    const char *flag=getenv("SHIELD_HEVC_ONE_IDR_TEST");
    if(argc!=2 || strcmp(argv[1],"--run-one-main8") || !flag || strcmp(flag,"1")) {
        fprintf(stderr,"Explicit one-job opt-in required\n");return 64;
    }
    struct utsname name{};
    if(uname(&name) || strcmp(name.release,"7.3.3-shield-vic-test"))return 65;
    int fd=open("/dev/dri/renderD128",O_RDWR|O_CLOEXEC);if(fd<0)return 66;
    DrmDevice device(fd);close(fd);NvdecDevice decoder(device);
    if(decoder.open())return 67;
    GemBuffer output(device),input(device);
    if(output.allocate(73728) || input.allocate(8192))return 68;
    void *pixels=output.map(),*bytes=input.map();if(!pixels||!bytes)return 69;
    memset(pixels,0,output.size());memset(bytes,0,input.size());memcpy(bytes,hevc_slice,sizeof(hevc_slice));
    NvdecOp op;op.setCodec(NvdecCodec::HEVC);
    memcpy(op.hevcConfig().data(),hevc_picture,sizeof(hevc_picture));
    NvdecOp::Surface surface;surface.bo=&output;surface.width=surface.height=192;surface.pitch=256;
    op.setOutput(surface);op.setSliceData(&input);op.setSliceDataLength(sizeof(hevc_slice));op.setNumSlices(1);
    if(decoder.run(op))return 70;
    std::vector<uint8_t> linear(73728);
    if(!shield_download_tiled_nv12(linear.data(),linear.size(),pixels,output.size(),192,192,256))return 71;
    // Output visible NV12 only, excluding pitch padding. Exactly 55296 bytes.
    for(unsigned plane=0;plane<2;++plane)
        for(unsigned y=0;y<(plane?96u:192u);++y)
            if(fwrite(linear.data()+(plane?49152:0)+y*256,1,192,stdout)!=192)return 72;
    return fflush(stdout)?73:0;
}
