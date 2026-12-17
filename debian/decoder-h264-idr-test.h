#ifndef SHIELD_H264_IDR_TEST_H
#define SHIELD_H264_IDR_TEST_H
#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <va/va.h>

// Explicit bounded diagnostic modes: tiny IDR/I/P/High or HD High pictures.
// HD benchmarks allow48 jobs; fields, high bit depth and retries stay excluded.
inline bool shield_h264_benchmark_enabled() {
    const char *value=std::getenv("SHIELD_H264_BENCH_TEST");
    return value&&!std::strcmp(value,"1");
}
inline bool shield_h264_hd_enabled() {
    const char *value=std::getenv("SHIELD_H264_HD_TEST");
    return value&&!std::strcmp(value,"1");
}
inline bool shield_h264_tiny_high_enabled() {
    const char *value=std::getenv("SHIELD_H264_TINY_HIGH_TEST");
    return (value&&!std::strcmp(value,"1")) || shield_h264_hd_enabled();
}
inline bool shield_h264_tiny_ip_enabled() {
    const char *value=std::getenv("SHIELD_H264_TINY_IP_TEST");
    return value&&!std::strcmp(value,"1");
}
inline bool shield_h264_idr_test_enabled() {
    const char *value=std::getenv("SHIELD_H264_IDR_TEST");
    return value&&!std::strcmp(value,"1");
}
inline bool shield_h264_idr_parameters(const VAPictureParameterBufferH264& p,
    const VASliceParameterBufferH264& s,const VAIQMatrixBufferH264& iq)
{
    if((!shield_h264_idr_test_enabled() && !shield_h264_tiny_ip_enabled() && !shield_h264_tiny_high_enabled()) || !(shield_h264_hd_enabled() ?
          ((p.picture_width_in_mbs_minus1==119 && p.picture_height_in_mbs_minus1==67) ||
           (p.picture_width_in_mbs_minus1==239 && p.picture_height_in_mbs_minus1==134)) :
          (p.picture_width_in_mbs_minus1==7 && p.picture_height_in_mbs_minus1==4)) || p.bit_depth_luma_minus8 || p.bit_depth_chroma_minus8 ||
       p.num_ref_frames>(shield_h264_hd_enabled()?16:shield_h264_tiny_high_enabled()?4:1) || (!shield_h264_benchmark_enabled() && p.frame_num>15) || p.CurrPic.picture_id==VA_INVALID_SURFACE ||
       (p.CurrPic.flags&(VA_PICTURE_H264_INVALID|VA_PICTURE_H264_TOP_FIELD|VA_PICTURE_H264_BOTTOM_FIELD)) ||
       p.seq_fields.bits.chroma_format_idc!=1 || !p.seq_fields.bits.frame_mbs_only_flag ||
       p.seq_fields.bits.mb_adaptive_frame_field_flag || p.seq_fields.bits.residual_colour_transform_flag ||
       p.pic_fields.bits.field_pic_flag || (p.pic_fields.bits.entropy_coding_mode_flag && !shield_h264_tiny_high_enabled()) ||
       (p.pic_fields.bits.transform_8x8_mode_flag && !shield_h264_tiny_high_enabled()) || (p.pic_fields.bits.weighted_pred_flag && !shield_h264_tiny_high_enabled()) ||
       p.pic_fields.bits.weighted_bipred_idc>(shield_h264_tiny_high_enabled()?2:0) ||
       (s.slice_type%5!=2 && !((shield_h264_tiny_ip_enabled() || shield_h264_tiny_high_enabled()) && s.slice_type%5==0) && !(shield_h264_tiny_high_enabled() && s.slice_type%5==1)) || s.first_mb_in_slice ||
       s.slice_data_flag!=VA_SLICE_DATA_FLAG_ALL || !s.slice_data_size ||
       s.slice_data_bit_offset>=uint64_t(s.slice_data_size)*8 ||
       p.pic_init_qp_minus26 < -26 || p.pic_init_qp_minus26 > 25 ||
       p.chroma_qp_index_offset < -12 || p.chroma_qp_index_offset > 12 ||
       p.second_chroma_qp_index_offset < -12 || p.second_chroma_qp_index_offset > 12)
        return false;
    unsigned refs=0;
    for(const auto &r:p.ReferenceFrames) {
        if(r.picture_id==VA_INVALID_SURFACE && (r.flags&VA_PICTURE_H264_INVALID)) continue;
        if(r.picture_id==VA_INVALID_SURFACE || r.picture_id==p.CurrPic.picture_id ||
           !(r.flags&VA_PICTURE_H264_SHORT_TERM_REFERENCE) ||
           (r.flags&(VA_PICTURE_H264_INVALID|VA_PICTURE_H264_TOP_FIELD|VA_PICTURE_H264_BOTTOM_FIELD|VA_PICTURE_H264_LONG_TERM_REFERENCE))) return false;
        ++refs;
    }
    if ((s.slice_type%5==2 && (refs || p.frame_num)) || (s.slice_type%5==0 && (!refs || (!shield_h264_tiny_high_enabled() && refs!=1))) || (s.slice_type%5==1 && refs<2)) return false;
    const auto *a=reinterpret_cast<const uint8_t*>(iq.ScalingList4x4);
    const auto *b=reinterpret_cast<const uint8_t*>(iq.ScalingList8x8);
    return std::all_of(a,a+96,[](uint8_t x){return x!=0;}) &&
           std::all_of(b,b+128,[](uint8_t x){return x!=0;});
}
#endif
