#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cstring>
using NvU8=uint8_t;using NvU16=uint16_t;using NvU32=uint32_t;using NvU64=uint64_t;
using NvS8=int8_t;using NvS16=int16_t;using NvS32=int32_t;using NvS64=int64_t;
using NvBool=uint8_t;
#define NV_NVENC_5_0
#include "nvenc_drv-tegra-2021.h"
static_assert(NV_NVENC_DRV_MAGIC_VALUE == 0xd0b70006);
static_assert(sizeof(NvBool) == 1);
static_assert(sizeof(nvenc_h264_drv_pic_setup_s) == 512);
static_assert(sizeof(nvenc_h264_surface_cfg_s) == 32);
static_assert(sizeof(nvenc_h264_pic_control_s) == 272);
static_assert(sizeof(nvenc_h264_rc_s) == 88);
static_assert(sizeof(nvenc_pic_stat_s) == 128);
static_assert(offsetof(nvenc_h264_drv_pic_setup_s,input_cfg) == 36);
static_assert(offsetof(nvenc_h264_drv_pic_setup_s,outputpic_cfg) == 68);
static_assert(offsetof(nvenc_h264_drv_pic_setup_s,sps_data) == 100);
static_assert(offsetof(nvenc_h264_drv_pic_setup_s,pps_data) == 104);
static_assert(offsetof(nvenc_h264_drv_pic_setup_s,rate_control) == 112);
static_assert(offsetof(nvenc_h264_drv_pic_setup_s,pic_control) == 200);
static_assert(offsetof(nvenc_h264_rc_s,QP) == 1);
static_assert(offsetof(nvenc_h264_rc_s,framerate) == 24);
static_assert(offsetof(nvenc_h264_rc_s,gop_length) == 48);
static_assert(offsetof(nvenc_h264_surface_cfg_s,luma_top_frm_offset) == 12);
static_assert(offsetof(nvenc_h264_surface_cfg_s,chroma_top_frm_offset) == 20);
static_assert(offsetof(nvenc_h264_pic_control_s,hist_buf_size) == 212);
static_assert(offsetof(nvenc_h264_pic_control_s,bitstream_buf_size) == 216);
static_assert(offsetof(nvenc_h264_pic_control_s,bitstream_start_pos) == 220);
static_assert(offsetof(nvenc_h264_pic_control_s,num_forced_slices_minus1) == 192);
static_assert(offsetof(nvenc_h264_pic_control_s,slice_control_offset) == 196);
static_assert(offsetof(nvenc_h264_pic_control_s,me_control_offset) == 200);
static_assert(offsetof(nvenc_h264_pic_control_s,md_control_offset) == 204);
static_assert(offsetof(nvenc_h264_pic_control_s,q_control_offset) == 208);
static_assert(sizeof(nvenc_h264_slice_control_s) == 128);
static_assert(sizeof(nvenc_h264_me_control_s) == 192);
static_assert(sizeof(nvenc_h264_md_control_s) == 128);
static_assert(sizeof(nvenc_h264_quant_control_s) == 192);
static_assert(sizeof(nvenc_h264_coloc_mb_s) == 64);
static_assert(offsetof(nvenc_pic_stat_s,total_bit_count) == 8);
static_assert(offsetof(nvenc_pic_stat_s,pic_type) == 16);
static_assert(offsetof(nvenc_pic_stat_s,num_slices) == 18);
static_assert(offsetof(nvenc_pic_stat_s,bitstream_start_pos) == 32);
static_assert(offsetof(nvenc_pic_stat_s,last_valid_byte_offset) == 36);
int main(){
 nvenc_h264_sps_data_s sps{};
 sps.profile_idc=66;
 sps.level_idc=21;
 sps.chroma_format_idc=1;
 sps.log2_max_pic_order_cnt_lsb_minus4=4;
 sps.frame_mbs_only=1;
 uint32_t sps_word;
 std::memcpy(&sps_word, &sps, sizeof(sps_word));
 if (sps_word != 0x14011542)
   return 1;
 nvenc_h264_slice_control_s slice{};
 slice.num_mb=256;
 slice.qp_avr=26;
 slice.me_control_idx=1;
 slice.md_control_idx=2;
 slice.q_control_idx=4;
 slice.ROI_enable=1;
 slice.wp_control_idx=1;
 uint32_t words[5];
 std::memcpy(words, &slice, sizeof(words));
 if (words[0] != (256u | (26u << 19)) ||
     words[3] != ((1u << 20) | (2u << 24) | (4u << 28)) ||
     words[4] != ((1u << 4) | (1u << 25)))
   return 1;
 nvenc_h264_pic_control_s control{};
 control.pic_type=3;
 control.slice_mode=1;
 if (reinterpret_cast<const unsigned char*>(&control)[224] != 0x2c)
   return 1;
 nvenc_h264_surface_cfg_s surface{};
 surface.frame_width_minus1=129; surface.frame_height_minus1=73;
 surface.sfc_pitch=256; surface.sfc_pitch_chroma=256;
 surface.chroma_top_frm_offset=80;
 printf("linear_input_130x74=");
 for (size_t i=0;i<sizeof(surface);i++)
   printf("%02x", reinterpret_cast<const unsigned char*>(&surface)[i]);
 printf("\n");
 surface={};
 surface.frame_width_minus1=surface.frame_height_minus1=255;
 surface.sfc_pitch=surface.sfc_pitch_chroma=256;
 surface.chroma_top_frm_offset=512;
 surface.tiled_16x16=1;
 printf("reconstruction_256x256=");
 for (size_t i=0;i<sizeof(surface);i++)
   printf("%02x", reinterpret_cast<const unsigned char*>(&surface)[i]);
 printf("\n");
 printf("magic=%08x\npic_setup=%zu\nsurface=%zu\ncontrol=%zu\nrate_control=%zu\nstat=%zu\n",unsigned(NV_NVENC_DRV_MAGIC_VALUE),sizeof(nvenc_h264_drv_pic_setup_s),sizeof(nvenc_h264_surface_cfg_s),sizeof(nvenc_h264_pic_control_s),sizeof(nvenc_h264_rc_s),sizeof(nvenc_pic_stat_s));
 printf("input_offset=%zu\noutput_offset=%zu\ncontrol_offset=%zu\n",offsetof(nvenc_h264_drv_pic_setup_s,input_cfg),offsetof(nvenc_h264_drv_pic_setup_s,outputpic_cfg),offsetof(nvenc_h264_drv_pic_setup_s,pic_control));
}
