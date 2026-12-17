#ifndef SHIELD_H264_WORKSPACE_H
#define SHIELD_H264_WORKSPACE_H
#include <cstdint>

struct ShieldH264Workspace { uint32_t coloc,history,mbhist; };
// Progressive formula from Mesa NVK h264.rs, pinned review receipt under build/.
// This fixes the inherited fixed512KiB coloc allocation before HD/4K testing.
inline bool shield_h264_workspace(uint32_t width_mb,uint32_t height_mb,uint32_t refs,
                                 ShieldH264Workspace& out)
{
    if(!width_mb||width_mb>240||!height_mb||height_mb>136||refs>16)return false;
    auto align=[](uint64_t n,uint64_t a){return (n+a-1)&~(a-1);};
    uint64_t coloc=align(align(height_mb,2)*width_mb*64-63,256)*(refs+1);
    uint64_t history=align(uint64_t(width_mb)*0x300,512);
    uint64_t mbhist=align(uint64_t(width_mb)*104,256);
    if(coloc>64ull*1024*1024)return false;
    out={uint32_t(coloc),uint32_t(history),uint32_t(mbhist)};return true;
}
#endif
