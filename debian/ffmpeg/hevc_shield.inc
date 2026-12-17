/* Optional stream-driven Tegra210 decode integration for FFmpeg 8.1.3.
 * No embedded fixture data. FFmpeg parses the elementary stream and owns DPB,
 * timestamps and output frames; the synchronous DRM runtime owns GPU resources.
 */
#include "shield_hevc_runtime.h"
#include "shield_nvdec_drv.h"
static int ff_shield_hevc_output_shape(HEVCContext *s)
{
    AVFrame *frame=s->cur_frame->f;
    const HEVCSPS *sps=s->pps->sps;
    const int full_precision = s->shield_scale1080 == SHIELD_HEVC_SCALE_P010_HALF;
    if(!s->shield_scale1080)return 0;
    if(!s->shield_nvdec || sps->width!=3840 || sps->height!=2160 || (sps->bit_depth!=8 && sps->bit_depth!=10) ||
       frame->crop_left || frame->crop_right || frame->crop_top || frame->crop_bottom ||
       s->cur_frame->needs_fg)
        return AVERROR(ENOSYS);
    if (full_precision) {
        if (sps->bit_depth != 10 || frame->color_trc != AVCOL_TRC_SMPTE2084 ||
            frame->color_primaries != AVCOL_PRI_BT2020 || frame->colorspace != AVCOL_SPC_BT2020_NCL ||
            frame->color_range != AVCOL_RANGE_MPEG)
            return AVERROR(ENOSYS);
    } else if (s->avctx->color_trc != AVCOL_TRC_BT709 && s->avctx->color_trc != AVCOL_TRC_UNSPECIFIED) {
        return AVERROR(ENOSYS);
    }
    frame->width=1920;frame->height=1080;
    frame->format=full_precision ? AV_PIX_FMT_YUV420P10LE : AV_PIX_FMT_YUV420P;
    av_frame_side_data_remove_by_props(&frame->side_data,&frame->nb_side_data,AV_SIDE_DATA_PROP_SIZE_DEPENDENT);
    return 0;
}

