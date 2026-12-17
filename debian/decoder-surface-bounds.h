#ifndef SHIELD_DECODER_SURFACE_BOUNDS_H
#define SHIELD_DECODER_SURFACE_BOUNDS_H
#include "decoder-nv12-layout.h"
#include <limits>

// Experimental allocation budgets, not advertised codec/hardware limits.
static inline bool shield_decoder_surface_layout(uint32_t width, uint32_t height,
                                                  uint32_t count, ShieldNv12Layout &out)
{
    ShieldNv12Layout layout{};
    if (!count || count > 64 || !shield_nv12_layout(width, height, layout) ||
        layout.pitch > std::numeric_limits<uint16_t>::max() ||
        layout.bytes > 64u * 1024 * 1024 ||
        uint64_t(layout.bytes) * count > 128ull * 1024 * 1024)
        return false;
    out = layout;
    return true;
}
#endif
