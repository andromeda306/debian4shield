#ifndef SHIELD_TILED_DOWNLOAD_H
#define SHIELD_TILED_DOWNLOAD_H
#include <algorithm>
#include <cstring>
#include "decoder-tiled-surface-layout.h"
#ifdef __aarch64__
#include <arm_neon.h>
#endif
// TegraColor GOB: Mesa nouveau/nil/copy.rs CopyGOBTegra; two GOBs vertically.
// Writes visible NV12 pixels only. Padding is left untouched by design.
inline bool shield_download_tiled_nv12(void *dst,size_t dst_size,const void *src,
    size_t src_size,uint32_t width,uint32_t height,uint32_t source_pitch,
    unsigned partition=0,unsigned partitions=1)
{
    ShieldNv12Layout linear{},tiled{};
    if(!partitions || partitions>4 || partition>=partitions || (width|height)&1 || !shield_nv12_layout(width,height,linear) ||
       !shield_decoder_tiled_surface_layout(width,height,1,tiled) ||
       source_pitch!=linear.pitch || dst_size<linear.bytes || src_size<tiled.bytes ||
       !src || !dst) return false;
    auto *d=static_cast<uint8_t*>(dst);auto *s=static_cast<const uint8_t*>(src);
    for(unsigned plane=0;plane<2;++plane) {
        uint32_t rows=plane?height/2:height;
        size_t plane_offset=plane?linear.chroma_offset:0;
        for(uint32_t by=partition*16;by<rows;by+=partitions*16)
        for(uint32_t bx=0;bx<width;bx+=64)
        for(uint32_t gob=0;gob<2;++gob) {
#ifdef __aarch64__
            // Fetch64 contiguous bytes before scattering into cached output.
            // Larger transactions avoid serial16-byte reads from WC memory.
            if(width-bx>=64 && rows>=by+gob*8+8) {
                const uint8_t *from=s+plane_offset+size_t(by/16)*source_pitch*16+
                                    size_t(bx/64)*1024+gob*512;
                for(unsigned group=0;group<8;++group) {
                    auto v=vld1q_u8_x4(from+group*64);
                    unsigned x=bx+(group/4)*32, y=by+gob*8+(group%4)*2;
                    uint8_t *to=d+plane_offset+size_t(y)*linear.pitch+x;
                    vst1q_u8(to,v.val[0]);
                    vst1q_u8(to+linear.pitch,v.val[1]);
                    vst1q_u8(to+16,v.val[2]);
                    vst1q_u8(to+linear.pitch+16,v.val[3]);
                }
                continue;
            }
#endif
        for(uint32_t chunk=0;chunk<32;++chunk) {
            uint32_t offset=chunk*16;
            uint32_t x=bx+(offset/256)*32+((offset%64)/32)*16;
            uint32_t y=by+gob*8+((offset%256)/64)*2+(offset%32)/16;
            if(x>=width || y>=rows) continue;
            size_t address=plane_offset+size_t(by/16)*source_pitch*16+
                           size_t(bx/64)*1024+gob*512+offset;
            auto *to=d+plane_offset+size_t(y)*linear.pitch+x;
            if(width-x>=16) {
#ifdef __aarch64__
                vst1q_u8(to,vld1q_u8(s+address));
#else
                std::memcpy(to,s+address,16);
#endif
            } else std::memcpy(to,s+address,width-x);
        }
        }
    }
    return true;
}
#endif
