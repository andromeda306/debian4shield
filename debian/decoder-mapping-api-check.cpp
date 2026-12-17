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




    auto enable=reinterpret_cast<void (*)(bool)>(dlsym(RTLD_DEFAULT,"shield_test_enable_mapping"));
    auto live=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_live_maps"));
    auto requests=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_mapping_requests"));
    assert(enable&&live&&requests);enable(true);
    VAImageFormat format{};int count=0;
    assert(table.vaQueryImageFormats(&context,&format,&count)==VA_STATUS_SUCCESS);
    VASurfaceID surface;
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,72,&surface,1,nullptr,0)==VA_STATUS_SUCCESS);
    for(unsigned i=0;i<64;++i) {
        VAImage image{};
        assert(table.vaCreateImage(&context,&format,128,72,&image)==VA_STATUS_SUCCESS);
        void *first=nullptr,*second=nullptr;
        assert(table.vaMapBuffer(&context,image.buf,&first)==VA_STATUS_SUCCESS);
        assert(table.vaMapBuffer(&context,image.buf,&second)==VA_STATUS_SUCCESS);
        assert(first==second&&live()==1);
        static_cast<unsigned char *>(first)[0]=0x5a;
        auto before=requests();
        assert(table.vaGetImage(&context,surface,0,0,128,72,image.image_id)==VA_STATUS_ERROR_OPERATION_FAILED);
        assert(requests()==before&&unexpected()==0);
        assert(table.vaDestroyImage(&context,image.image_id)==VA_STATUS_ERROR_OPERATION_FAILED);
        assert(live()==1&&static_cast<unsigned char *>(first)[0]==0x5a);
        assert(table.vaUnmapBuffer(&context,image.buf)==VA_STATUS_SUCCESS);
        assert(table.vaDestroyImage(&context,image.image_id)==VA_STATUS_ERROR_OPERATION_FAILED);
        assert(table.vaUnmapBuffer(&context,image.buf)==VA_STATUS_SUCCESS);
        assert(table.vaDestroyImage(&context,image.image_id)==VA_STATUS_SUCCESS);
        assert(live()==0);
        assert(table.vaMapBuffer(&context,image.buf,&first)==VA_STATUS_ERROR_INVALID_BUFFER);
    }
    assert(table.vaDestroySurfaces(&context,&surface,1)==VA_STATUS_SUCCESS);
    assert(allocations()==closes()&&unexpected()==0&&live()==0);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    close(fd);dlclose(handle);
    puts("PASS: mapped images retain storage, block device writes and unmap before release; no engine accessed");
}
