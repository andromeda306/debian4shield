// Host/QEMU only. Real candidate entrypoints/DrmDevice, injected IOCTL failures.
#include "gem.h"
#include <vector>
#include "engines/nvdec.h"
#include "engines/vic.h"
#include "uapi_headers/tegra_drm.h"
#include <cassert>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <fcntl.h>
#include <unistd.h>
#include <va/va_backend.h>
#include <va/va_drmcommon.h>
extern "C" VAStatus __vaDriverInit_1_0(VADriverContextP);

int main(int argc,char **argv)
{
    if(argc!=2)return 64;
    auto calls=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_fault_calls"));
    auto allocations=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_allocations"));
    auto closes=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_closes"));
    auto unexpected=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_unexpected"));
    assert(calls&&allocations&&closes&&unexpected);
    int fd=open("/dev/null",O_RDWR|O_CLOEXEC);assert(fd>=0);
    DrmDevice device(fd);
    VADriverContext context{};VADriverVTable table{};drm_state state{};
    state.fd=fd;context.vtable=&table;context.drm_state=&state;
    assert(__vaDriverInit_1_0(&context)==VA_STATUS_SUCCESS);
    VAConfigID config;VAContextID decoder;
    assert(table.vaCreateConfig(&context,VAProfileMPEG2Main,VAEntrypointVLD,nullptr,0,&config)==VA_STATUS_SUCCESS);
    assert(table.vaCreateContext(&context,config,128,80,VA_PROGRESSIVE,nullptr,0,&decoder)==VA_STATUS_SUCCESS);
    VASurfaceID surface;
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,80,&surface,1,nullptr,0)==VA_STATUS_SUCCESS);
    VAImageFormat format{};int count=0;VAImage image{};
    assert(table.vaQueryImageFormats(&context,&format,&count)==VA_STATUS_SUCCESS);
    assert(table.vaCreateImage(&context,&format,128,80,&image)==VA_STATUS_SUCCESS);
    assert(table.vaBeginPicture(&context,decoder,surface)==VA_STATUS_SUCCESS);
    assert(!shield_gpu_state().faulted());
    unsigned reason=0;
    if(!strcmp(argv[1],"wait")) {
        assert(device.waitSyncpoint(1,1)==-1&&errno==ETIMEDOUT);reason=2;
    } else if(!strcmp(argv[1],"submit-new")) {
        drm_tegra_channel_submit submit{};
        assert(device.ioctl(DRM_IOCTL_TEGRA_CHANNEL_SUBMIT,&submit)==-1&&errno==EIO);reason=1;
    } else if(!strcmp(argv[1],"submit-legacy")) {
        drm_tegra_submit submit{};
        assert(device.ioctl(DRM_IOCTL_TEGRA_SUBMIT,&submit)==-1&&errno==EIO);reason=1;
    } else if(!strcmp(argv[1],"status")) {
        shield_stop_gpu(ShieldGpuFailure::DecodeStatus);reason=3;
    } else return 64;
    assert(shield_gpu_state().faulted()&&shield_gpu_state().reason()==reason);
    const unsigned before=calls(),created=allocations();
    assert(before==unsigned(reason!=3));
    shield_stop_gpu(ShieldGpuFailure::Wait); // first failure reason is preserved
    assert(shield_gpu_state().reason()==reason);
    drm_tegra_channel_submit submit{};
    assert(device.ioctl(DRM_IOCTL_TEGRA_CHANNEL_SUBMIT,&submit)==-1);
    assert(device.waitSyncpoint(1,1)==-EIO&&calls()==before);
    assert(table.vaBeginPicture(&context,decoder,surface)==VA_STATUS_ERROR_OPERATION_FAILED);
    assert(table.vaRenderPicture(&context,decoder,nullptr,0)==VA_STATUS_ERROR_OPERATION_FAILED);
    assert(table.vaEndPicture(&context,decoder)==VA_STATUS_ERROR_OPERATION_FAILED);
    assert(table.vaGetImage(&context,surface,0,0,128,80,image.image_id)==VA_STATUS_ERROR_OPERATION_FAILED);
    assert(table.vaSyncSurface(&context,surface)==VA_STATUS_ERROR_OPERATION_FAILED);
    VASurfaceStatus status=VASurfaceSkipped;
    assert(table.vaQuerySurfaceStatus(&context,surface,&status)==VA_STATUS_ERROR_OPERATION_FAILED);
    assert(status==VASurfaceSkipped);
    void *mapping=reinterpret_cast<void*>(0x1);
    assert(table.vaMapBuffer(&context,image.buf,&mapping)==VA_STATUS_ERROR_OPERATION_FAILED);
    assert(!mapping);
    VASurfaceID denied=0xface;
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,80,&denied,1,nullptr,0)==VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(denied==0xface&&allocations()==created);
    {
        GemBuffer gem(device);assert(gem.allocate(4096)==-EIO);
        NvdecDevice nvdec(device);NvdecOp nop;
        assert(nvdec.open()==-EIO&&nvdec.run(nop)==-EIO);
        VicDevice vic(device);VicOp vop;
        assert(vic.open()==-EIO&&vic.run(vop)==-EIO);
    }
    // Software buffers and cleanup still work; no resource reset/retry path.
    VABufferID cpu;
    assert(table.vaCreateBuffer(&context,decoder,VASliceDataBufferType,16,1,nullptr,&cpu)==VA_STATUS_SUCCESS);
    assert(table.vaMapBuffer(&context,cpu,&mapping)==VA_STATUS_SUCCESS);
    assert(table.vaUnmapBuffer(&context,cpu)==VA_STATUS_SUCCESS);
    assert(table.vaDestroyBuffer(&context,cpu)==VA_STATUS_SUCCESS);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    assert(allocations()==closes());
    assert(__vaDriverInit_1_0(&context)==VA_STATUS_SUCCESS);
    assert(shield_gpu_state().faulted());
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,80,&denied,1,nullptr,0)==VA_STATUS_ERROR_ALLOCATION_FAILED);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    assert(calls()==before&&allocations()==created&&unexpected()==0);
    close(fd);
    puts("PASS: failure latched, GPU retries/maps/submits blocked, CPU cleanup works; no engine or hardware fault");
}
