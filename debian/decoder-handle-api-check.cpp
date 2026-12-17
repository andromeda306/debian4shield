// Exercise actual driver VA image entrypoints under an allocation-only shim.
// No physical device, mapped GEM memory or engine command is used.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <fcntl.h>
#include <initializer_list>
#include <vector>
#include <unistd.h>
#include <va/va_backend.h>
#include <va/va_drmcommon.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 64;
    auto allocations = reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT, "shield_test_allocations"));
    auto closes = reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT, "shield_test_closes"));
    auto unexpected = reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT, "shield_test_unexpected"));
    auto fail = reinterpret_cast<void (*)(bool)>(dlsym(RTLD_DEFAULT, "shield_test_fail_allocate"));
    assert(allocations && closes && unexpected && fail);
    void *handle = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    auto init = reinterpret_cast<VAStatus (*)(VADriverContextP)>(dlsym(handle, "__vaDriverInit_1_0"));
    assert(init);
    int fd = open("/dev/null", O_RDWR | O_CLOEXEC);
    assert(fd >= 0);
    VADriverContext context = {};
    VADriverVTable table = {};
    drm_state state = {};
    context.vtable = &table;
    context.drm_state = &state;
    state.fd = fd;
    assert(init(&context) == VA_STATUS_SUCCESS);




    std::vector<VABufferID> ids(65535);
    for (auto &id : ids)
        assert(table.vaCreateBuffer(&context,0,VASliceDataBufferType,1,1,nullptr,&id)==VA_STATUS_SUCCESS);
    VAImageFormat format{};int count=0;
    assert(table.vaQueryImageFormats(&context,&format,&count)==VA_STATUS_SUCCESS);
    VAImage image{};image.image_id=0xface;image.buf=0xbeef;
    auto saved=image;
    assert(table.vaCreateImage(&context,&format,128,72,&image)==VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(std::memcmp(&saved,&image,sizeof(image))==0);
    assert(allocations()==closes());
    assert(table.vaDestroyBuffer(&context,ids[0])==VA_STATUS_SUCCESS);
    assert(table.vaCreateImage(&context,&format,128,72,&image)==VA_STATUS_SUCCESS);
    VABufferID blocked=0xface;
    assert(table.vaCreateBuffer(&context,0,VASliceDataBufferType,1,1,nullptr,&blocked)==VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(blocked==0xface);
    assert(table.vaDestroyImage(&context,image.image_id)==VA_STATUS_SUCCESS);
    for (unsigned i=1;i<ids.size();++i)
        assert(table.vaDestroyBuffer(&context,ids[i])==VA_STATUS_SUCCESS);
    for (unsigned i=0;i<100000;++i) {
        VABufferID id;void *mapping=nullptr;
        assert(table.vaCreateBuffer(&context,0,VASliceDataBufferType,1,1,nullptr,&id)==VA_STATUS_SUCCESS);
        assert(id>ids.back());
        assert(table.vaDestroyBuffer(&context,id)==VA_STATUS_SUCCESS);
        assert(table.vaMapBuffer(&context,id,&mapping)==VA_STATUS_ERROR_INVALID_BUFFER);
    }
    assert(allocations()==closes() && unexpected()==0);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    close(fd);dlclose(handle);
    puts("PASS: handle cap, atomic image rollback and 100000 retirements without stale-ID reuse; no engine accessed");
}
