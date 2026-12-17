#ifndef SHIELD_DECODER_TILED_SURFACE_LAYOUT_H
#define SHIELD_DECODER_TILED_SURFACE_LAYOUT_H
#include "decoder-surface-bounds.h"

// NVDEC gob_height=0 and VIC TWO_GOB select 16-row blocks on EACH plane.
// Linear download images use shield_nv12_layout and must not inherit this size.
static inline bool shield_decoder_tiled_surface_layout(uint32_t width,uint32_t height,
                                                        uint32_t count,ShieldNv12Layout &out)
{
    ShieldNv12Layout layout{};
    if (!shield_decoder_surface_layout(width,height,count,layout)) return false;
    const uint64_t rows=layout.chroma_offset/layout.pitch;
    const uint64_t chroma_rows=((rows/2)+15)&~uint64_t(15);
    const uint64_t bytes=uint64_t(layout.pitch)*(rows+chroma_rows);
    if (bytes>64ull*1024*1024 || bytes*count>128ull*1024*1024) return false;
    layout.bytes=static_cast<uint32_t>(bytes);
    out=layout;
    return true;
}
#endif
