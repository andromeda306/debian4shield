// Host/QEMU only: anonymous CPU mappings, never a DRM device or engine.
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <dlfcn.h>
#define ioctl shield_allocation_ioctl
#include "decoder-surface-mock.cpp"
#undef ioctl
static bool mapping_enabled;
static unsigned mapping_requests;
extern "C" unsigned shield_test_mapping_requests() { return mapping_requests; }
static void *live_map;
static constexpr off_t magic_offset = 0x534849450000;
extern "C" void shield_test_enable_mapping(bool enabled) { mapping_enabled = enabled; }
extern "C" unsigned shield_test_live_maps() { return live_map ? 1 : 0; }
extern "C" int ioctl(int fd, unsigned long request, ...) noexcept
{
    va_list args; va_start(args,request); void *argument=va_arg(args,void *); va_end(args);
    if (mapping_enabled && uint32_t(request)==uint32_t(DRM_IOCTL_TEGRA_GEM_MMAP)) {
        ++mapping_requests;
        static_cast<drm_tegra_gem_mmap *>(argument)->offset=magic_offset;
        return 0;
    }
    return shield_allocation_ioctl(fd,request,argument);
}
extern "C" void *mmap(void *address,size_t length,int prot,int flags,int fd,off_t offset) noexcept
{
    auto real=reinterpret_cast<void *(*)(void *,size_t,int,int,int,off_t)>(dlsym(RTLD_NEXT,"mmap"));
    if (mapping_enabled && offset==magic_offset) {
        if (live_map) { errno=ENOMEM;return MAP_FAILED; }
        void *result=real(address,length,prot,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
        if(result!=MAP_FAILED)live_map=result;
        return result;
    }
    return real(address,length,prot,flags,fd,offset);
}
extern "C" int munmap(void *address,size_t length) noexcept
{
    auto real=reinterpret_cast<int (*)(void *,size_t)>(dlsym(RTLD_NEXT,"munmap"));
    int result=real(address,length);
    if(!result&&address==live_map)live_map=nullptr;
    return result;
}
