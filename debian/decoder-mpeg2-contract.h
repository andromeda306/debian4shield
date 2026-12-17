#ifndef SHIELD_DECODER_MPEG2_CONTRACT_H
#define SHIELD_DECODER_MPEG2_CONTRACT_H
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <va/va.h>
#include "decoder-tiled-surface-layout.h"

// Deliberately limited progressive/frame-DCT420 contract, not a bitstream parser
// or full MPEG2 conformance claim. This gate runs before opening the engine.
inline VAStatus shield_mpeg2_picture_contract(const VAPictureParameterBufferMPEG2& p,
    const VAIQMatrixBufferMPEG2& iq,uint32_t width,uint32_t height,uint32_t pitch,
    uint64_t bytes,const void *output,const void *forward,const void *backward,
    uint64_t forward_bytes,uint64_t backward_bytes)
{
    const auto &flags=p.picture_coding_extension.bits;
    ShieldNv12Layout layout{};
    if (!output || !shield_decoder_tiled_surface_layout(width,height,1,layout) ||
        pitch!=layout.pitch || bytes<layout.bytes) return VA_STATUS_ERROR_INVALID_SURFACE;
    if (!p.horizontal_size || !p.vertical_size || (p.horizontal_size|p.vertical_size)&1 ||
        p.horizontal_size>width || p.vertical_size>height ||
        ((uint32_t(p.horizontal_size)+15)/16)!=(width+15)/16 ||
        ((uint32_t(p.vertical_size)+15)/16)!=(height+15)/16 ||
        p.picture_coding_type<1 || p.picture_coding_type>3 ||
        (uint32_t(p.f_code)&~0xffffu) || (p.picture_coding_extension.value&~0x1fffu))
        return VA_STATUS_ERROR_INVALID_PARAMETER;
    if (p.vertical_size>2800 || flags.picture_structure!=3 || !flags.progressive_frame ||
        !flags.frame_pred_frame_dct || !flags.is_first_field || flags.repeat_first_field ||
        flags.concealment_motion_vectors) return VA_STATUS_ERROR_UNIMPLEMENTED;
    if ((p.forward_reference_picture!=VA_INVALID_SURFACE)!=bool(forward) ||
        (p.backward_reference_picture!=VA_INVALID_SURFACE)!=bool(backward) ||
        (forward && (forward==output || forward_bytes<layout.bytes)) ||
        (backward && (backward==output || backward_bytes<layout.bytes)))
        return VA_STATUS_ERROR_INVALID_SURFACE;
    if ((p.picture_coding_type==1 && (forward||backward)) ||
        (p.picture_coding_type==2 && (!forward||backward)) ||
        (p.picture_coding_type==3 && (!forward||!backward)))
        return VA_STATUS_ERROR_INVALID_SURFACE;
    for(unsigned i=0;i<(p.picture_coding_type==1?0u:p.picture_coding_type==2?2u:4u);++i) {
        unsigned code=(p.f_code>>(12-4*i))&15;
        if(!code || code>9) return VA_STATUS_ERROR_INVALID_PARAMETER;
    }
    auto matrix=[](int32_t load,const uint8_t *values) {
        return (load==0 || load==1) && (!load ||
            std::all_of(values,values+64,[](uint8_t value){return value!=0;}));
    };
    if(!matrix(iq.load_intra_quantiser_matrix,iq.intra_quantiser_matrix) ||
       !matrix(iq.load_non_intra_quantiser_matrix,iq.non_intra_quantiser_matrix) ||
       !matrix(iq.load_chroma_intra_quantiser_matrix,iq.chroma_intra_quantiser_matrix) ||
       !matrix(iq.load_chroma_non_intra_quantiser_matrix,iq.chroma_non_intra_quantiser_matrix))
        return VA_STATUS_ERROR_INVALID_PARAMETER;
    if ((iq.load_chroma_intra_quantiser_matrix && (!iq.load_intra_quantiser_matrix ||
         std::memcmp(iq.chroma_intra_quantiser_matrix,iq.intra_quantiser_matrix,64))) ||
        (iq.load_chroma_non_intra_quantiser_matrix && (!iq.load_non_intra_quantiser_matrix ||
         std::memcmp(iq.chroma_non_intra_quantiser_matrix,iq.non_intra_quantiser_matrix,64))))
        return VA_STATUS_ERROR_UNIMPLEMENTED;
    return VA_STATUS_SUCCESS;
}

inline VAStatus shield_mpeg2_slice_contract(const VASliceParameterBufferMPEG2& p,
    const uint8_t *data,uint64_t size,uint32_t width,uint32_t height)
{
    if (!data || size<5 || p.slice_data_size!=size ||
        p.slice_data_flag!=VA_SLICE_DATA_FLAG_ALL || p.macroblock_offset<38 ||
        p.macroblock_offset>=size*8 || p.quantiser_scale_code<1 || p.quantiser_scale_code>31 ||
        p.slice_horizontal_position>=(width+15)/16 || p.slice_vertical_position>=(height+15)/16 ||
        data[0] || data[1] || data[2]!=1 || !data[3] || data[3]>0xaf ||
        uint32_t(data[3]-1)!=p.slice_vertical_position ||
        (data[4]>>3)!=p.quantiser_scale_code || p.intra_slice_flag<0 || p.intra_slice_flag>1 ||
        ((data[4]>>2)&1)!=p.intra_slice_flag) return VA_STATUS_ERROR_INVALID_PARAMETER;
    // Extended slice headers need a reviewed parser before accepting them.
    if(p.intra_slice_flag || p.macroblock_offset!=38) return VA_STATUS_ERROR_UNIMPLEMENTED;
    return VA_STATUS_SUCCESS;
}
#endif
