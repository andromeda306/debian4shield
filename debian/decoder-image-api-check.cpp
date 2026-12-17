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

    VAImageFormat format{};
    int count = 0;
    assert(table.vaQueryImageFormats(&context, &format, &count) == VA_STATUS_SUCCESS);
    assert(count == 1 && format.fourcc == VA_FOURCC_NV12 && format.bits_per_pixel == 12);
    assert(table.vaQueryImageFormats(&context, nullptr, &count) == VA_STATUS_ERROR_INVALID_PARAMETER);
    VAImage image{};
    image.image_id = 0xface;
    VAImageFormat unsupported{};
    unsupported.fourcc = VA_FOURCC_RGBA;
    assert(table.vaCreateImage(&context, &unsupported, 128, 72, &image) == VA_STATUS_ERROR_INVALID_IMAGE_FORMAT);
    assert(table.vaCreateImage(&context, nullptr, 128, 72, &image) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaCreateImage(&context, &format, 128, 72, nullptr) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaCreateImage(&context, &format, 0, 72, &image) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(allocations() == 0 && image.image_id == 0xface);
    fail(true);
    assert(table.vaCreateImage(&context, &format, 128, 72, &image) == VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(image.image_id == 0xface);
    fail(false);

    assert(table.vaCreateImage(&context, &format, 128, 72, &image) == VA_STATUS_SUCCESS);
    assert(image.width == 128 && image.height == 72 && image.data_size == 30720);
    assert(image.pitches[0] == 256 && image.pitches[1] == 256 && image.pitches[2] == 0);
    assert(image.offsets[0] == 0 && image.offsets[1] == 20480 && image.offsets[2] == 0);
    for (auto reserved : image.va_reserved) assert(reserved == 0);
    assert(allocations() == 1);
    VASurfaceID surface;
    assert(table.vaCreateSurfaces2(&context, VA_RT_FORMAT_YUV420, 128, 72, &surface, 1, nullptr, 0) == VA_STATUS_SUCCESS);
    assert(table.vaDeriveImage(&context, surface, &image) == VA_STATUS_ERROR_OPERATION_FAILED);
    assert(table.vaDeriveImage(&context, VA_INVALID_ID, &image) == VA_STATUS_ERROR_INVALID_SURFACE);
    assert(table.vaGetImage(&context, VA_INVALID_ID, 0, 0, 128, 72, image.image_id) == VA_STATUS_ERROR_INVALID_SURFACE);
    assert(table.vaGetImage(&context, surface, 0, 0, 128, 72, surface) == VA_STATUS_ERROR_INVALID_IMAGE);
    assert(table.vaGetImage(&context, surface, 0, 0, 128, 72, VA_INVALID_ID) == VA_STATUS_ERROR_INVALID_IMAGE);
    for (int offset : {-1, 1}) {
        assert(table.vaGetImage(&context, surface, offset, 0, 128, 72, image.image_id) == VA_STATUS_ERROR_INVALID_PARAMETER);
        assert(table.vaGetImage(&context, surface, 0, offset, 128, 72, image.image_id) == VA_STATUS_ERROR_INVALID_PARAMETER);
    }
    assert(table.vaGetImage(&context, surface, 0, 0, 126, 72, image.image_id) == VA_STATUS_ERROR_INVALID_PARAMETER);
    VAImage smaller{};
    assert(table.vaCreateImage(&context, &format, 64, 32, &smaller) == VA_STATUS_SUCCESS);
    assert(table.vaGetImage(&context, surface, 0, 0, 128, 72, smaller.image_id) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaDestroyImage(&context, smaller.image_id) == VA_STATUS_SUCCESS);
    auto saved_id = image.image_id;
    auto saved_buffer = image.buf;
    assert(table.vaDestroyImage(&context, image.image_id) == VA_STATUS_SUCCESS);
    assert(table.vaDestroyImage(&context, saved_id) == VA_STATUS_ERROR_INVALID_IMAGE);
    assert(table.vaDestroyImage(&context, 0) == VA_STATUS_ERROR_INVALID_IMAGE);
    assert(table.vaGetImage(&context, surface, 0, 0, 128, 72, saved_id) == VA_STATUS_ERROR_INVALID_IMAGE);
    void *mapping = nullptr;
    assert(table.vaMapBuffer(&context, saved_buffer, &mapping) == VA_STATUS_ERROR_INVALID_BUFFER);
    // Exercise retirement of both handles repeatedly, not just GEM release.
    for (unsigned i = 0; i < 64; ++i) {
        assert(table.vaCreateImage(&context, &format, 130, 74, &image) == VA_STATUS_SUCCESS);
        assert(table.vaDestroyImage(&context, image.image_id) == VA_STATUS_SUCCESS);
    }
    assert(unexpected() == 0);  // Rejected operations never attempted map or submit.
    assert(table.vaTerminate(&context) == VA_STATUS_SUCCESS);
    assert(allocations() == closes());
    assert(fcntl(fd, F_GETFD) >= 0);
    close(fd);
    dlclose(handle);
    puts("PASS: ARM64 mocked image validation, tiled-derive rejection and handle retirement; hardware NOT tested");
}
