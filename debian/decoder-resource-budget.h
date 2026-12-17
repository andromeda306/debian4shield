#ifndef SHIELD_DECODER_RESOURCE_BUDGET_H
#define SHIELD_DECODER_RESOURCE_BUDGET_H
#include <atomic>
#include <cstdint>
#include <utility>

// Diagnostic policy, not hardware limits. Shared across displays in this DSO/
// process, never across processes. Counts requested/page-rounded payload bytes;
// allocator, mapping, kernel-job and object metadata are not an RSS guarantee.
class ShieldResourceBudget {
public:
    explicit ShieldResourceBudget(uint64_t limit) : limit_(limit) {}
    bool reserve(uint64_t amount) noexcept {
        if (!amount || amount > limit_) return false;
        auto used=used_.load(std::memory_order_relaxed);
        do {
            if (used > limit_-amount) return false;
        } while (!used_.compare_exchange_weak(used,used+amount,std::memory_order_relaxed));
        return true;
    }
    bool release(uint64_t amount) noexcept {
        auto used=used_.load(std::memory_order_relaxed);
        do {
            if (!amount || amount > used) return false;
        } while (!used_.compare_exchange_weak(used,used-amount,std::memory_order_relaxed));
        return true;
    }
    uint64_t used() const noexcept { return used_.load(std::memory_order_relaxed); }
private:
    const uint64_t limit_;
    std::atomic<uint64_t> used_{0};
};

class ShieldBudgetLease {
public:
    ShieldBudgetLease() = default;
    ShieldBudgetLease(const ShieldBudgetLease&) = delete;
    ShieldBudgetLease& operator=(const ShieldBudgetLease&) = delete;
    ShieldBudgetLease(ShieldBudgetLease&& other) noexcept { *this=std::move(other); }
    ShieldBudgetLease& operator=(ShieldBudgetLease&& other) noexcept {
        if (this != &other) {
            reset();owner_=other.owner_;amount_=other.amount_;
            other.owner_=nullptr;other.amount_=0;
        }
        return *this;
    }
    ~ShieldBudgetLease() { reset(); }
    bool acquire(ShieldResourceBudget& owner,uint64_t amount) noexcept {
        if (owner_ || !owner.reserve(amount)) return false;
        owner_=&owner;amount_=amount;return true;
    }
    void reset() noexcept {
        if (owner_) owner_->release(amount_);
        owner_=nullptr;amount_=0;
    }
    // Keep the accounting charge on failed cleanup. No automatic replenishment
    // or retry claims when the underlying resource release is uncertain.
    void quarantine() noexcept { owner_=nullptr;amount_=0; }
private:
    ShieldResourceBudget *owner_=nullptr;
    uint64_t amount_=0;
};

inline ShieldResourceBudget& shield_gem_budget() {
    static ShieldResourceBudget value(256ull*1024*1024);return value;
}
inline ShieldResourceBudget& shield_payload_budget() {
    static ShieldResourceBudget value(64ull*1024*1024);return value;
}
inline ShieldResourceBudget& shield_context_budget() {
    static ShieldResourceBudget value(16);return value;
}

inline bool shield_page_charge(uint64_t bytes,uint64_t page,uint64_t& result) noexcept {
    if (!bytes || !page || (page&(page-1)) || bytes>UINT64_MAX-(page-1)) return false;
    result=(bytes+page-1)&~(page-1);return true;
}
#endif
