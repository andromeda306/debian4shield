#ifndef SHIELD_HEVC_RUNTIME_H
#define SHIELD_HEVC_RUNTIME_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define SHIELD_HEVC_RUNTIME_ABI 3
enum ShieldHevcScale {
    SHIELD_HEVC_SCALE_NONE,
    SHIELD_HEVC_SCALE_VIC_SDR,
    SHIELD_HEVC_SCALE_P010_HALF,
};
struct ShieldHevcRuntime;
/* Tegra NVDEC HEVC quantization matrices, including DMA padding. */
struct ShieldHevcScalingLists {
    uint8_t dc16[6], dc32[2], reserved[8];
    uint8_t matrix4[6][16], matrix8[6][64], matrix16[6][64], matrix32[2][64];
    uint8_t padding[16];
};
struct ShieldHevcFrame {
    uint32_t abi, width, height, bit_depth;
    int32_t poc;
    uint32_t idr, num_refs, num_before, num_kept, scale1080;
    int32_t keep_poc[4]; // Includes ST_FOLL pictures retained for later frames.
    int32_t ref_poc[4]; // Short-term before then after, in FFmpeg RPS order.
    uint8_t picture[276]; // Pinned NVIDIA picture ABI, checked by the backend.
    struct ShieldHevcScalingLists scaling_lists;
};
__attribute__((visibility("default"))) struct ShieldHevcRuntime *shield_hevc_create(unsigned max_frames);
__attribute__((visibility("default"))) void shield_hevc_destroy(struct ShieldHevcRuntime *runtime);
__attribute__((visibility("default"))) int shield_hevc_decode(struct ShieldHevcRuntime *runtime,
    const struct ShieldHevcFrame *frame,const uint8_t *nal,size_t nal_size,
    uint8_t *const planes[3],const int linesizes[3]);
#ifdef __cplusplus
}
#endif
#endif
