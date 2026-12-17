#ifndef SHIELD_DECODER_STATUS_CHECK_H
#define SHIELD_DECODER_STATUS_CHECK_H
#include <cstdint>

// Reviewed progressive/frame-picture MPEG2 subset; not a general codec validator.
static inline bool shield_mpeg2_macroblocks(uint32_t width,uint32_t height,uint32_t &out)
{
    if (!width || !height || width>65535 || height>65535) return false;
    out=uint32_t(((uint64_t(width)+15)/16)*((uint64_t(height)+15)/16));
    return true;
}
static inline bool shield_decoder_status_ok(uint32_t correct,uint32_t errors,
                                             uint32_t error_status,uint32_t slice_error,
                                             uint32_t expected)
{
    return expected && correct==expected && !errors && !error_status && !slice_error;
}
#endif
