#ifndef SHIELD_DECODER_VIC_SCALE_H
#define SHIELD_DECODER_VIC_SCALE_H
#include <cstdint>
// Deliberately one reviewed geometry. No arbitrary resize/crop or VPP claim.
inline bool shield_vic_half_scale_allowed(bool enabled, uint32_t sw, uint32_t sh,
                                          uint32_t dw, uint32_t dh)
{
    return enabled && sw == 3840 && sh == 2160 && dw == 1920 && dh == 1080;
}
#endif
