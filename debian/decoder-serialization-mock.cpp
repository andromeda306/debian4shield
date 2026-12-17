// Host/QEMU only. Pause a GEM allocation inside a public entrypoint so a second
// API call can prove it waits for the complete operation, not just table lookup.
#include <cerrno>
#include <chrono>
#include <condition_variable>
#include <cstdarg>
#include <cstdint>
#include <dlfcn.h>
#include <mutex>
#include <sys/ioctl.h>
#include "uapi_headers/tegra_drm.h"

static std::mutex lock;
static std::condition_variable changed;
static bool armed, paused, released;

extern "C" void shield_test_arm_allocation_pause()
{
    std::lock_guard<std::mutex> guard(lock);
    armed=true;paused=false;released=false;
}

extern "C" bool shield_test_wait_allocation_pause()
{
    std::unique_lock<std::mutex> guard(lock);
    return changed.wait_for(guard,std::chrono::seconds(2),[]{return paused;});
}

extern "C" void shield_test_release_allocation_pause()
{
    std::lock_guard<std::mutex> guard(lock);
    released=true;changed.notify_all();
}

extern "C" int ioctl(int fd,unsigned long request,...) noexcept
{
    va_list args;va_start(args,request);void *argument=va_arg(args,void*);va_end(args);
    if(uint32_t(request)==uint32_t(DRM_IOCTL_TEGRA_GEM_CREATE)) {
        std::unique_lock<std::mutex> guard(lock);
        if(armed) {
            armed=false;paused=true;changed.notify_all();
            if(!changed.wait_for(guard,std::chrono::seconds(3),[]{return released;})) {
                errno=ETIMEDOUT;return -1;
            }
        }
    }
    auto next=reinterpret_cast<int (*)(int,unsigned long,...)>(dlsym(RTLD_NEXT,"ioctl"));
    return next(fd,request,argument);
}
