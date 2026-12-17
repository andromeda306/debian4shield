// Host/QEMU only. Multiple anonymous CPU mappings let complete RenderPicture
// reach the final pre-engine gate. Engine open is a counting stub, never real.
#include <vector>
#include "engines/nvdec.h"
#include <array>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <dlfcn.h>
#define ioctl shield_contract_allocation_ioctl
#include "decoder-surface-mock.cpp"
#undef ioctl
static constexpr off_t base=0x534849450000;
static std::array<void*,64> maps{};
static unsigned opens;
extern "C" unsigned shield_test_engine_opens() {return opens;}
extern "C" unsigned shield_test_contract_maps() {
    unsigned count=0;for(auto p:maps)if(p)++count;return count;
}
int NvdecDevice::open() {++opens;return -EACCES;}
extern "C" int ioctl(int fd,unsigned long request,...) noexcept
{
    va_list args;va_start(args,request);void *argument=va_arg(args,void*);va_end(args);
    if(uint32_t(request)==uint32_t(DRM_IOCTL_TEGRA_GEM_MMAP)) {
        auto p=static_cast<drm_tegra_gem_mmap*>(argument);
        p->offset=base+uint64_t(p->handle)*4096;return 0;
    }
    return shield_contract_allocation_ioctl(fd,request,argument);
}
extern "C" void *mmap(void *address,size_t length,int prot,int flags,int fd,off_t offset) noexcept
{
    auto real=reinterpret_cast<void*(*)(void*,size_t,int,int,int,off_t)>(dlsym(RTLD_NEXT,"mmap"));
    if(offset>=base&&offset<base+(1ll<<32)) {
        for(auto &slot:maps)if(!slot) {
            auto result=real(address,length,prot,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
            if(result!=MAP_FAILED)slot=result;return result;
        }
        errno=ENOMEM;return MAP_FAILED;
    }
    return real(address,length,prot,flags,fd,offset);
}
extern "C" int munmap(void *address,size_t length) noexcept
{
    auto real=reinterpret_cast<int(*)(void*,size_t)>(dlsym(RTLD_NEXT,"munmap"));
    int result=real(address,length);
    if(!result)for(auto &slot:maps)if(slot==address)slot=nullptr;
    return result;
}