static int ff_shield_hevc_slice(HEVCContext *s, const H2645NAL *nal)
{
    const HEVCPPS *pps=s->pps;
    const HEVCSPS *sps=pps->sps;
    const SliceHeader *sh=&s->sh;
    AVFrame *output=s->cur_frame->f;
    struct ShieldHevcFrame request={0};
    nvdec_hevc_pic_s c={0};
    unsigned vcl=0;
    int result;
    if(s->avctx->thread_count!=1 || s->avctx->hwaccel || s->nuh_layer_id ||
       s->cur_layer || !sh->first_slice_in_pic_flag ||
       sh->dependent_slice_segment_flag || sps->chroma_format_idc!=1 ||
       (sps->bit_depth!=8 && sps->bit_depth!=10) || sps->separate_colour_plane ||
       sps->pcm_enabled || pps->tiles_enabled_flag ||
       sps->range_extension || sps->multilayer_extension || sps->scc_extension ||
       pps->pps_range_extensions_flag || pps->pps_scc_extension_flag ||
       (s->rps[LT_CURR].nb_refs || s->rps[LT_FOLL].nb_refs) || s->rpu_buf || s->cur_frame->needs_fg ||
       output->flags&AV_FRAME_FLAG_INTERLACED ||
       output->width!=(s->shield_scale1080?1920:sps->width) || output->height!=(s->shield_scale1080?1080:sps->height) ||
       output->format!=(s->shield_scale1080 != SHIELD_HEVC_SCALE_VIC_SDR &&
                        sps->bit_depth == 10 ? AV_PIX_FMT_YUV420P10LE : AV_PIX_FMT_YUV420P))
        return AVERROR(ENOSYS);
    for(unsigned i=0;i<s->pkt.nb_nals;++i)if(s->pkt.nals[i].type<32)++vcl;
    if(vcl!=1 || (s->nal_unit_type>HEVC_NAL_RASL_R && !IS_IRAP(s)))
        return AVERROR(ENOSYS);
    request.abi=SHIELD_HEVC_RUNTIME_ABI;
    request.width=sps->width;request.height=sps->height;request.bit_depth=sps->bit_depth;
    request.poc=s->poc;request.idr=IS_IDR(s);request.scale1080=s->shield_scale1080;
    request.num_before=s->rps[ST_CURR_BEF].nb_refs;
    request.num_refs=request.num_before+s->rps[ST_CURR_AFT].nb_refs;
    if(request.num_refs>4)return AVERROR(ENOSYS);
    for(unsigned i=0;i<request.num_refs;++i){
        HEVCFrame *ref=i<request.num_before?s->rps[ST_CURR_BEF].ref[i]:
            s->rps[ST_CURR_AFT].ref[i-request.num_before];
        if(!ref || ref==s->cur_frame ||
           ref->flags&HEVC_FRAME_FLAG_UNAVAILABLE)return AVERROR_INVALIDDATA;
        request.ref_poc[i]=ref->poc;
    }
    for(unsigned set=ST_CURR_BEF;set<=ST_FOLL;++set)
        for(unsigned i=0;i<s->rps[set].nb_refs;++i){
            HEVCFrame *ref=s->rps[set].ref[i];
            if(!ref)return AVERROR_INVALIDDATA;
            /* A CRA seek may contain absent pre-seek ST_FOLL placeholders.
             * They are not used by this picture and have no GPU surface to
             * retain. Never suppress a missing current prediction reference.
             */
            if(set==ST_FOLL && (ref->flags&HEVC_FRAME_FLAG_UNAVAILABLE))continue;
            if(request.num_kept>=4)return AVERROR(ENOSYS);
            request.keep_poc[request.num_kept++]=ref->poc;
        }
    unsigned aw=(sps->width+63)&~63,ah=(sps->height+63)&~63;
    unsigned bytes=sps->bit_depth==10?2:1;
    c.stream_len=nal->raw_size+4;c.sw_start_code_e=1;c.disp_output_mode=bytes==2;
    c.framestride[0]=c.framestride[1]=((sps->width*bytes+255)&~255)/bytes;
    c.colMvBuffersize=(uint64_t)aw*ah/16/256;
    c.HevcSaoBufferOffset=480*ah/256;c.HevcBsdCtrlOffset=4320*ah/256;
    c.pic_width_in_luma_samples=sps->width;c.pic_height_in_luma_samples=sps->height;
    c.chroma_format_idc=1;c.bit_depth_luma=c.bit_depth_chroma=sps->bit_depth;
    if (sps->scaling_list_enabled) {
        const ScalingList *source = pps->scaling_list_data_present_flag ?
                                    &pps->scaling_list : &sps->scaling_list;
        struct ShieldHevcScalingLists *lists = &request.scaling_lists;

        c.scalingListEnable = 1;
        memcpy(lists->dc16, source->sl_dc[0], sizeof(lists->dc16));
        for (unsigned i = 0; i < 6; ++i) {
            memcpy(lists->matrix4[i], source->sl[0][i], sizeof(lists->matrix4[i]));
            memcpy(lists->matrix8[i], source->sl[1][i], sizeof(lists->matrix8[i]));
            memcpy(lists->matrix16[i], source->sl[2][i], sizeof(lists->matrix16[i]));
        }
        for (unsigned i = 0; i < 2; ++i) {
            lists->dc32[i] = source->sl_dc[1][i * 3];
            memcpy(lists->matrix32[i], source->sl[3][i * 3], sizeof(lists->matrix32[i]));
        }
    }
    c.log2_min_luma_coding_block_size=sps->log2_min_cb_size;
    c.log2_max_luma_coding_block_size=sps->log2_ctb_size;
    c.log2_min_transform_block_size=sps->log2_min_tb_size;
    c.log2_max_transform_block_size=sps->log2_max_trafo_size;
    c.max_transform_hierarchy_depth_inter=sps->max_transform_hierarchy_depth_inter;
    c.max_transform_hierarchy_depth_intra=sps->max_transform_hierarchy_depth_intra;
    c.amp_enable_flag=sps->amp_enabled;
    c.sample_adaptive_offset_enabled_flag=sps->sao_enabled;
    c.sps_temporal_mvp_enabled_flag=sps->temporal_mvp_enabled;
    c.strong_intra_smoothing_enabled_flag=sps->strong_intra_smoothing_enabled;
    c.dependent_slice_segments_enabled_flag=pps->dependent_slice_segments_enabled_flag;
    c.output_flag_present_flag=pps->output_flag_present_flag;
    c.num_extra_slice_header_bits=pps->num_extra_slice_header_bits;
    c.sign_data_hiding_enabled_flag=pps->sign_data_hiding_flag;
    c.cabac_init_present_flag=pps->cabac_init_present_flag;
    c.num_ref_idx_l0_default_active=pps->num_ref_idx_l0_default_active;
    c.num_ref_idx_l1_default_active=pps->num_ref_idx_l1_default_active;
    c.init_qp=pps->pic_init_qp_minus26+26+(sps->bit_depth-8)*6;
    c.constrained_intra_pred_flag=pps->constrained_intra_pred_flag;
    c.transform_skip_enabled_flag=pps->transform_skip_enabled_flag;
    c.cu_qp_delta_enabled_flag=pps->cu_qp_delta_enabled_flag;
    c.diff_cu_qp_delta_depth=pps->diff_cu_qp_delta_depth;
    c.pps_cb_qp_offset=pps->cb_qp_offset;c.pps_cr_qp_offset=pps->cr_qp_offset;
    c.pps_beta_offset=pps->beta_offset;c.pps_tc_offset=pps->tc_offset;
    c.pps_slice_chroma_qp_offsets_present_flag=pps->pic_slice_level_chroma_qp_offsets_present_flag;
    c.weighted_pred_flag=pps->weighted_pred_flag;c.weighted_bipred_flag=pps->weighted_bipred_flag;
    c.transquant_bypass_enabled_flag=pps->transquant_bypass_enable_flag;
    c.entropy_coding_sync_enabled_flag=pps->entropy_coding_sync_enabled_flag;
    c.loop_filter_across_slices_enabled_flag=pps->seq_loop_filter_across_slices_enabled_flag;
    c.deblocking_filter_control_present_flag=pps->deblocking_filter_control_present_flag;
    c.deblocking_filter_override_enabled_flag=pps->deblocking_filter_override_enabled_flag;
    c.pps_deblocking_filter_disabled_flag=pps->disable_dbf;
    c.lists_modification_present_flag=pps->lists_modification_present_flag;
    c.log2_parallel_merge_level=pps->log2_parallel_merge_level;
    c.slice_segment_header_extension_present_flag=pps->slice_header_extension_present_flag;
    c.num_ref_frames=request.num_refs;c.IDR_picture_flag=request.idr;c.RAP_picture_flag=IS_IRAP(s);
    c.pattern_id=2;c.sw_hdr_skip_length=sh->shield_skip_length;
    memcpy(request.picture,&c,sizeof(c));
    if(!s->shield_runtime){
        s->shield_runtime=shield_hevc_create(s->shield_max_frames);
        if(!s->shield_runtime)return AVERROR(ENOMEM);
    }
    result=shield_hevc_decode(s->shield_runtime,&request,nal->raw_data,nal->raw_size,
                              output->data,output->linesize);
    if(result<0)av_log(s->avctx,AV_LOG_ERROR,
        "Shield HEVC runtime refused/failed frame POC %d: %d (use ordinary CPU decoding for unsupported streams)\n",s->poc,result);
    return result;
}
