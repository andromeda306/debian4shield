// Host/QEMU only: allocation records and an injected close failure. No physical
// allocation, mapping, channel or engine access. Never deploy this interposer.
#include <sys/ioctl.h>
#define ioctl shield_budget_allocation_ioctl
#include "decoder-surface-mock.cpp"
#undef ioctl
static bool fail_close;
extern "C" void shield_test_fail_close(bool fail) { fail_close=fail; }
extern "C" int ioctl(int fd,unsigned long request,...) noexcept
{
    va_list args;va_start(args,request);void *argument=va_arg(args,void*);va_end(args);
    if (fail_close && uint32_t(request)==uint32_t(DRM_IOCTL_GEM_CLOSE)) {
        errno=EIO;return -1;
    }
    return shield_budget_allocation_ioctl(fd,request,argument);
}
