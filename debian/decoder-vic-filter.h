#ifndef SHIELD_DECODER_VIC_FILTER_H
#define SHIELD_DECODER_VIC_FILTER_H
#include <cstdlib>
#include <cstring>
#include "decoder-vic-scale.h"
// TRM v1.3p sec15.3.13/table65: two taps=bilinear, no FilterStruct needed.
inline bool shield_vic_bilinear_enabled(unsigned sw,unsigned sh,unsigned dw,unsigned dh) {
    const char *half=std::getenv("SHIELD_VIC_HALF_TEST");
    const char *filter=std::getenv("SHIELD_VIC_BILINEAR_TEST");
    return filter&&!std::strcmp(filter,"1")&&
        shield_vic_half_scale_allowed(half&&!std::strcmp(half,"1"),sw,sh,dw,dh);
}
#endif
