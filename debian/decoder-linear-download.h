#ifndef SHIELD_DECODER_LINEAR_DOWNLOAD_H
#define SHIELD_DECODER_LINEAR_DOWNLOAD_H
#include <cstdint>
#include <cstddef>
#include <cstring>
// Only the reviewed 1080p VPP output. Padding is left untouched/zero-initialized.
inline bool shield_copy_linear_nv12(uint8_t *dst,size_t dst_size,const uint8_t *src,
    size_t src_size,unsigned src_pitch,const unsigned pitches[2],const unsigned offsets[2],
    unsigned worker,unsigned workers) {
    if(!dst||!src||!workers||workers>2||worker>=workers||src_pitch<1920)return false;
    if(uint64_t(src_pitch)*1088+uint64_t(539)*src_pitch+1920>src_size)return false;
    for(unsigned p=0;p<2;++p){unsigned rows=p?540:1080;
        if(pitches[p]<1920||uint64_t(offsets[p])+uint64_t(rows-1)*pitches[p]+1920>dst_size)return false;}
    unsigned begin=1620*worker/workers,end=1620*(worker+1)/workers;
    for(unsigned row=begin;row<end;++row){unsigned p=row>=1080,y=p?row-1080:row;
        std::memcpy(dst+offsets[p]+size_t(y)*pitches[p],src+(p?size_t(src_pitch)*1088:0)+size_t(y)*src_pitch,1920);}
    return true;
}
#endif
