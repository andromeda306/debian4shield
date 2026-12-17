// Included in the private driver after its buffer/surface definitions.
#include "decoder-linear-download.h"
static VAStatus shield_vpp_download(Surface *surface,Buffer *source,Image *image,
                                    const void *mapping,const ShieldNv12Layout &layout) {
    if(surface->width!=1920||surface->height!=1080)return VA_STATUS_ERROR_INVALID_PARAMETER;
    Buffer *target=image->buffer;target->cpu_download=false;
    if(target->gem || target->has_gem || target->data.size()!=layout.bytes)return VA_STATUS_ERROR_INVALID_BUFFER;
    std::array<bool,2> copied{};std::thread thread;
    auto copy=[&](unsigned worker){
        copied[worker]=shield_copy_linear_nv12(target->data.data(),target->data.size(),
            static_cast<const uint8_t*>(mapping),source->gem->size(),surface->pitch,
            image->description.pitches,image->description.offsets,worker,2);
    };
    try{thread=std::thread(copy,1);copy(0);}
    catch(const std::system_error&){if(thread.joinable())thread.join();return VA_STATUS_ERROR_ALLOCATION_FAILED;}
    thread.join();
    if(!copied[0]||!copied[1])return VA_STATUS_ERROR_OPERATION_FAILED;
    target->cpu_download=true;
    const char *trace=std::getenv("SHIELD_VIC_VPP_TRACE");
    if(trace&&!std::strcmp(trace,"1"))fprintf(stderr,"VPP_FAST_DOWNLOAD width=1920 height=1080 workers=2 cpu_image=1\n");
    return VA_STATUS_SUCCESS;
}
