// Host/QEMU only: observe allocation size before passing to the allocation mock.
#include <cstdarg>
#include <cstdint>
#include <dlfcn.h>
#include <sys/ioctl.h>
#include "uapi_headers/tegra_drm.h"
static uint64_t last_size;
extern "C" uint64_t shield_test_last_gem_size() { return last_size; }
extern "C" int ioctl(int fd,unsigned long request,...) noexcept
{
    va_list args;va_start(args,request);void *argument=va_arg(args,void *);va_end(args);
    if(uint32_t(request)==uint32_t(DRM_IOCTL_TEGRA_GEM_CREATE))
        last_size=static_cast<drm_tegra_gem_create *>(argument)->size;
    auto next=reinterpret_cast<int (*)(int,unsigned long,...)>(dlsym(RTLD_NEXT,"ioctl"));
    return next(fd,request,argument);
}
