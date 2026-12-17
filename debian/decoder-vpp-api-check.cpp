// Real driver API with only CPU allocation/operation mocks. No actual GPU access.
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <fcntl.h>
#include <unistd.h>
#include <va/va_backend.h>
#include <va/va_backend_vpp.h>
#include <va/va_drmcommon.h>
int main(int argc,char **argv){
 assert(argc==2);
 auto unexpected=reinterpret_cast<unsigned(*)()>(dlsym(RTLD_DEFAULT,"shield_test_unexpected"));
 auto calls=reinterpret_cast<unsigned(*)()>(dlsym(RTLD_DEFAULT,"shield_test_vic_calls"));assert(unexpected&&calls);
 void *lib=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);assert(lib);
 auto init=reinterpret_cast<VAStatus(*)(VADriverContextP)>(dlsym(lib,"__vaDriverInit_1_0"));assert(init);
 int fd=open("/dev/null",O_RDWR|O_CLOEXEC);assert(fd>=0);
 VADriverContext ctx{};VADriverVTable api{};VADriverVTableVPP vpp{};drm_state drm{};
 ctx.vtable=&api;ctx.vtable_vpp=&vpp;ctx.drm_state=&drm;drm.fd=fd;
 unsetenv("SHIELD_VIC_VPP_FAST_DOWNLOAD");unsetenv("SHIELD_VIC_VPP_TEST");unsetenv("SHIELD_CPU_DETILE");
 assert(init(&ctx)==VA_STATUS_SUCCESS);
 VAProfile profiles[5];int count=0;
 assert(api.vaQueryConfigProfiles(&ctx,profiles,&count)==VA_STATUS_SUCCESS&&count==4);
 VAConfigID config;
 assert(api.vaCreateConfig(&ctx,VAProfileNone,VAEntrypointVideoProc,nullptr,0,&config)==VA_STATUS_ERROR_UNSUPPORTED_ENTRYPOINT);
 setenv("SHIELD_VIC_VPP_TEST","1",1);setenv("SHIELD_VIC_HALF_TEST","1",1);setenv("SHIELD_VIC_BILINEAR_TEST","1",1);
 setenv("SHIELD_VIC_BILINEAR_TEST","0",1);
 assert(api.vaCreateConfig(&ctx,VAProfileNone,VAEntrypointVideoProc,nullptr,0,&config)==VA_STATUS_ERROR_UNSUPPORTED_ENTRYPOINT);
 setenv("SHIELD_VIC_BILINEAR_TEST","1",1);setenv("SHIELD_CPU_DETILE","0",1);
 assert(api.vaCreateConfig(&ctx,VAProfileNone,VAEntrypointVideoProc,nullptr,0,&config)==VA_STATUS_ERROR_UNSUPPORTED_ENTRYPOINT);
 unsetenv("SHIELD_CPU_DETILE");
 assert(api.vaQueryConfigProfiles(&ctx,profiles,&count)==VA_STATUS_SUCCESS&&count==5);
 assert(api.vaCreateConfig(&ctx,VAProfileNone,VAEntrypointVideoProc,nullptr,0,&config)==VA_STATUS_SUCCESS);
 VAProfile queried_profile=VAProfileH264High;VAEntrypoint queried_entry=VAEntrypointVLD;
 VAConfigAttrib queried_attrs[2]{};queried_attrs[1].value=0x12345678;int queried_count=-1;
 assert(api.vaQueryConfigAttributes(&ctx,config,&queried_profile,&queried_entry,queried_attrs,&queried_count)==VA_STATUS_SUCCESS);
 assert(queried_profile==VAProfileNone&&queried_entry==VAEntrypointVideoProc&&queried_count==1);
 assert(queried_attrs[0].type==VAConfigAttribRTFormat&&queried_attrs[0].value==VA_RT_FORMAT_YUV420);
 assert(queried_attrs[1].value==0x12345678);
 assert(api.vaQueryConfigAttributes(&ctx,config,nullptr,&queried_entry,queried_attrs,&queried_count)==VA_STATUS_ERROR_INVALID_PARAMETER);
 assert(api.vaQueryConfigAttributes(&ctx,config,&queried_profile,&queried_entry,nullptr,&queried_count)==VA_STATUS_ERROR_INVALID_PARAMETER);
 unsetenv("SHIELD_VIC_VPP_TEST");
 assert(api.vaQueryConfigAttributes(&ctx,config,&queried_profile,&queried_entry,queried_attrs,&queried_count)==VA_STATUS_ERROR_INVALID_CONFIG);
 setenv("SHIELD_VIC_VPP_TEST","1",1);
 unsigned attrs=0;assert(api.vaQuerySurfaceAttributes(&ctx,config,nullptr,&attrs)==VA_STATUS_SUCCESS&&attrs==5);
 VASurfaceAttrib attributes[5];std::memset(attributes,0xa5,sizeof(attributes));attrs=4;
 assert(api.vaQuerySurfaceAttributes(&ctx,config,attributes,&attrs)==VA_STATUS_ERROR_MAX_NUM_EXCEEDED&&attrs==5);
 for(auto x:reinterpret_cast<unsigned char(&)[sizeof(attributes)]>(attributes))assert(x==0xa5);
 attrs=5;assert(api.vaQuerySurfaceAttributes(&ctx,config,attributes,&attrs)==VA_STATUS_SUCCESS);
 VASurfaceID src,dst;
 assert(api.vaCreateSurfaces2(&ctx,VA_RT_FORMAT_YUV420,3840,2160,&src,1,nullptr,0)==VA_STATUS_SUCCESS);
 assert(api.vaCreateSurfaces2(&ctx,VA_RT_FORMAT_YUV420,1920,1080,&dst,1,nullptr,0)==VA_STATUS_SUCCESS);
 VAContextID context;
 assert(api.vaCreateContext(&ctx,config,1280,720,VA_PROGRESSIVE,nullptr,0,&context)==VA_STATUS_ERROR_INVALID_PARAMETER);
 assert(api.vaCreateContext(&ctx,config,1920,1080,VA_PROGRESSIVE,nullptr,0,&context)==VA_STATUS_SUCCESS);
 VAProcPipelineCaps caps{};assert(vpp.vaQueryVideoProcPipelineCaps(&ctx,context,nullptr,0,&caps)==VA_STATUS_SUCCESS);
 assert(caps.min_input_width==3840&&caps.max_output_height==1080&&caps.num_output_pixel_formats==1);
 assert(api.vaBeginPicture(&ctx,context,src)==VA_STATUS_ERROR_INVALID_SURFACE);
 VARectangle full={0,0,3840,2160},bad={1,0,3839,2160};
 VAProcPipelineParameterBuffer p{};p.surface=src;p.surface_region=&full;
 auto render=[&](VAProcPipelineParameterBuffer value){
  assert(api.vaBeginPicture(&ctx,context,dst)==VA_STATUS_SUCCESS);
  VABufferID id;assert(api.vaCreateBuffer(&ctx,context,VAProcPipelineParameterBufferType,sizeof(value),1,&value,&id)==VA_STATUS_SUCCESS);
  auto result=api.vaRenderPicture(&ctx,context,&id,1);
  assert(api.vaDestroyBuffer(&ctx,id)==VA_STATUS_SUCCESS);return result;
 };
 auto reject=[&](VAProcPipelineParameterBuffer value){
  assert(render(value)!=VA_STATUS_SUCCESS);
  assert(api.vaEndPicture(&ctx,context)!=VA_STATUS_SUCCESS);
  assert(!unexpected()&&!calls());
 };
 auto invalid=p;invalid.surface_region=&bad;reject(invalid);
 invalid=p;invalid.num_filters=1;reject(invalid);
 invalid=p;invalid.rotation_state=VA_ROTATION_90;reject(invalid);
 invalid=p;invalid.blend_state=reinterpret_cast<VABlendState*>(1);reject(invalid);
 invalid=p;invalid.output_color_standard=VAProcColorStandardBT709;reject(invalid);
 invalid=p;invalid.output_color_properties.color_range=VA_SOURCE_RANGE_FULL;reject(invalid);
 invalid=p;invalid.input_surface_flag=VA_TOP_FIELD;reject(invalid);
 invalid=p;invalid.va_reserved[0]=1;reject(invalid);
 invalid=p;invalid.output_hdr_metadata=reinterpret_cast<VAHdrMetaData*>(1);reject(invalid);
 assert(render(p)==VA_STATUS_SUCCESS);full.x=42; // Nested input rectangle was validated/snapshotted at Render.
 assert(api.vaEndPicture(&ctx,context)==VA_STATUS_SUCCESS&&calls()==1&&!unexpected());
 auto allocations=reinterpret_cast<unsigned(*)()>(dlsym(RTLD_DEFAULT,"shield_test_allocations"));assert(allocations);
 unsigned before_images=allocations();setenv("SHIELD_VIC_VPP_FAST_DOWNLOAD","1",1);
 VAImageFormat fmt{};fmt.fourcc=VA_FOURCC_NV12;VAImage image{};
 assert(api.vaCreateImage(&ctx,&fmt,1920,1080,&image)==VA_STATUS_SUCCESS);
 assert(allocations()==before_images); // A CPU-backed VAImage must allocate no GPU buffer.
 void *data=nullptr;assert(api.vaMapBuffer(&ctx,image.buf,&data)==VA_STATUS_SUCCESS&&data);
 for(unsigned i=0;i<32;++i)assert(!static_cast<unsigned char*>(data)[i]);
 assert(api.vaDestroyImage(&ctx,image.image_id)==VA_STATUS_ERROR_OPERATION_FAILED);
 assert(api.vaUnmapBuffer(&ctx,image.buf)==VA_STATUS_SUCCESS);
 assert(api.vaGetImage(&ctx,dst,0,0,1920,1080,image.image_id)==VA_STATUS_ERROR_OPERATION_FAILED);
 assert(unexpected()==1&&calls()==1); // Only blocked source CPU mapping; no extra VIC work.
 assert(api.vaDestroyImage(&ctx,image.image_id)==VA_STATUS_SUCCESS);
 VAContextID decoder;assert(api.vaCreateContext(&ctx,1002,1920,1080,VA_PROGRESSIVE,nullptr,0,&decoder)==VA_STATUS_SUCCESS);
 assert(api.vaBeginPicture(&ctx,decoder,dst)==VA_STATUS_ERROR_INVALID_SURFACE); // Never decode tiled pixels into a linear surface.
 assert(api.vaDestroyContext(&ctx,decoder)==VA_STATUS_SUCCESS);
 full.x=0;
 for(unsigned i=1;i<2304;++i){assert(render(p)==VA_STATUS_SUCCESS);assert(api.vaEndPicture(&ctx,context)==VA_STATUS_SUCCESS);}
 assert(api.vaBeginPicture(&ctx,context,dst)==VA_STATUS_ERROR_OPERATION_FAILED);
 setenv("SHIELD_VIC_LONG_TEST","1",1);setenv("SHIELD_VIC_SUSTAINED_TEST","1",1);setenv("SHIELD_H264_BENCH_TEST","1",1);
#ifdef SHIELD_VIC_LONG_BUILD
 for(unsigned i=2304;i<7168;++i){assert(render(p)==VA_STATUS_SUCCESS);assert(api.vaEndPicture(&ctx,context)==VA_STATUS_SUCCESS);}
 assert(api.vaBeginPicture(&ctx,context,dst)==VA_STATUS_ERROR_OPERATION_FAILED);
 unsetenv("SHIELD_VIC_LONG_TEST");
 assert(api.vaBeginPicture(&ctx,context,dst)==VA_STATUS_ERROR_OPERATION_FAILED);
#else
 assert(api.vaBeginPicture(&ctx,context,dst)==VA_STATUS_ERROR_OPERATION_FAILED);
#endif
 assert(api.vaDestroyContext(&ctx,context)==VA_STATUS_SUCCESS);
 assert(api.vaDestroySurfaces(&ctx,&src,1)==VA_STATUS_SUCCESS);
 assert(api.vaDestroySurfaces(&ctx,&dst,1)==VA_STATUS_SUCCESS);
 assert(api.vaTerminate(&ctx)==VA_STATUS_SUCCESS);close(fd);dlclose(lib);
}
