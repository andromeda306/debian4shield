#ifndef SHIELD_VIC_BYTE_PLANES_H
#define SHIELD_VIC_BYTE_PLANES_H
#include "engines/vic.h"
#include <drm_fourcc.h>
#include "decoder-tiled-surface-layout.h"
// Private probe markers, NOT hardware format numbers or advertised DRM formats.
constexpr uint32_t SHIELD_VIC_LA8=fourcc_code('T','L','A','8');
constexpr uint32_t SHIELD_VIC_UV_HIGH=fourcc_code('T','U','V','H');
constexpr uint32_t SHIELD_VIC_UV8=fourcc_code('T','U','V','8');
constexpr uint32_t SHIELD_VIC_UV_BYTES=fourcc_code('T','U','V','B');
struct ShieldVicBytePlan {
 unsigned width=0,height=0,out_width=0,out_height=0,input_pitch_pixels=0,output_pitch_pixels=0,output_pitch_bytes=0,input_offset=0;
 ShieldNv12Layout input{},output{};
};
inline bool shield_vic_byte_plan(unsigned width,unsigned height,bool uv,bool half,ShieldVicBytePlan &plan,bool both_bytes=false){
 if(!((width==192&&height==192)||(width==3840&&height==2160))||(half&&width!=3840))return false;
 ShieldVicBytePlan p;
 if(!shield_decoder_tiled_surface_layout(width*2,height,1,p.input))return false;
 p.width=uv?width/2:width;p.height=uv?height/2:height;p.out_width=half?p.width/2:p.width;p.out_height=half?p.height/2:p.height;
 p.input_pitch_pixels=p.input.pitch/(uv?4:2);p.input_offset=uv?p.input.chroma_offset:0;
 const unsigned bytes_per_pixel=(uv?2:1)*(both_bytes?2:1);
 if(!shield_nv12_layout(p.out_width*bytes_per_pixel,p.out_height,p.output))return false;
 p.output_pitch_bytes=p.output.pitch;p.output_pitch_pixels=p.output.pitch/bytes_per_pixel;
 // Includes unused chroma address registers: every relocation remains in-bounds.
 if(uint64_t(p.input_offset)+uint64_t(p.input_pitch_pixels)*((p.height+15)&~15u)>=p.input.bytes||
    uint64_t(p.output_pitch_pixels)*((p.out_height+15)&~15u)>=p.output.bytes)return false;
 plan=p;return true;
}
inline void shield_vic_byte_op(VicOp &op,GemBuffer &input,GemBuffer &output,const ShieldVicBytePlan &p,bool uv,bool both_bytes=false){
 VicOp::Surface from,to;
 from.bo=&input;from.width=p.width;from.height=p.height;from.pitch=p.input_pitch_pixels;from.offset=p.input_offset;
 const auto uv_input=both_bytes?SHIELD_VIC_UV_BYTES:SHIELD_VIC_UV_HIGH;
 from.fourcc=uv?uv_input:SHIELD_VIC_LA8;from.format=DRM_FORMAT_MOD_NVIDIA_16BX2_BLOCK_TWO_GOB;
 to.bo=&output;to.width=p.out_width;to.height=p.out_height;to.pitch=p.output_pitch_pixels;to.fourcc=uv?SHIELD_VIC_UV8:DRM_FORMAT_R8;to.format=DRM_FORMAT_MOD_LINEAR;
 if(both_bytes)to.fourcc=uv?SHIELD_VIC_UV_BYTES:SHIELD_VIC_LA8;
 op.setSurface(0,from);op.setOutput(to);
}
#endif
