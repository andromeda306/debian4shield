#ifndef SHIELD_HEVC_UNPACK_H
#define SHIELD_HEVC_UNPACK_H
#include <cstdint>
#include <cstring>
#ifdef __aarch64__
#include <arm_neon.h>
inline uint16x8_t shield_p010_codes(uint8x16_t bytes,bool round){
 const auto samples=vreinterpretq_u16_u8(bytes);
 return round?vminq_u16(vrshrq_n_u16(samples,6),vdupq_n_u16(1023)):
              vshrq_n_u16(samples,6);
}
#endif
inline uint16_t shield_p010_code(uint16_t word,bool round){
 return round&&word>=65472?1023:(word+(round?32:0))>>6;
}
// Convert a completed linear NV12/P010 surface to ordinary planar FFmpeg frames.
// P010 stores each10-bit sample in bits15:6. Preserve all10 significant bits;
// this is layout conversion only, never8-bit truncation or HDR tone mapping.
inline bool shield_hevc_unpack(const uint8_t *luma,const uint8_t *chroma,
 unsigned pitch,unsigned width,unsigned height,unsigned bits,
 uint8_t *const planes[3],const int strides[3],bool round_p010=false)
{
 const unsigned bytes=bits==10?2:1;
 if(!luma||!chroma||!planes||!strides||!width||!height||((width|height)&1)||
    width>3840||height>2160||(bits!=8&&bits!=10)||pitch<width*bytes)return false;
 for(unsigned p=0;p<3;++p)if(!planes[p]||strides[p]<int((p?width/2:width)*bytes))return false;
 for(unsigned y=0;y<height;++y){
  const auto *from=luma+size_t(y)*pitch;auto *to=planes[0]+size_t(y)*strides[0];
  if(bits==8){std::memcpy(to,from,width);continue;}
  unsigned x=0;
#ifdef __aarch64__
  for(;x+8<=width;x+=8){
   vst1q_u8(to+2*x,vreinterpretq_u8_u16(shield_p010_codes(vld1q_u8(from+2*x),round_p010)));
  }
#endif
  for(;x<width;++x){uint16_t v;std::memcpy(&v,from+2*x,2);v=shield_p010_code(v,round_p010);std::memcpy(to+2*x,&v,2);}
 }
 for(unsigned y=0;y<height/2;++y){
  const auto *from=chroma+size_t(y)*pitch;auto *u=planes[1]+size_t(y)*strides[1];auto *v=planes[2]+size_t(y)*strides[2];unsigned x=0;
#ifdef __aarch64__
  if(bits==8){
   for(;x+16<=width/2;x+=16){auto pair=vld2q_u8(from+2*x);vst1q_u8(u+x,pair.val[0]);vst1q_u8(v+x,pair.val[1]);}
  }else{
   for(;x+8<=width/2;x+=8){
    auto pair=vld1q_u8_x2(from+4*x);
    auto a=shield_p010_codes(pair.val[0],round_p010),b=shield_p010_codes(pair.val[1],round_p010);
    vst1q_u8(u+2*x,vreinterpretq_u8_u16(vuzp1q_u16(a,b)));
    vst1q_u8(v+2*x,vreinterpretq_u8_u16(vuzp2q_u16(a,b)));
   }
  }
#endif
  for(;x<width/2;++x){
   if(bits==8){u[x]=from[2*x];v[x]=from[2*x+1];}
   else{uint16_t a,b;std::memcpy(&a,from+4*x,2);std::memcpy(&b,from+4*x+2,2);
    a=shield_p010_code(a,round_p010);
    b=shield_p010_code(b,round_p010);
    std::memcpy(u+2*x,&a,2);std::memcpy(v+2*x,&b,2);}
  }
 }
 return true;
}
#endif
