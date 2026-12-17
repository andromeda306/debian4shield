/* Actual libavfilter graph, mocked VAAPI only: no DRM/device access. */
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <va/va.h>
#include "libavfilter/avfilter.h"
#include "libavfilter/buffersrc.h"
#include "libavfilter/buffersink.h"
#include "libavutil/hwcontext.h"
#include "libavutil/hwcontext_vaapi.h"
static unsigned creates,destroys,gets,maps,unmaps;
static int bad_layout,wrong_vendor;
static unsigned char image_data[2048*1088*3/2];
const char *vaQueryVendorString(VADisplay d) { return wrong_vendor ? "unrelated" : "Tegra VIC/NVDEC driver"; }
VAStatus vaCreateImage(VADisplay d,VAImageFormat *format,int w,int h,VAImage *image) {
 assert(w==1920&&h==1080);++creates;memset(image,0,sizeof(*image));
 image->format=*format;image->width=w;image->height=h;image->image_id=3;image->buf=4;
 image->num_planes=2;image->pitches[0]=image->pitches[1]=2048;image->offsets[1]=2048*1088;
 image->data_size=bad_layout ? 64 : sizeof(image_data);return VA_STATUS_SUCCESS;
}
VAStatus vaDestroyImage(VADisplay d,VAImageID i){++destroys;return VA_STATUS_SUCCESS;}
VAStatus vaSyncSurface(VADisplay d,VASurfaceID s){return VA_STATUS_SUCCESS;}
VAStatus vaGetImage(VADisplay d,VASurfaceID s,int x,int y,unsigned w,unsigned h,VAImageID i){assert(!x&&!y&&w==3840&&h==2160);++gets;return VA_STATUS_SUCCESS;}
VAStatus vaMapBuffer(VADisplay d,VABufferID b,void **p){++maps;*p=image_data;return VA_STATUS_SUCCESS;}
VAStatus vaUnmapBuffer(VADisplay d,VABufferID b){++unmaps;return VA_STATUS_SUCCESS;}
VAStatus vaTerminate(VADisplay d){return VA_STATUS_SUCCESS;}
static void run_case(int invalid_frame,int layout,int vendor) {
 AVFilterGraph *graph=avfilter_graph_alloc();assert(graph);graph->nb_threads=2;
 AVFilterContext *source=NULL,*filter=NULL,*sink=NULL;
 AVBufferRef *device=av_hwdevice_ctx_alloc(AV_HWDEVICE_TYPE_VAAPI);assert(device);
 AVHWDeviceContext *dev=(AVHWDeviceContext*)device->data;
 ((AVVAAPIDeviceContext*)dev->hwctx)->display=(VADisplay)(uintptr_t)1;
 AVBufferRef *frames=av_hwframe_ctx_alloc(device);assert(frames);
 AVHWFramesContext *fc=(AVHWFramesContext*)frames->data;
 fc->format=AV_PIX_FMT_VAAPI;fc->sw_format=AV_PIX_FMT_NV12;fc->width=3840;fc->height=2160;
 source=avfilter_graph_alloc_filter(graph,avfilter_get_by_name("buffer"),"in");assert(source);
 AVBufferSrcParameters *params=av_buffersrc_parameters_alloc();assert(params);params->hw_frames_ctx=frames;params->format=AV_PIX_FMT_VAAPI;params->width=3840;params->height=2160;params->time_base=(AVRational){1,24};params->sample_aspect_ratio=(AVRational){4,3};params->color_range=AVCOL_RANGE_MPEG;
 assert(av_buffersrc_parameters_set(source,params)>=0);av_free(params);
 assert(avfilter_init_str(source,NULL)>=0);
 assert(avfilter_graph_create_filter(&filter,avfilter_get_by_name("scale_shield"),"scale",NULL,NULL,graph)>=0);
 assert(avfilter_graph_create_filter(&sink,avfilter_get_by_name("buffersink"),"out",NULL,NULL,graph)>=0);
 assert(avfilter_link(source,0,filter,0)>=0&&avfilter_link(filter,0,sink,0)>=0);
 bad_layout=layout;wrong_vendor=vendor;unsigned prior_gets=gets,prior_maps=maps;
 int err=avfilter_graph_config(graph,NULL);
 if(vendor){assert(err<0&&gets==prior_gets);goto done;}
 assert(err>=0);
 AVFrame *input=av_frame_alloc(),*output=av_frame_alloc();assert(input&&output);
 input->format=AV_PIX_FMT_VAAPI;input->width=3840;input->height=2160;input->pts=123;
 input->sample_aspect_ratio=(AVRational){4,3};input->color_range=AVCOL_RANGE_MPEG;
 input->hw_frames_ctx=av_buffer_ref(frames);input->buf[0]=av_buffer_alloc(1);assert(input->buf[0]);input->data[3]=(uint8_t*)(uintptr_t)10;
 if(invalid_frame==1)input->flags|=AV_FRAME_FLAG_INTERLACED;
 if(invalid_frame==2)input->crop_left=2;
 assert(av_buffersrc_add_frame(source,input)>=0);
 err=av_buffersink_get_frame(sink,output);
 if(invalid_frame||layout){assert(err<0&&maps==prior_maps);if(invalid_frame)assert(gets==prior_gets);}
 else {
  assert(err>=0&&output->width==1920&&output->height==1080&&output->format==AV_PIX_FMT_NV12);
  assert(output->pts==123&&!output->hw_frames_ctx&&output->color_range==AVCOL_RANGE_MPEG);
  for(unsigned p=0;p<2;++p)for(unsigned y=0;y<(p?540:1080);++y)
   assert(!memcmp(output->data[p]+(size_t)y*output->linesize[p],image_data+(p?2048*1088:0)+(size_t)y*2048,1920));
 }
 av_frame_free(&input);av_frame_free(&output);
done:
 avfilter_graph_free(&graph);av_buffer_unref(&frames);av_buffer_unref(&device);
 assert(creates==destroys&&maps==unmaps);
}
int main(void) {
 for(size_t i=0;i<sizeof(image_data);++i)image_data[i]=(i*37+i/113)%251;
 unsetenv("SHIELD_VIC_FFMPEG_TEST");
 AVFilterGraph *g=avfilter_graph_alloc();AVFilterContext *f=NULL;
 assert(avfilter_graph_create_filter(&f,avfilter_get_by_name("scale_shield"),"disabled",NULL,NULL,g)<0);avfilter_graph_free(&g);
 assert(!creates&&!maps&&!gets);
 setenv("SHIELD_VIC_FFMPEG_TEST","1",1);setenv("SHIELD_VIC_HALF_TEST","1",1);setenv("SHIELD_VIC_BILINEAR_TEST","1",1);
 run_case(0,0,0);run_case(1,0,0);run_case(2,0,0);run_case(0,1,0);run_case(0,0,1);
 return 0;
}
