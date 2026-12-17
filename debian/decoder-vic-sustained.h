#ifndef SHIELD_DECODER_VIC_SUSTAINED_H
#define SHIELD_DECODER_VIC_SUSTAINED_H
#include <cstdlib>
#include <cstring>
// Separate temporary diagnostic build only. All other codec/resource/fault guards remain.
inline bool shield_vic_sustained_enabled() {
    const char *s=std::getenv("SHIELD_VIC_SUSTAINED_TEST");
    const char *b=std::getenv("SHIELD_H264_BENCH_TEST");
    const char *h=std::getenv("SHIELD_VIC_HALF_TEST");
    return s&&b&&h&&!std::strcmp(s,"1")&&!std::strcmp(b,"1")&&!std::strcmp(h,"1");
}
#endif
