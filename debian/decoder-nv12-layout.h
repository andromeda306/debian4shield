#ifndef SHIELD_DECODER_NV12_LAYOUT_H
#define SHIELD_DECODER_NV12_LAYOUT_H
#include <cstdint>
#include <limits>

struct ShieldNv12Layout {
    uint32_t pitch, chroma_offset, bytes;
};

static inline bool shield_nv12_layout(uint32_t width, uint32_t height, ShieldNv12Layout &out)
{
    if (!width || !height || width > 65535 || height > 65535)
        return false;
    const uint64_t pitch = (uint64_t(width) + 255) & ~uint64_t(255);
    const uint64_t rows = (uint64_t(height) + 15) & ~uint64_t(15);
    const uint64_t offset = pitch * rows;
    const uint64_t bytes = offset + pitch * (rows / 2);
    if (bytes > std::numeric_limits<uint32_t>::max())
        return false;
    out = {uint32_t(pitch), uint32_t(offset), uint32_t(bytes)};
    return true;
}
#endif
