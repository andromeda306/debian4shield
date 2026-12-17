// Host-only translator and atomic-refusal checks. Does not link DRM or open devices.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include SHIELD_HEVC_HEADER
#include "main8-picture.h"
#include SHIELD_HEVC_FIXTURE
int main(int argc,char **argv) {
    VAPictureParameterBufferHEVC p{};VASliceParameterBufferHEVC s{};ShieldHevcSyntax syntax{};
    fill_fixture(p,s,syntax);nvdec_hevc_pic_s out{};
    assert(shield_hevc_main8_picture(p,s,syntax,256,7510,out)==0);
    assert(out.stream_len==7510 && out.sw_hdr_skip_length==0);
    assert(out.pic_width_in_luma_samples==192 && out.bit_depth_luma==8);
    assert(out.log2_min_luma_coding_block_size==4 && out.log2_max_luma_coding_block_size==5);
    assert(out.log2_min_transform_block_size==2 && out.log2_max_transform_block_size==5);
    assert(out.init_qp==26 && out.cu_qp_delta_enabled_flag);
    assert(out.num_ref_frames==0 && out.IDR_picture_flag && out.RAP_picture_flag && out.pattern_id==2);
    auto saved=out;
    for (unsigned test=0;test<12;++test) {
        fill_fixture(p,s,syntax);
        switch(test){
        case 0:p.bit_depth_luma_minus8=2;break;
        case 1:p.pic_fields.bits.tiles_enabled_flag=1;break;
        case 2:p.slice_parsing_fields.bits.sample_adaptive_offset_enabled_flag=1;break;
        case 3:p.ReferenceFrames[0].picture_id=1;break;
        case 4:p.pic_width_in_luma_samples=3840;break;
        case 5:s.LongSliceFlags.fields.slice_type=1;break;
        case 6:syntax.skip_length=8;break;
        case 7:syntax.deblocking_control_present=true;break;
        case 8:p.init_qp_minus26=127;break;
        case 9:p.log2_diff_max_min_luma_coding_block_size=255;break;
        case 10:p.pic_fields.bits.ReservedBits=1;break;
        case 11:p.slice_parsing_fields.bits.output_flag_present_flag=1;break;
        }
        assert(shield_hevc_main8_picture(p,s,syntax,256,7510,out)<0);
        assert(!memcmp(&saved,&out,sizeof(out)));
    }
    fill_fixture(p,s,syntax);
    for(unsigned pitch:{0u,63u,255u,257u,8192u}){
        assert(shield_hevc_main8_picture(p,s,syntax,pitch,7510,out)<0);
        assert(!memcmp(&saved,&out,sizeof(out)));
    }
    if(argc==2){FILE *f=fopen(argv[1],"wb");assert(f);assert(fwrite(&out,1,sizeof(out),f)==sizeof(out));assert(fclose(f)==0);}
    printf("PASS_PICTURE_TRANSLATION_ONLY size=%zu rejected=17\n",sizeof(out));
}
