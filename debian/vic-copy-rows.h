#ifndef SHIELD_VIC_COPY_ROWS_H
#define SHIELD_VIC_COPY_ROWS_H
#include <cstddef>
#include <cstdint>
#include <cstring>
// Diagnostic 1080p NV12 download. Callers may copy disjoint row ranges in parallel.
inline bool shield_copy_nv12_rows(unsigned char *dst,size_t dst_size,
    const unsigned char *src,size_t src_size,const unsigned pitches[2],
    const unsigned offsets[2],unsigned begin,unsigned end) {
    constexpr unsigned width=1920,luma_rows=1080,total_rows=1620;
    if(!dst||!src||begin>end||end>total_rows||dst_size<size_t(width)*total_rows)return false;
    for(unsigned p=0;p<2;++p) {
        unsigned rows=p?540:1080;
        if(pitches[p]<width||uint64_t(offsets[p])+uint64_t(rows-1)*pitches[p]+width>src_size)return false;
    }
    for(unsigned row=begin;row<end;++row) {
        unsigned plane=row>=luma_rows,y=plane?row-luma_rows:row;
        std::memcpy(dst+size_t(row)*width,src+offsets[plane]+size_t(y)*pitches[plane],width);
    }
    return true;
}
#endif
