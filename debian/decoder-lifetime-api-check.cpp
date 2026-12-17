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



    VAConfigID config;
    assert(table.vaCreateConfig(&context,VAProfileMPEG2Main,VAEntrypointVLD,nullptr,0,&config)==VA_STATUS_SUCCESS);
    for (unsigned iteration=0;iteration<512;++iteration) {
        VAContextID decoder;
        assert(table.vaCreateContext(&context,config,128,72,VA_PROGRESSIVE,nullptr,0,&decoder)==VA_STATUS_SUCCESS);
        unsigned char payload[64] = {1,2,3,4};
        VABufferID id;
        assert(table.vaCreateBuffer(&context,decoder,VASliceDataBufferType,sizeof(payload),1,payload,&id)==VA_STATUS_SUCCESS);
        void *mapping=nullptr;
        assert(table.vaMapBuffer(&context,id,&mapping)==VA_STATUS_SUCCESS);
        assert(std::memcmp(mapping,payload,sizeof(payload))==0);
        assert(table.vaMapBuffer(&context,id,&mapping)==VA_STATUS_SUCCESS);
        assert(table.vaDestroyBuffer(&context,id)==VA_STATUS_ERROR_OPERATION_FAILED);
        assert(table.vaUnmapBuffer(&context,id)==VA_STATUS_SUCCESS);
        assert(table.vaDestroyBuffer(&context,id)==VA_STATUS_ERROR_OPERATION_FAILED);
        assert(table.vaUnmapBuffer(&context,id)==VA_STATUS_SUCCESS);
        assert(table.vaUnmapBuffer(&context,id)==VA_STATUS_ERROR_INVALID_BUFFER);
        assert(table.vaDestroyBuffer(&context,id)==VA_STATUS_SUCCESS);
        assert(table.vaMapBuffer(&context,id,&mapping)==VA_STATUS_ERROR_INVALID_BUFFER);
        assert(table.vaDestroyBuffer(&context,id)==VA_STATUS_ERROR_INVALID_BUFFER);
        assert(table.vaDestroyContext(&context,decoder)==VA_STATUS_SUCCESS);
        assert(table.vaDestroyContext(&context,decoder)==VA_STATUS_ERROR_INVALID_CONTEXT);
        assert(table.vaEndPicture(&context,decoder)==VA_STATUS_ERROR_INVALID_CONTEXT);
    }
    VAImageFormat format{};int count=0;
    assert(table.vaQueryImageFormats(&context,&format,&count)==VA_STATUS_SUCCESS);
    VAImage image{};
    assert(table.vaCreateImage(&context,&format,128,72,&image)==VA_STATUS_SUCCESS);
    assert(table.vaDestroyBuffer(&context,image.buf)==VA_STATUS_ERROR_INVALID_BUFFER);
    assert(table.vaDestroyImage(&context,image.image_id)==VA_STATUS_SUCCESS);
    VASurfaceID surface;
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,72,&surface,1,nullptr,0)==VA_STATUS_SUCCESS);
    VAContextID decoder;
    assert(table.vaCreateContext(&context,config,128,72,VA_PROGRESSIVE,nullptr,0,&decoder)==VA_STATUS_SUCCESS);
    assert(table.vaBeginPicture(&context,decoder,surface)==VA_STATUS_SUCCESS);
    assert(table.vaDestroyContext(&context,decoder)==VA_STATUS_SUCCESS);
    assert(table.vaEndPicture(&context,decoder)==VA_STATUS_ERROR_INVALID_CONTEXT);
    assert(table.vaDestroySurfaces(&context,&surface,1)==VA_STATUS_SUCCESS);
    assert(allocations()==closes() && unexpected()==0);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    assert(allocations()==closes());
    close(fd);dlclose(handle);
    puts("PASS: 512 context/buffer retirement cycles, mapped ownership guards and pending-picture cancellation; no engine accessed");
}
