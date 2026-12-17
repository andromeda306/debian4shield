#ifndef SHIELD_DECODER_H264_NONIDR_I_H
#define SHIELD_DECODER_H264_NONIDR_I_H
#include <cstdlib>
#include <cstring>
#include <initializer_list>
#include <va/va.h>
// Separate diagnostic build only; a narrow observed progressive short-reference case.
inline bool shield_h264_nonidr_i_enabled() {
    for(const char *key:{"SHIELD_H264_NONIDR_I_TEST","SHIELD_H264_HD_TEST","SHIELD_H264_BENCH_TEST"}) {
        const char *value=std::getenv(key);
        if(!value||std::strcmp(value,"1"))return false;
    }
    return true;
}
inline bool shield_h264_nonidr_i_picture(const VAPictureParameterBufferH264& p,unsigned refs) {
    return shield_h264_nonidr_i_enabled()&&p.frame_num>0&&refs>0&&refs<=16&&
        p.pic_fields.bits.reference_pic_flag&&
        (p.CurrPic.flags&VA_PICTURE_H264_SHORT_TERM_REFERENCE);
}
inline bool shield_h264_nal_contract(unsigned char nal,unsigned slice_type,const VAPictureParameterBufferH264& p) {
    if(nal&0x80)return false;
    if(slice_type%5!=2)return (nal&31)==1;
    unsigned refs=0;
    for(const auto &r:p.ReferenceFrames)
        if(!(r.flags&VA_PICTURE_H264_INVALID)&&r.picture_id!=VA_INVALID_SURFACE)++refs;
    if(!(nal&0x60))return false;
    if((nal&31)==5)return p.frame_num==0&&refs==0;
    return (nal&31)==1&&shield_h264_nonidr_i_picture(p,refs);
}
#endif
