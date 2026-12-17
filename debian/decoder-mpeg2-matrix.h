#ifndef SHIELD_DECODER_MPEG2_MATRIX_H
#define SHIELD_DECODER_MPEG2_MATRIX_H
#include <cstdint>

// VA-API MPEG2 matrices use zigzag order; NVDEC setup uses raster order.
static inline void mpeg2_matrix_to_raster(uint8_t destination[64], const uint8_t source[64])
{
    static constexpr uint8_t scan[64] = {
         0, 1, 8,16, 9, 2, 3,10,
        17,24,32,25,18,11, 4, 5,
        12,19,26,33,40,48,41,34,
        27,20,13, 6, 7,14,21,28,
        35,42,49,56,57,50,43,36,
        29,22,15,23,30,37,44,51,
        58,59,52,45,38,31,39,46,
        53,60,61,54,47,55,62,63
    };
    for (unsigned i = 0; i < 64; ++i)
        destination[scan[i]] = source[i];
}
#endif
