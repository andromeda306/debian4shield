#ifndef SHIELD_DECODER_FAULT_STATE_H
#define SHIELD_DECODER_FAULT_STATE_H
#include <atomic>
#include <cstdint>

enum class ShieldGpuFailure : unsigned { Submit=1, Wait=2, DecodeStatus=3 };
class ShieldGpuFaultState {
public:
    bool latch(ShieldGpuFailure reason) noexcept {
        unsigned value=static_cast<unsigned>(reason),expected=0;
        if(value<1 || value>3) return false;
        return reason_.compare_exchange_strong(expected,value,std::memory_order_relaxed);
    }
    bool faulted() const noexcept { return reason()!=0; }
    unsigned reason() const noexcept { return reason_.load(std::memory_order_relaxed); }
private:
    std::atomic<unsigned> reason_{0};
};

// One state per loaded backend, shared by its displays. No reset operation:
// recovering actual hardware requires an independently verified kernel contract.
ShieldGpuFaultState& shield_gpu_state() noexcept;
void shield_stop_gpu(ShieldGpuFailure reason) noexcept;
#endif
