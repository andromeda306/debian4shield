// Exercise actual driver VA image entrypoints under an allocation-only shim.
// No physical device, mapped GEM memory or engine command is used.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <fcntl.h>
#include <initializer_list>
#include <unistd.h>
#include <vector>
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




    VADriverContext second{};VADriverVTable second_table{};
    second.vtable=&second_table;second.drm_state=&state;
    assert(init(&second)==VA_STATUS_SUCCESS);
    // CPU payload budget is shared by displays, and mapped buffers keep it.
    constexpr unsigned MiB=1024*1024;
    VABufferID large,blocked=0xface;
    assert(table.vaCreateBuffer(&context,0,VASliceDataBufferType,64*MiB,1,nullptr,&large)==VA_STATUS_SUCCESS);
    assert(second_table.vaCreateBuffer(&second,0,VASliceDataBufferType,1,1,nullptr,&blocked)==VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(blocked==0xface);
    void *mapping=nullptr;
    assert(table.vaMapBuffer(&context,large,&mapping)==VA_STATUS_SUCCESS);
    assert(table.vaDestroyBuffer(&context,large)==VA_STATUS_ERROR_OPERATION_FAILED);
    assert(second_table.vaCreateBuffer(&second,0,VASliceDataBufferType,1,1,nullptr,&blocked)==VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(table.vaUnmapBuffer(&context,large)==VA_STATUS_SUCCESS);
    assert(table.vaDestroyBuffer(&context,large)==VA_STATUS_SUCCESS);
    assert(second_table.vaCreateBuffer(&second,0,VASliceDataBufferType,1,1,nullptr,&blocked)==VA_STATUS_SUCCESS);
    assert(second_table.vaDestroyBuffer(&second,blocked)==VA_STATUS_SUCCESS);

    // Sixteen contexts total across both displays, not16 per display.
    VAConfigID config,hconfig;
    assert(table.vaCreateConfig(&context,VAProfileMPEG2Main,VAEntrypointVLD,nullptr,0,&config)==VA_STATUS_SUCCESS);
    assert(second_table.vaCreateConfig(&second,VAProfileMPEG2Main,VAEntrypointVLD,nullptr,0,&hconfig)==VA_STATUS_SUCCESS);
    std::vector<VAContextID> a(8),b(8);
    for(auto &id:a)assert(table.vaCreateContext(&context,config,128,80,VA_PROGRESSIVE,nullptr,0,&id)==VA_STATUS_SUCCESS);
    for(auto &id:b)assert(second_table.vaCreateContext(&second,hconfig,128,80,VA_PROGRESSIVE,nullptr,0,&id)==VA_STATUS_SUCCESS);
    VAContextID extra=0xface;
    assert(second_table.vaCreateContext(&second,hconfig,128,80,VA_PROGRESSIVE,nullptr,0,&extra)==VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(extra==0xface);
    assert(table.vaDestroyContext(&context,a.back())==VA_STATUS_SUCCESS);a.pop_back();
    assert(second_table.vaCreateContext(&second,hconfig,128,80,VA_PROGRESSIVE,nullptr,0,&extra)==VA_STATUS_SUCCESS);b.push_back(extra);
    for(auto id:a)assert(table.vaDestroyContext(&context,id)==VA_STATUS_SUCCESS);
    for(auto id:b)assert(second_table.vaDestroyContext(&second,id)==VA_STATUS_SUCCESS);

    // Each4096x4096 two-GOB NV12 allocation is24MiB. Ten total use240MiB.
    // These GEMs are allocation-only mock records, not actual GPU/RAM storage.
    std::vector<VASurfaceID> first(5),other(5);
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,4096,4096,first.data(),5,nullptr,0)==VA_STATUS_SUCCESS);
    assert(second_table.vaCreateSurfaces2(&second,VA_RT_FORMAT_YUV420,4096,4096,other.data(),5,nullptr,0)==VA_STATUS_SUCCESS);
    auto created=allocations();
    VAImageFormat format{};int formats=0;
    assert(table.vaQueryImageFormats(&context,&format,&formats)==VA_STATUS_SUCCESS);
    VAImage sentinel;memset(&sentinel,0xa5,sizeof(sentinel));VAImage image=sentinel;
    auto refuse=[&] {
        assert(table.vaCreateImage(&context,&format,4096,4096,&image)==VA_STATUS_ERROR_ALLOCATION_FAILED);
        assert(memcmp(&image,&sentinel,sizeof(image))==0 && allocations()==created);
    };
    refuse();
    VAContextID picture;
    assert(table.vaCreateContext(&context,config,4096,4096,VA_PROGRESSIVE,nullptr,0,&picture)==VA_STATUS_SUCCESS);
    assert(table.vaBeginPicture(&context,picture,first[0])==VA_STATUS_SUCCESS);
    auto closed=closes();
    assert(table.vaDestroySurfaces(&context,first.data(),1)==VA_STATUS_SUCCESS);
    assert(closes()==closed);refuse(); // still charged while picture retains it
    assert(table.vaDestroyContext(&context,picture)==VA_STATUS_SUCCESS);
    assert(table.vaCreateImage(&context,&format,4096,4096,&image)==VA_STATUS_SUCCESS);
    assert(table.vaDestroyImage(&context,image.image_id)==VA_STATUS_SUCCESS);

    // A failed GEM creation must roll back its reservation and publication.
    fail(true);
    for(unsigned i=0;i<100;++i) {
        VASurfaceID id=0xface;
        assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,80,&id,1,nullptr,0)==VA_STATUS_ERROR_ALLOCATION_FAILED);
        assert(id==0xface);
    }
    fail(false);
    VASurfaceID tiny;
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,80,&tiny,1,nullptr,0)==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,&tiny,1)==VA_STATUS_SUCCESS);

    // Terminating one display frees its own objects, never resets another's
    // accounting. After both terminate, a fresh display regains the budget.
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    std::vector<VASurfaceID> more(5);
    assert(second_table.vaCreateSurfaces2(&second,VA_RT_FORMAT_YUV420,4096,4096,more.data(),5,nullptr,0)==VA_STATUS_SUCCESS);
    VASurfaceID denied=0xface;
    assert(second_table.vaCreateSurfaces2(&second,VA_RT_FORMAT_YUV420,4096,4096,&denied,1,nullptr,0)==VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(denied==0xface);
    assert(second_table.vaTerminate(&second)==VA_STATUS_SUCCESS);
    assert(allocations()==closes()&&unexpected()==0);
    assert(init(&context)==VA_STATUS_SUCCESS);
    first.resize(5);
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,4096,4096,first.data(),5,nullptr,0)==VA_STATUS_SUCCESS);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    assert(allocations()==closes()&&unexpected()==0);
    close(fd);dlclose(handle);
    puts("PASS: process-shared GEM/payload/context ceilings, retained charges and rollback; no engine or physical GPU allocations");
}
