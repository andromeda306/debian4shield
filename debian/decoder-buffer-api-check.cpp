// Allocation-only ARM64 mock test. Never submits malformed input to hardware.
#include <cassert>
#include <cstdio>
#include <dlfcn.h>
#include <fcntl.h>
#include <unistd.h>
#include <va/va_backend.h>
#include <va/va_drmcommon.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 64;
    auto allocations = reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT, "shield_test_allocations"));
    auto closes = reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT, "shield_test_closes"));
    auto unexpected = reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT, "shield_test_unexpected"));
    assert(allocations && closes && unexpected);
    void *handle = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    auto init = reinterpret_cast<VAStatus (*)(VADriverContextP)>(dlsym(handle, "__vaDriverInit_1_0"));
    assert(init);
    int fd = open("/dev/null", O_RDWR | O_CLOEXEC);
    assert(fd >= 0);
    VADriverContext context{};
    VADriverVTable table{};
    drm_state state{};
    context.vtable = &table; context.drm_state = &state; state.fd = fd;
    assert(init(&context) == VA_STATUS_SUCCESS);
    VAConfigID config;
    assert(table.vaCreateConfig(&context, VAProfileMPEG2Main, VAEntrypointVLD, nullptr, 0, &config) == VA_STATUS_SUCCESS);
    VAContextID decoder;
    assert(table.vaCreateContext(&context, config, 128, 72, VA_PROGRESSIVE, nullptr, 0, &decoder) == VA_STATUS_SUCCESS);
    VABufferID buffer = 0xface;
    assert(table.vaCreateBuffer(&context, decoder, VASliceDataBufferType, 0x80000000u, 2, nullptr, &buffer) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaCreateBuffer(&context, decoder, VASliceDataBufferType, 0, 1, nullptr, &buffer) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaCreateBuffer(&context, decoder, VASliceDataBufferType, 1, 0, nullptr, &buffer) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaCreateBuffer(&context, decoder, VASliceDataBufferType, 1, 1, nullptr, nullptr) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(buffer == 0xface && allocations() == 0);
    auto make = [&](VABufferType type, unsigned size, unsigned count, void *data) {
        VABufferID id;
        assert(table.vaCreateBuffer(&context, decoder, type, size, count, data, &id) == VA_STATUS_SUCCESS);
        return id;
    };
    unsigned char bytes[4] = {0, 0, 1, 1};
    VABufferID data = make(VASliceDataBufferType, 4, 1, bytes);
    assert(table.vaRenderPicture(&context, decoder, &data, 1) == VA_STATUS_ERROR_INVALID_CONTEXT);
    assert(table.vaEndPicture(&context, decoder) == VA_STATUS_ERROR_INVALID_PARAMETER);
    VASurfaceID surface;
    assert(table.vaCreateSurfaces2(&context, VA_RT_FORMAT_YUV420, 128, 72, &surface, 1, nullptr, 0) == VA_STATUS_SUCCESS);
    assert(table.vaBeginPicture(&context, decoder, surface) == VA_STATUS_SUCCESS);
    assert(table.vaRenderPicture(&context, decoder, nullptr, 0) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaRenderPicture(&context, decoder, &data, 4097) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(table.vaRenderPicture(&context, decoder, &data, 1) == VA_STATUS_ERROR_INVALID_BUFFER);
    VABufferID short_picture = make(VAPictureParameterBufferType, 1, 1, bytes);
    assert(table.vaRenderPicture(&context, decoder, &short_picture, 1) == VA_STATUS_ERROR_INVALID_BUFFER);
    VAPictureParameterBufferMPEG2 picture{};
    picture.horizontal_size = 128; picture.vertical_size = 72;
    picture.forward_reference_picture = VA_INVALID_SURFACE;
    picture.backward_reference_picture = VA_INVALID_SURFACE;
    picture.picture_coding_type = 1;
    VABufferID picture_buffer = make(VAPictureParameterBufferType, sizeof(picture), 1, &picture);
    assert(table.vaRenderPicture(&context, decoder, &picture_buffer, 1) == VA_STATUS_SUCCESS);
    assert(table.vaEndPicture(&context, decoder) == VA_STATUS_ERROR_INVALID_PARAMETER);
    VASliceParameterBufferMPEG2 slice{};
    slice.slice_data_size = 8;
    VABufferID parameter = make(VASliceParameterBufferType, sizeof(slice), 1, &slice);
    VABufferID pair[] = {parameter, data};
    assert(table.vaRenderPicture(&context, decoder, pair, 2) == VA_STATUS_ERROR_INVALID_BUFFER);
    slice.slice_data_size = 1; slice.slice_data_offset = 0xffffffffu;
    pair[0] = make(VASliceParameterBufferType, sizeof(slice), 1, &slice);
    assert(table.vaRenderPicture(&context, decoder, pair, 2) == VA_STATUS_ERROR_INVALID_BUFFER);
    slice.slice_data_offset = 0; slice.slice_data_flag = VA_SLICE_DATA_FLAG_BEGIN;
    pair[0] = make(VASliceParameterBufferType, sizeof(slice), 1, &slice);
    assert(table.vaRenderPicture(&context, decoder, pair, 2) == VA_STATUS_ERROR_UNIMPLEMENTED);
    slice.slice_data_flag = VA_SLICE_DATA_FLAG_ALL;
    VASliceParameterBufferMPEG2 array[] = {slice, slice};
    pair[0] = make(VASliceParameterBufferType, sizeof(slice), 2, array);
    assert(table.vaRenderPicture(&context, decoder, pair, 2) == VA_STATUS_ERROR_UNIMPLEMENTED);
    pair[0] = make(VASliceParameterBufferType, sizeof(slice), 1, &slice);
    assert(table.vaRenderPicture(&context, decoder, pair, 1) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(allocations() == 1 && unexpected() == 0);
    // A valid pair gets as far as the mocked GEM mapping failure. It must
    // return an error instead of memset(nullptr), and EndPicture must not submit.
    assert(table.vaRenderPicture(&context, decoder, pair, 2) == VA_STATUS_ERROR_OPERATION_FAILED);
    assert(allocations() == 2 && unexpected() == 1);
    assert(table.vaEndPicture(&context, decoder) == VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(unexpected() == 1);
    assert(table.vaTerminate(&context) == VA_STATUS_SUCCESS);
    assert(allocations() == closes());
    close(fd); dlclose(handle);
    puts("PASS: ARM64 buffer bounds, unsupported slices and failed-map handling; no engine submission");
}
