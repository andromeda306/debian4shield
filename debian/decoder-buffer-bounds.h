#ifndef SHIELD_DECODER_BUFFER_BOUNDS_H
#define SHIELD_DECODER_BUFFER_BOUNDS_H
#include <cstddef>
#include <cstdint>

// Conservative experimental userspace allocation/submission envelope.
static constexpr uint64_t SHIELD_DECODER_MAX_BUFFER = 64 * 1024 * 1024;

static inline bool shield_decoder_buffer_bytes(uint32_t size, uint32_t count, size_t &bytes)
{
    const uint64_t product = uint64_t(size) * count;
    if (!size || !count || product > SHIELD_DECODER_MAX_BUFFER)
        return false;
    bytes = static_cast<size_t>(product);
    return true;
}

static inline bool shield_decoder_slice_range(uint32_t offset, uint32_t length, size_t bytes)
{
    return length && offset <= bytes && length <= bytes - offset;
}
#endif
