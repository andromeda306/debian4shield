#ifndef SHIELD_DECODER_VIC_SESSION_H
#define SHIELD_DECODER_VIC_SESSION_H
#include <initializer_list>
#include "decoder-vic-sustained.h"
// Diagnostic-only build and runtime opt-in. No unlimited session option.
inline bool shield_vic_long_enabled() {
#ifdef SHIELD_VIC_LONG_BUILD
    if (!shield_vic_sustained_enabled()) return false;
    for (const char *name : {"SHIELD_VIC_LONG_TEST", "SHIELD_VIC_VPP_TEST", "SHIELD_VIC_BILINEAR_TEST"}) {
        const char *value = std::getenv(name);
        if (!value || std::strcmp(value, "1")) return false;
    }
    return true;
#else
    return false;
#endif
}
inline unsigned shield_vpp_frame_limit() { return shield_vic_long_enabled() ? 7168u : 2304u; }
inline unsigned shield_nvdec_sustained_limit() { return shield_vic_long_enabled() ? 7200u : 2400u; }
#endif
