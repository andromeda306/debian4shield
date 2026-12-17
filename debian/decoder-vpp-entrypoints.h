// Included only by the separate experiment, after DriverData/FUNC definitions.
#include <va/va_backend_vpp.h>
#include "decoder-vpp-contract.h"
#include "decoder-vic-session.h"
#include "decoder-vpp-download.h"
constexpr VAConfigID CONFIG_VPP=1003;
static VAStatus shield_vpp_context(DriverData *dd,unsigned w,unsigned h,int flag,
    VASurfaceID *targets,int count,VAContextID *id) {
    if(!shield_vpp_enabled())return VA_STATUS_ERROR_UNSUPPORTED_ENTRYPOINT;
    if(!id||w!=1920||h!=1080||flag!=VA_PROGRESSIVE||count<0||count>64||(count&&!targets))
        return VA_STATUS_ERROR_INVALID_PARAMETER;
    for(int i=0;i<count;++i){auto *s=dd->objects.surface(targets[i]);
        if(!s||s->width!=1920||s->height!=1080)return VA_STATUS_ERROR_INVALID_SURFACE;}
    try{auto *c=dd->objects.createContext(id);if(!c)return VA_STATUS_ERROR_ALLOCATION_FAILED;c->vpp=true;}
    catch(const std::bad_alloc&){return VA_STATUS_ERROR_ALLOCATION_FAILED;}
    return VA_STATUS_SUCCESS;
}
static VAStatus shield_vpp_begin(DriverData *dd,Context *c,Surface *s,VASurfaceID id) {
    if(!shield_vpp_enabled()||c->picture_started||c->vpp_frames>=shield_vpp_frame_limit())
        return VA_STATUS_ERROR_OPERATION_FAILED;
    auto *b=dd->objects.buffer(s->buffer);
    if(s->width!=1920||s->height!=1080||s->format!=VA_FOURCC_NV12||!b||!b->gem||b->map_count)
        return VA_STATUS_ERROR_INVALID_SURFACE;
    ShieldNv12Layout layout{};
    if(!shield_nv12_layout(s->width,s->height,layout)||s->pitch!=layout.pitch||b->gem->size()<layout.bytes)
        return VA_STATUS_ERROR_INVALID_SURFACE;
    c->picture_storage={};c->picture_storage[0]=b->gem;c->vpp_output=id;
    c->picture_started=true;c->picture_ready=false;return VA_STATUS_SUCCESS;
}
static VAStatus shield_vpp_render(DriverData *dd,Context *c,VABufferID *ids,int count) {
    if(!shield_vpp_enabled()||!c->picture_started)return VA_STATUS_ERROR_INVALID_CONTEXT;
    bool previous=c->picture_ready;c->picture_ready=false;c->picture_storage[1].reset();
    if(previous||!ids||count!=1)return VA_STATUS_ERROR_INVALID_PARAMETER;
    auto *b=dd->objects.buffer(ids[0]);
    if(!b||!b->application_owned||b->type!=VAProcPipelineParameterBufferType||b->map_count||
       b->num_elements!=1||b->element_size!=sizeof(VAProcPipelineParameterBuffer)||b->data.size()!=sizeof(VAProcPipelineParameterBuffer))
        return VA_STATUS_ERROR_INVALID_BUFFER;
    VAProcPipelineParameterBuffer params{};std::memcpy(&params,b->data.data(),sizeof(params));
    if(!shield_vpp_contract(params)||params.surface==c->vpp_output)return VA_STATUS_ERROR_INVALID_PARAMETER;
    auto *s=dd->objects.surface(params.surface);
    if(!s||s->linear||s->width!=3840||s->height!=2160||s->format!=VA_FOURCC_NV12)
        return VA_STATUS_ERROR_INVALID_SURFACE;
    auto *source=dd->objects.buffer(s->buffer);ShieldNv12Layout layout{};
    if(!source||!source->gem||source->map_count||!shield_nv12_layout(s->width,s->height,layout)||
       s->pitch!=layout.pitch||source->gem->size()<layout.bytes)return VA_STATUS_ERROR_INVALID_BUFFER;
    c->picture_storage[1]=source->gem;c->vpp_source=params.surface;c->picture_ready=true;
    return VA_STATUS_SUCCESS;
}
static VAStatus shield_vpp_end(DriverData *dd,Context *c) {
    bool ready=c->picture_started&&c->picture_ready;
    c->picture_started=false;c->picture_ready=false;
    if(!shield_vpp_enabled()||!ready||c->vpp_frames>=shield_vpp_frame_limit())return VA_STATUS_ERROR_INVALID_PARAMETER;
    auto *out=dd->objects.surface(c->vpp_output),*in=dd->objects.surface(c->vpp_source);
    if(!out||!in)return VA_STATUS_ERROR_INVALID_SURFACE;
    auto *ob=dd->objects.buffer(out->buffer),*ib=dd->objects.buffer(in->buffer);
    if(!ob||!ib||ob->gem!=c->picture_storage[0]||ib->gem!=c->picture_storage[1]||ob->map_count||ib->map_count)
        return VA_STATUS_ERROR_INVALID_BUFFER;
    VicOp op;VicOp::Surface src,dst;
    src.bo=ib->gem.get();src.width=in->width;src.height=in->height;src.pitch=in->pitch;
    src.fourcc=DRM_FORMAT_NV12;src.format=DRM_FORMAT_MOD_NVIDIA_16BX2_BLOCK_TWO_GOB;
    dst.bo=ob->gem.get();dst.width=out->width;dst.height=out->height;dst.pitch=out->pitch;
    dst.fourcc=DRM_FORMAT_NV12;dst.format=DRM_FORMAT_MOD_LINEAR;
    op.setSurface(0,src);op.setOutput(dst);
    if(dd->vic->open()||dd->vic->run(op))return VA_STATUS_ERROR_OPERATION_FAILED;
    out->linear=true;++c->vpp_frames;return VA_STATUS_SUCCESS;
}
FUNC(QueryVideoProcFilters,VAContextID id,VAProcFilterType *filters,unsigned *count) {
    SHIELD_API_GUARD;
    if(!shield_vpp_enabled())return VA_STATUS_ERROR_UNSUPPORTED_ENTRYPOINT;
    auto *c=DRIVER_DATA->objects.context(id);
    if(!c||!c->vpp)return VA_STATUS_ERROR_INVALID_CONTEXT;
    if(!count)return VA_STATUS_ERROR_INVALID_PARAMETER;
    *count=0;return VA_STATUS_SUCCESS;
}
FUNC(QueryVideoProcFilterCaps,VAContextID id,VAProcFilterType type,void *caps,unsigned *count) {
    SHIELD_API_GUARD;return VA_STATUS_ERROR_UNSUPPORTED_FILTER;
}
FUNC(QueryVideoProcPipelineCaps,VAContextID id,VABufferID *filters,unsigned n,VAProcPipelineCaps *caps) {
    SHIELD_API_GUARD;
    if(!shield_vpp_enabled())return VA_STATUS_ERROR_UNSUPPORTED_ENTRYPOINT;
    auto *c=DRIVER_DATA->objects.context(id);
    if(!c||!c->vpp)return VA_STATUS_ERROR_INVALID_CONTEXT;
    if(!caps||n)return VA_STATUS_ERROR_INVALID_PARAMETER;
    static VAProcColorStandardType colors[]={VAProcColorStandardNone,VAProcColorStandardBT601,VAProcColorStandardBT709};
    static uint32_t formats[]={VA_FOURCC_NV12};
    *caps={};caps->filter_flags=VA_FILTER_SCALING_FAST;
    caps->input_color_standards=colors;caps->num_input_color_standards=3;
    caps->output_color_standards=colors;caps->num_output_color_standards=3;
    caps->num_input_pixel_formats=caps->num_output_pixel_formats=1;
    caps->input_pixel_format=caps->output_pixel_format=formats;
    caps->min_input_width=caps->max_input_width=3840;caps->min_input_height=caps->max_input_height=2160;
    caps->min_output_width=caps->max_output_width=1920;caps->min_output_height=caps->max_output_height=1080;
    return VA_STATUS_SUCCESS;
}
