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




    auto last=reinterpret_cast<uint64_t (*)()>(dlsym(RTLD_DEFAULT,"shield_test_last_gem_size"));
    assert(last);
    VAImageFormat format{};int count=0;
    assert(table.vaQueryImageFormats(&context,&format,&count)==VA_STATUS_SUCCESS);
    struct Example { unsigned width,height;uint64_t tiled,linear; };
    for(auto item : {Example{128,72,32768,30720}, Example{716,236,282624,276480},
                     Example{176,96,36864,36864}}) {
        VASurfaceID surface;
        assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,item.width,item.height,&surface,1,nullptr,0)==VA_STATUS_SUCCESS);
        assert(last()==item.tiled);
        VAImage image{};
        assert(table.vaCreateImage(&context,&format,item.width,item.height,&image)==VA_STATUS_SUCCESS);
        assert(last()==item.linear&&image.data_size==item.linear);
        assert(table.vaDestroyImage(&context,image.image_id)==VA_STATUS_SUCCESS);
        assert(table.vaDestroySurfaces(&context,&surface,1)==VA_STATUS_SUCCESS);
    }
    assert(allocations()==closes()&&unexpected()==0);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    close(fd);dlclose(handle);
    puts("PASS: actual tiled chroma allocation covers full GOBs; linear images unchanged; no engine accessed");
}
