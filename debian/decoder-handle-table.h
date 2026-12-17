#ifndef SHIELD_DECODER_HANDLE_TABLE_H
#define SHIELD_DECODER_HANDLE_TABLE_H
#include <cstdint>
#include <cstddef>
#include <new>
#include <unordered_map>

// Externally serialized, non-owning index. Caller retains ownership on failure.
// Retired IDs are never reused within a driver instance; fail closed at exhaustion.
template<class Object> class ShieldDecoderHandleTable {
public:
    explicit ShieldDecoderHandleTable(uint64_t first = 1) : next_(first) {}
    ShieldDecoderHandleTable(const ShieldDecoderHandleTable &) = delete;
    ShieldDecoderHandleTable &operator=(const ShieldDecoderHandleTable &) = delete;
    uint32_t insert(Object *object) {
        if (!object || !next_ || next_ >= UINT32_MAX || entries_.size() >= 65536)
            throw std::bad_alloc();
        const auto id = static_cast<uint32_t>(next_);
        if (!entries_.emplace(id, object).second)
            throw std::bad_alloc();
        ++next_;
        return id;
    }
    Object *lookup(uint32_t id) const {
        auto found = entries_.find(id);
        return found == entries_.end() ? nullptr : found->second;
    }
    Object *remove(uint32_t id) {
        auto found = entries_.find(id);
        if (found == entries_.end()) return nullptr;
        Object *object = found->second;
        entries_.erase(found);
        return object;
    }
    template<class Deleter> void clear(Deleter destroy) {
        for (auto &entry : entries_) destroy(entry.second);
        entries_.clear();
    }
    std::size_t size() const { return entries_.size(); }
private:
    uint64_t next_;
    std::unordered_map<uint32_t, Object *> entries_;
};
#endif
