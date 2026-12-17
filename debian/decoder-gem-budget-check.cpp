// Host/QEMU only, linked to the actual candidate's GemBuffer implementation.
// All GEM requests go to the allocation-record mock, never a physical device.
#include "gem.h"
#include <cassert>
#include <cerrno>
#include <dlfcn.h>
#include <fcntl.h>
#include <cstdio>
#include <unistd.h>

int main()
{
    auto allocations=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_allocations"));
    auto closes=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_closes"));
    auto unexpected=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_unexpected"));
    auto fail=reinterpret_cast<void (*)(bool)>(dlsym(RTLD_DEFAULT,"shield_test_fail_allocate"));
    auto fail_close=reinterpret_cast<void (*)(bool)>(dlsym(RTLD_DEFAULT,"shield_test_fail_close"));
    assert(allocations&&closes&&unexpected&&fail&&fail_close);
    int fd=open("/dev/null",O_RDWR|O_CLOEXEC);assert(fd>=0);
    DrmDevice device(fd);
    constexpr size_t limit=256ull*1024*1024;
    const size_t page=sysconf(_SC_PAGESIZE);assert(page>0&&page<limit);
    {
        GemBuffer tiny(device),rest(device),denied(device);
        assert(tiny.allocate(0)==-EINVAL&&allocations()==0);
        assert(tiny.allocate(1)==0);
        assert(tiny.allocate(1)==-EINVAL&&allocations()==1);
        assert(tiny.openByName(1)==-EOPNOTSUPP&&unexpected()==0);
        // The one-byte allocation consumes a whole page, not one byte.
        assert(rest.allocate(limit-page+1)==-ENOMEM&&allocations()==1);
        assert(rest.allocate(limit-page)==0);
        assert(denied.allocate(1)==-ENOMEM&&allocations()==2);
    }
    assert(allocations()==closes());
    {
        GemBuffer rollback(device),full(device);
        fail(true);assert(rollback.allocate(limit)==-1);fail(false);
        assert(full.allocate(limit)==0); // failed create released its reservation
    }
    assert(allocations()==closes());
    {
        GemBuffer uncertain(device);
        assert(uncertain.allocate(1)==0);
        fail_close(true); // destructor cannot establish resource release
    }
    fail_close(false);
    {
        GemBuffer denied(device),rest(device);
        auto before=allocations();
        assert(denied.allocate(limit)==-ENOMEM&&allocations()==before);
        assert(rest.allocate(limit-page)==0);
    }
    // Deliberately failed close retains one page of accounting until exit.
    assert(allocations()==closes()+1&&unexpected()==0);
    close(fd);
    puts("PASS: actual GEM page charging, failed-create rollback and failed-close charge retention; no hardware");
}
