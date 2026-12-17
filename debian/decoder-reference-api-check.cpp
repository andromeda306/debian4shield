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




    VASurfaceID surfaces[2],small;
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,72,surfaces,2,nullptr,0)==VA_STATUS_SUCCESS);
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,64,32,&small,1,nullptr,0)==VA_STATUS_SUCCESS);
    auto submit=[&](VAContextID decoder,void *picture,unsigned size) {
        assert(table.vaBeginPicture(&context,decoder,surfaces[0])==VA_STATUS_SUCCESS);
        VABufferID id;
        assert(table.vaCreateBuffer(&context,decoder,VAPictureParameterBufferType,size,1,picture,&id)==VA_STATUS_SUCCESS);
        auto status=table.vaRenderPicture(&context,decoder,&id,1);
        assert(table.vaDestroyBuffer(&context,id)==VA_STATUS_SUCCESS);
        return status;
    };
    VAConfigID config;VAContextID decoder;
    assert(table.vaCreateConfig(&context,VAProfileMPEG2Main,VAEntrypointVLD,nullptr,0,&config)==VA_STATUS_SUCCESS);
    assert(table.vaCreateContext(&context,config,128,72,VA_PROGRESSIVE,nullptr,0,&decoder)==VA_STATUS_SUCCESS);
    VAPictureParameterBufferMPEG2 mpeg{};
    mpeg.horizontal_size=128;mpeg.vertical_size=72;mpeg.backward_reference_picture=VA_INVALID_SURFACE;
    for(auto reference : {small, VASurfaceID(0), VASurfaceID(0xfffffffe)}) {
        mpeg.forward_reference_picture=reference;
        assert(submit(decoder,&mpeg,sizeof(mpeg))==VA_STATUS_ERROR_INVALID_SURFACE);
    }
    mpeg.forward_reference_picture=surfaces[1];
    assert(submit(decoder,&mpeg,sizeof(mpeg))==VA_STATUS_SUCCESS);
    assert(table.vaDestroyContext(&context,decoder)==VA_STATUS_SUCCESS);
    assert(table.vaCreateConfig(&context,VAProfileH264Main,VAEntrypointVLD,nullptr,0,&config)==VA_STATUS_SUCCESS);
    assert(table.vaCreateContext(&context,config,128,72,VA_PROGRESSIVE,nullptr,0,&decoder)==VA_STATUS_SUCCESS);
    VAPictureParameterBufferH264 h264{};
    for(auto &reference:h264.ReferenceFrames)reference.picture_id=VA_INVALID_SURFACE;
    for(unsigned count : {17u,255u}) {
        h264.num_ref_frames=count;
        assert(submit(decoder,&h264,sizeof(h264))==VA_STATUS_ERROR_INVALID_PARAMETER);
    }
    h264.num_ref_frames=16;
    assert(submit(decoder,&h264,sizeof(h264))==VA_STATUS_SUCCESS);
    h264.num_ref_frames=1;h264.ReferenceFrames[0].picture_id=small;
    assert(submit(decoder,&h264,sizeof(h264))==VA_STATUS_ERROR_INVALID_SURFACE);
    assert(table.vaEndPicture(&context,decoder)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(allocations()==3&&unexpected()==0);
    assert(table.vaDestroyContext(&context,decoder)==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,surfaces,2)==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,&small,1)==VA_STATUS_SUCCESS);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    assert(allocations()==closes());close(fd);dlclose(handle);
    puts("PASS: reference geometry and H264 array-count preflight; no codec engine opened");
}
