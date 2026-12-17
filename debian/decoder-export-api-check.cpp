// Exercise actual surface export entrypoint under an allocation-only shim.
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




    VASurfaceID surface;
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,80,&surface,1,nullptr,0)==VA_STATUS_SUCCESS);
    VADRMPRIMESurfaceDescriptor descriptor, sentinel;
    memset(&sentinel,0xa5,sizeof(sentinel));
    const unsigned before=allocations();
    for(unsigned flags : {0u, unsigned(VA_EXPORT_SURFACE_READ_ONLY),
                          unsigned(VA_EXPORT_SURFACE_WRITE_ONLY),
                          unsigned(VA_EXPORT_SURFACE_READ_WRITE | VA_EXPORT_SURFACE_SEPARATE_LAYERS),
                          unsigned(VA_EXPORT_SURFACE_READ_ONLY | VA_EXPORT_SURFACE_COMPOSED_LAYERS),
                          0xffffffffu}) {
        descriptor=sentinel;
        assert(table.vaExportSurfaceHandle(&context,surface,VA_SURFACE_ATTRIB_MEM_TYPE_DRM_PRIME_2,flags,&descriptor)==VA_STATUS_ERROR_UNIMPLEMENTED);
        assert(memcmp(&descriptor,&sentinel,sizeof(descriptor))==0);
    }
    assert(table.vaExportSurfaceHandle(&context,surface,VA_SURFACE_ATTRIB_MEM_TYPE_DRM_PRIME_2,0,nullptr)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaExportSurfaceHandle(&context,surface,0,0,&descriptor)==VA_STATUS_ERROR_UNSUPPORTED_MEMORY_TYPE);
    assert(table.vaExportSurfaceHandle(&context,VA_INVALID_SURFACE,VA_SURFACE_ATTRIB_MEM_TYPE_DRM_PRIME_2,0,&descriptor)==VA_STATUS_ERROR_INVALID_SURFACE);
    assert(memcmp(&descriptor,&sentinel,sizeof(descriptor))==0);
    assert(allocations()==before && unexpected()==0);
    assert(table.vaDestroySurfaces(&context,&surface,1)==VA_STATUS_SUCCESS);
    assert(table.vaExportSurfaceHandle(&context,surface,VA_SURFACE_ATTRIB_MEM_TYPE_DRM_PRIME_2,0,&descriptor)==VA_STATUS_ERROR_INVALID_SURFACE);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    assert(allocations()==closes());close(fd);dlclose(handle);
    puts("PASS: unverified export refused, output untouched, no FD or engine request");
}
