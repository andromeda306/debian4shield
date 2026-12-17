#ifndef SHIELD_DECODER_VPP_CONTRACT_H
#define SHIELD_DECODER_VPP_CONTRACT_H
#include <cstdlib>
#include <cstring>
#include <initializer_list>
#include <va/va_vpp.h>
inline bool shield_vpp_enabled() {
    for(const char *key:{"SHIELD_VIC_VPP_TEST","SHIELD_VIC_HALF_TEST","SHIELD_VIC_BILINEAR_TEST"}) {
        const char *v=std::getenv(key);if(!v||std::strcmp(v,"1"))return false;
    }
    return !std::getenv("SHIELD_CPU_DETILE");
}
inline bool shield_vpp_rect(const VARectangle *r,unsigned w,unsigned h) {
    return !r||(!r->x&&!r->y&&r->width==w&&r->height==h);
}
inline bool shield_vpp_contract(const VAProcPipelineParameterBuffer& p) {
    if(!shield_vpp_enabled()||!shield_vpp_rect(p.surface_region,3840,2160)||
       !shield_vpp_rect(p.output_region,1920,1080)||p.pipeline_flags||
       (p.filter_flags!=VA_FRAME_PICTURE && p.filter_flags!=(VA_FRAME_PICTURE|VA_FILTER_SCALING_FAST))||
       p.num_filters||p.num_forward_references||p.num_backward_references||
       p.rotation_state!=VA_ROTATION_NONE||p.mirror_state!=VA_MIRROR_NONE||p.blend_state||
       p.num_additional_outputs||p.input_surface_flag||p.output_surface_flag||
       p.processing_mode!=VAProcDefaultMode||p.output_hdr_metadata||
       p.surface_color_standard!=p.output_color_standard||
       (p.surface_color_standard!=VAProcColorStandardNone&&p.surface_color_standard!=VAProcColorStandardBT601&&p.surface_color_standard!=VAProcColorStandardBT709))return false;
    const auto &a=p.input_color_properties,&b=p.output_color_properties;
    if(a.color_range!=b.color_range||a.chroma_sample_location!=b.chroma_sample_location||
       a.colour_primaries!=b.colour_primaries||a.transfer_characteristics!=b.transfer_characteristics||
       a.matrix_coefficients!=b.matrix_coefficients||a.color_range>VA_SOURCE_RANGE_FULL)return false;
    for(auto x:p.va_reserved)if(x)return false;
    for(auto x:a.reserved)if(x)return false;
    for(auto x:b.reserved)if(x)return false;
    return true;
}
#endif
