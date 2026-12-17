// Exercise actual driver VA image entrypoints under an allocation-only shim.
// No physical device, mapped GEM memory or engine command is used.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <fcntl.h>
#include <initializer_list>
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


    auto after = reinterpret_cast<void (*)(int)>(dlsym(RTLD_DEFAULT, "shield_test_fail_after"));
    assert(after);
    VASurfaceID ids[3] = {0xface,0xface,0xface};
    for (unsigned width : {0u,65535u,65536u,0xffffffffu})
        assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,width,72,ids,1,nullptr,0)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,72,nullptr,1,nullptr,0)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,72,ids,65,nullptr,0)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,72,ids,1,nullptr,1)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_RGB32,128,72,ids,1,nullptr,0)==VA_STATUS_ERROR_UNSUPPORTED_RT_FORMAT);
    VASurfaceAttrib attr{};
    attr.type=VASurfaceAttribPixelFormat;
    attr.value.type=VAGenericValueTypeInteger;
    attr.value.value.i=VA_FOURCC_RGBA;
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,72,ids,1,&attr,1)==VA_STATUS_ERROR_UNSUPPORTED_RT_FORMAT);
    assert(allocations()==0 && ids[0]==0xface);
    after(2);
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,72,ids,3,nullptr,0)==VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(allocations()==2 && closes()==2);
    for (auto id : ids) assert(id==0xface);
    after(-1);
    attr.value.value.i=VA_FOURCC_NV12;
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,130,74,ids,3,&attr,1)==VA_STATUS_SUCCESS);
    VASurfaceID duplicate[2]={ids[0],ids[0]};
    assert(table.vaDestroySurfaces(&context,duplicate,2)==VA_STATUS_ERROR_INVALID_PARAMETER);
    VASurfaceID invalid[2]={ids[0],VA_INVALID_ID};
    assert(table.vaDestroySurfaces(&context,invalid,2)==VA_STATUS_ERROR_INVALID_SURFACE);
    assert(table.vaDestroySurfaces(&context,ids,3)==VA_STATUS_SUCCESS);
    assert(allocations()==closes());
    assert(table.vaDestroySurfaces(&context,ids,3)==VA_STATUS_ERROR_INVALID_SURFACE);
    assert(table.vaDestroySurfaces(&context,nullptr,1)==VA_STATUS_ERROR_INVALID_PARAMETER);
    for (unsigned i=0;i<128;++i) {
        assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,72,ids,1,nullptr,0)==VA_STATUS_SUCCESS);
        assert(table.vaDestroySurfaces(&context,ids,1)==VA_STATUS_SUCCESS);
    }
    assert(unexpected()==0 && allocations()==closes());
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    assert(allocations()==closes());
    close(fd);
    dlclose(handle);
    puts("PASS: surface dimensions, partial allocation rollback and destruction; no engine accessed");
}
