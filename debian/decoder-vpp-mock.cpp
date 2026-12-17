// Allocation-only test shim. Never load on physical hardware.
#include <cassert>
#include <libdrm/drm_fourcc.h>
#include "engines/vic.h"
static unsigned calls;
extern "C" unsigned shield_test_vic_calls(){return calls;}
int VicDevice::open(){return 0;}
int VicDevice::run(VicOp &op){
 const auto &src=op.input(0),&dst=op.output();
 assert(src.bo&&dst.bo&&src.bo!=dst.bo);
 assert(src.width==3840&&src.height==2160&&src.format==DRM_FORMAT_MOD_NVIDIA_16BX2_BLOCK_TWO_GOB);
 assert(dst.width==1920&&dst.height==1080&&dst.format==DRM_FORMAT_MOD_LINEAR);
 assert(src.fourcc==DRM_FORMAT_NV12&&dst.fourcc==DRM_FORMAT_NV12);
 assert(src.bo->size()>=3840*2160*3/2&&dst.bo->size()>=2048*1088*3/2);
 ++calls;return 0;
}
