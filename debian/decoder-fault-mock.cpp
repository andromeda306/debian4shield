// Host/QEMU only: fake failed submissions/waits. No job or engine is started.
#include <sys/ioctl.h>
#define ioctl shield_fault_allocation_ioctl
#include "decoder-surface-mock.cpp"
#undef ioctl
static unsigned fault_calls;
extern "C" unsigned shield_test_fault_calls() { return fault_calls; }
extern "C" int ioctl(int fd,unsigned long request,...) noexcept
{
    va_list args;va_start(args,request);void *argument=va_arg(args,void*);va_end(args);
    auto cmd=uint32_t(request);
    bool wait=cmd==uint32_t(DRM_IOCTL_TEGRA_SYNCPOINT_WAIT)||cmd==uint32_t(DRM_IOCTL_TEGRA_SYNCPT_WAIT);
    bool submit=cmd==uint32_t(DRM_IOCTL_TEGRA_CHANNEL_SUBMIT)||cmd==uint32_t(DRM_IOCTL_TEGRA_SUBMIT);
    if(wait||submit) { ++fault_calls;errno=wait?ETIMEDOUT:EIO;return -1; }
    return shield_fault_allocation_ioctl(fd,request,argument);
}
