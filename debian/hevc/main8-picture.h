#ifndef SHIELD_HEVC_MAIN8_PICTURE_H
#define SHIELD_HEVC_MAIN8_PICTURE_H
#include <cerrno>
#include <cstdint>
#include <cstring>
#include <va/va.h>
// Include the pinned public NVIDIA header before this file. No device access.
struct ShieldHevcSyntax {
    bool deblocking_control_present = false; // Not present in VAAPI long format.
    unsigned skip_length = 0; // Derived from the bitstream, NOT slice_data_byte_offset.
};
static inline int shield_hevc_main8_picture(const VAPictureParameterBufferHEVC &p,
    const VASliceParameterBufferHEVC &s, const ShieldHevcSyntax &syntax,
    unsigned pitch, unsigned stream_bytes, nvdec_hevc_pic_s &result)
{
    // First proof is exactly one 192x192 Main8 base-layer IDR. No references.
    if (p.pic_width_in_luma_samples!=192 || p.pic_height_in_luma_samples!=192 ||
        p.CurrPic.picture_id==VA_INVALID_SURFACE || p.CurrPic.flags ||
        p.bit_depth_luma_minus8 || p.bit_depth_chroma_minus8 ||
        p.pic_fields.bits.chroma_format_idc!=1 || p.pic_fields.bits.ReservedBits ||
        p.slice_parsing_fields.bits.ReservedBits || s.LongSliceFlags.fields.reserved ||
        p.pic_fields.bits.separate_colour_plane_flag || p.pic_fields.bits.pcm_enabled_flag ||
        p.pic_fields.bits.scaling_list_enabled_flag || p.pic_fields.bits.tiles_enabled_flag ||
        p.pic_fields.bits.entropy_coding_sync_enabled_flag ||
        p.slice_parsing_fields.bits.sample_adaptive_offset_enabled_flag ||
        p.slice_parsing_fields.bits.dependent_slice_segments_enabled_flag ||
        p.slice_parsing_fields.bits.output_flag_present_flag || p.num_extra_slice_header_bits ||
        !p.slice_parsing_fields.bits.IdrPicFlag || !p.slice_parsing_fields.bits.RapPicFlag ||
        !p.slice_parsing_fields.bits.IntraPicFlag || s.LongSliceFlags.fields.slice_type!=2 ||
        !s.LongSliceFlags.fields.LastSliceOfPic || s.LongSliceFlags.fields.dependent_slice_segment_flag ||
        s.LongSliceFlags.fields.color_plane_id || s.LongSliceFlags.fields.slice_sao_luma_flag ||
        s.LongSliceFlags.fields.slice_sao_chroma_flag || s.LongSliceFlags.fields.slice_temporal_mvp_enabled_flag ||
        s.slice_segment_address || s.slice_data_flag!=VA_SLICE_DATA_FLAG_ALL ||
        syntax.skip_length || syntax.deblocking_control_present ||
        p.num_short_term_ref_pic_sets || p.num_long_term_ref_pic_sps ||
        pitch<192 || pitch>4096 || pitch%256 || !stream_bytes || stream_bytes>65536)
        return -EOPNOTSUPP;
    for (const auto &ref:p.ReferenceFrames)
        if (ref.picture_id!=VA_INVALID_SURFACE || !(ref.flags&VA_PICTURE_HEVC_INVALID)) return -EINVAL;
    if (p.log2_min_luma_coding_block_size_minus3>3 ||
        p.log2_diff_max_min_luma_coding_block_size>3 ||
        p.log2_min_luma_coding_block_size_minus3+p.log2_diff_max_min_luma_coding_block_size>3 ||
        p.log2_min_transform_block_size_minus2>3 || p.log2_diff_max_min_transform_block_size>3 ||
        p.log2_min_transform_block_size_minus2+p.log2_diff_max_min_transform_block_size>3 ||
        p.max_transform_hierarchy_depth_inter>4 || p.max_transform_hierarchy_depth_intra>4 ||
        p.init_qp_minus26 < -26 || p.init_qp_minus26>25 || p.diff_cu_qp_delta_depth>3 ||
        p.num_ref_idx_l0_default_active_minus1>14 || p.num_ref_idx_l1_default_active_minus1>14 ||
        p.log2_parallel_merge_level_minus2>2 || p.pps_cb_qp_offset < -12 || p.pps_cb_qp_offset>12 ||
        p.pps_cr_qp_offset < -12 || p.pps_cr_qp_offset>12 ||
        p.pps_beta_offset_div2 < -6 || p.pps_beta_offset_div2>6 ||
        p.pps_tc_offset_div2 < -6 || p.pps_tc_offset_div2>6) return -EINVAL;
    nvdec_hevc_pic_s c{};
    c.stream_len=stream_bytes; c.sw_start_code_e=1;
    c.framestride[0]=c.framestride[1]=pitch;
    c.colMvBuffersize=9; c.HevcSaoBufferOffset=360; c.HevcBsdCtrlOffset=3240;
    c.pic_width_in_luma_samples=c.pic_height_in_luma_samples=192;
    c.chroma_format_idc=1;c.bit_depth_luma=c.bit_depth_chroma=8;
    c.log2_min_luma_coding_block_size=p.log2_min_luma_coding_block_size_minus3+3;
    c.log2_max_luma_coding_block_size=c.log2_min_luma_coding_block_size+p.log2_diff_max_min_luma_coding_block_size;
    c.log2_min_transform_block_size=p.log2_min_transform_block_size_minus2+2;
    c.log2_max_transform_block_size=c.log2_min_transform_block_size+p.log2_diff_max_min_transform_block_size;
    c.max_transform_hierarchy_depth_inter=p.max_transform_hierarchy_depth_inter;
    c.max_transform_hierarchy_depth_intra=p.max_transform_hierarchy_depth_intra;
#define PF(out,in) c.out=p.pic_fields.bits.in
    PF(amp_enable_flag,amp_enabled_flag);PF(strong_intra_smoothing_enabled_flag,strong_intra_smoothing_enabled_flag);
    PF(sign_data_hiding_enabled_flag,sign_data_hiding_enabled_flag);PF(constrained_intra_pred_flag,constrained_intra_pred_flag);
    PF(transform_skip_enabled_flag,transform_skip_enabled_flag);PF(cu_qp_delta_enabled_flag,cu_qp_delta_enabled_flag);
    PF(weighted_pred_flag,weighted_pred_flag);PF(weighted_bipred_flag,weighted_bipred_flag);
    PF(transquant_bypass_enabled_flag,transquant_bypass_enabled_flag);
    PF(loop_filter_across_slices_enabled_flag,pps_loop_filter_across_slices_enabled_flag);
#undef PF
#define SF(name) c.name=p.slice_parsing_fields.bits.name
    SF(sps_temporal_mvp_enabled_flag);SF(cabac_init_present_flag);
    SF(pps_slice_chroma_qp_offsets_present_flag);SF(deblocking_filter_override_enabled_flag);
    SF(lists_modification_present_flag);SF(slice_segment_header_extension_present_flag);
#undef SF
    c.pps_deblocking_filter_disabled_flag=p.slice_parsing_fields.bits.pps_disable_deblocking_filter_flag;
    c.num_ref_idx_l0_default_active=p.num_ref_idx_l0_default_active_minus1+1;
    c.num_ref_idx_l1_default_active=p.num_ref_idx_l1_default_active_minus1+1;
    c.init_qp=p.init_qp_minus26+26;c.diff_cu_qp_delta_depth=p.diff_cu_qp_delta_depth;
    c.pps_cb_qp_offset=p.pps_cb_qp_offset;c.pps_cr_qp_offset=p.pps_cr_qp_offset;
    // libva stores beta/tc divided by two; NVIDIA's picture fields use full offsets.
    c.pps_beta_offset=p.pps_beta_offset_div2*2;c.pps_tc_offset=p.pps_tc_offset_div2*2;
    c.log2_parallel_merge_level=p.log2_parallel_merge_level_minus2+2;
    c.IDR_picture_flag=c.RAP_picture_flag=1;c.pattern_id=2;
    // Reference list arrays/current slot zero are correct only for this first IDR.
    result=c;return 0;
}
#endif
