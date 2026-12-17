#ifndef SHIELD_HEVC_P010_HALF_H
#define SHIELD_HEVC_P010_HALF_H
#include "decoder-tiled-surface-layout.h"
#include <cstring>
#ifdef __aarch64__
#include <arm_neon.h>
#endif

/* Exact 2x2 box average of all ten bits, rounded half up. Input is a
 * completed Tegra two-GOB P010 surface. Output is planar little-endian
 * yuv420p10le. Process one cache-sized GOB group at a time, with no 4K
 * linear intermediate. Reference surfaces are read only. */
inline bool shield_hevc_half_p010(const uint8_t *source, size_t source_size,
    unsigned width, unsigned height, unsigned pitch,
    uint8_t *const planes[3], const int strides[3],
    unsigned partition = 0, unsigned partitions = 1)
{
    ShieldNv12Layout tiled{};
    if (!source || !planes || !strides || !width || !height ||
        !partitions || partitions > 2 || partition >= partitions ||
        width > 3840 || height > 2160 || width % 32 || height % 4 ||
        !shield_decoder_tiled_surface_layout(width * 2, height, 1, tiled) ||
        source_size < tiled.bytes || pitch != tiled.pitch)
        return false;
    for (unsigned p = 0; p < 3; ++p)
        if (!planes[p] || strides[p] < int(p ? width / 2 : width))
            return false;

    for (unsigned plane = 0; plane < 2; ++plane) {
        const unsigned rows = plane ? height / 2 : height;
        const size_t plane_offset = plane ? tiled.chroma_offset : 0;
        for (unsigned y = 2 * partition; y < rows; y += 2 * partitions) {
            const auto *block_row = source + plane_offset + size_t(y / 16) * pitch * 16;
            auto *out = planes[plane] + size_t(y / 2) * strides[plane];
            auto *out_v = plane ? planes[2] + size_t(y / 2) * strides[2] : nullptr;
            const unsigned row_offset = ((y % 16) / 8) * 512 + ((y % 8) / 2) * 64;
            for (unsigned bx = 0; bx < width * 2; bx += 64) {
                for (unsigned group = 0; group < 2; ++group) {
                    const auto *from = block_row + size_t(bx / 64) * 1024 + row_offset + group * 256;
                    const unsigned x = (bx + group * 32) / (plane ? 4 : 2);
#ifdef __aarch64__
                    const auto chunk = vld1q_u8_x4(from);
                    const auto a = vaddq_u16(vshrq_n_u16(vreinterpretq_u16_u8(chunk.val[0]), 6),
                                             vshrq_n_u16(vreinterpretq_u16_u8(chunk.val[1]), 6));
                    const auto b = vaddq_u16(vshrq_n_u16(vreinterpretq_u16_u8(chunk.val[2]), 6),
                                             vshrq_n_u16(vreinterpretq_u16_u8(chunk.val[3]), 6));
                    if (!plane) {
                        const auto sum = vpaddq_u16(a, b);
                        vst1q_u8(out + x, vreinterpretq_u8_u16(vrshrq_n_u16(sum, 2)));
                    } else {
                        const auto u = vpadd_u16(vuzp1_u16(vget_low_u16(a), vget_high_u16(a)),
                                                 vuzp1_u16(vget_low_u16(b), vget_high_u16(b)));
                        const auto v = vpadd_u16(vuzp2_u16(vget_low_u16(a), vget_high_u16(a)),
                                                 vuzp2_u16(vget_low_u16(b), vget_high_u16(b)));
                        vst1_u8(out + x, vreinterpret_u8_u16(vrshr_n_u16(u, 2)));
                        vst1_u8(out_v + x, vreinterpret_u8_u16(vrshr_n_u16(v, 2)));
                    }
#else
                    for (unsigned pair = 0; pair < 2; ++pair) {
                        uint16_t top[8], bottom[8];
                        std::memcpy(top, from + pair * 32, sizeof(top));
                        std::memcpy(bottom, from + pair * 32 + 16, sizeof(bottom));
                        const unsigned step = plane ? 2 : 1;
                        for (unsigned i = 0; i < 8; i += 2 * step) {
                            for (unsigned component = 0; component < step; ++component) {
                                const unsigned j = i + component;
                                uint16_t value = ((top[j] >> 6) + (bottom[j] >> 6) +
                                    (top[j + step] >> 6) + (bottom[j + step] >> 6) + 2) >> 2;
                                auto *destination = component ? out_v : out;
                                std::memcpy(destination + x + (pair * 8 + i) / step,
                                            &value, sizeof(value));
                            }
                        }
                    }
#endif
                }
            }
        }
    }
    return true;
}
#endif
