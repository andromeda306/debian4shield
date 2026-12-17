// Allocation-only ARM64 mock: reject unsafe scale calls before any GPU work.
#include <cassert>
#include <cstdlib>
#include <dlfcn.h>
#include <fcntl.h>
#include <unistd.h>
#include <va/va_backend.h>
#include <va/va_drmcommon.h>
int main(int argc,char **argv)
{
    assert(argc==2);
    auto unexpected=reinterpret_cast<unsigned(*)()>(dlsym(RTLD_DEFAULT,"shield_test_unexpected"));
    assert(unexpected);
    void *lib=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL); assert(lib);
    auto init=reinterpret_cast<VAStatus(*)(VADriverContextP)>(dlsym(lib,"__vaDriverInit_1_0"));assert(init);
    int fd=open("/dev/null",O_RDWR|O_CLOEXEC);assert(fd>=0);
    VADriverContext ctx{};VADriverVTable api{};drm_state drm{};
    ctx.vtable=&api;ctx.drm_state=&drm;drm.fd=fd;assert(init(&ctx)==VA_STATUS_SUCCESS);
    VASurfaceID surface;
    assert(api.vaCreateSurfaces2(&ctx,VA_RT_FORMAT_YUV420,3840,2160,&surface,1,nullptr,0)==VA_STATUS_SUCCESS);
    VAImageFormat format{};format.fourcc=VA_FOURCC_NV12;
    VAImage image{};assert(api.vaCreateImage(&ctx,&format,1920,1080,&image)==VA_STATUS_SUCCESS);
    auto call=[&](int x,int y,unsigned w,unsigned h){return api.vaGetImage(&ctx,surface,x,y,w,h,image.image_id);};
    unsetenv("SHIELD_VIC_HALF_TEST");
    assert(call(0,0,3840,2160)==VA_STATUS_ERROR_INVALID_PARAMETER);
    setenv("SHIELD_VIC_HALF_TEST","0",1);
    assert(call(0,0,3840,2160)==VA_STATUS_ERROR_INVALID_PARAMETER);
    setenv("SHIELD_VIC_HALF_TEST","1",1);
    assert(call(1,0,3840,2160)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(call(0,1,3840,2160)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(call(0,0,3838,2160)==VA_STATUS_ERROR_INVALID_PARAMETER);
    setenv("SHIELD_CPU_DETILE","1",1);
    assert(call(0,0,3840,2160)==VA_STATUS_ERROR_INVALID_PARAMETER);
    unsetenv("SHIELD_CPU_DETILE");
    assert(unexpected()==0); // no maps/channels/submissions for rejected cases
    // Allowed geometry reaches mapping, deliberately blocked by this mock.
    assert(call(0,0,3840,2160)==VA_STATUS_ERROR_OPERATION_FAILED);
    assert(unexpected()==2);
    assert(api.vaDestroyImage(&ctx,image.image_id)==VA_STATUS_SUCCESS);
    assert(api.vaDestroySurfaces(&ctx,&surface,1)==VA_STATUS_SUCCESS);
    assert(api.vaTerminate(&ctx)==VA_STATUS_SUCCESS);
    close(fd);dlclose(lib);
}
