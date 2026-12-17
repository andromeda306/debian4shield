// Host/QEMU test-only GEM allocation shim. Never deploy on the Shield.
// No mmap, channel open, syncpoint or engine submission is implemented.
#include <cerrno>
#include <cstdarg>
#include <cstdint>
#include <sys/ioctl.h>
#include "uapi_headers/tegra_drm.h"

static unsigned allocations, closes, unexpected;
static bool fail_allocate;
static int remaining = -1;
extern "C" void shield_test_fail_after(int value) { remaining = value; }
extern "C" unsigned shield_test_allocations() { return allocations; }
extern "C" unsigned shield_test_closes() { return closes; }
extern "C" unsigned shield_test_unexpected() { return unexpected; }
extern "C" void shield_test_fail_allocate(bool fail) { fail_allocate = fail; }

extern "C" int ioctl(int, unsigned long request, ...) noexcept
{
    va_list args;
    va_start(args, request);
    void *argument = va_arg(args, void *);
    va_end(args);
    // DrmDevice::ioctl takes an int, so normalize possible sign extension.
    uint32_t command = static_cast<uint32_t>(request);
    if (command == static_cast<uint32_t>(DRM_IOCTL_TEGRA_GEM_CREATE)) {
        if (fail_allocate || remaining == 0) {
            errno = ENOMEM;
            return -1;
        }
        auto create = static_cast<drm_tegra_gem_create *>(argument);
        if (remaining > 0) --remaining;
        create->handle = ++allocations;
        return 0;
    }
    if (command == static_cast<uint32_t>(DRM_IOCTL_GEM_CLOSE)) {
        ++closes;
        return 0;
    }
    ++unexpected;
    errno = ENOTTY;
    return -1;
}
