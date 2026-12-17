// Diagnostic only: decode on NVDEC, scale into a smaller VAImage, then download.
// Requires the separately guarded half-scale driver; no production VPP claim.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <thread>
#include <system_error>
#include "vic-copy-rows.h"
extern "C" {
#include <libavcodec/avcodec.h>
#include <libavformat/avformat.h>
#include <libavutil/hwcontext.h>
#include <libavutil/hwcontext_vaapi.h>
#include <va/va.h>
}
static AVPixelFormat choose(AVCodecContext *,const AVPixelFormat *p)
{ for(;*p!=AV_PIX_FMT_NONE;++p)if(*p==AV_PIX_FMT_VAAPI)return *p;return AV_PIX_FMT_NONE; }
static void require(bool ok,const char *where)
{ if(!ok){std::fprintf(stderr,"FAIL: %s\n",where);std::exit(1);} }
int main(int argc,char **argv)
{
    require(argc==4,"usage: probe input.h264 frames output.raw-or--");
    int limit=std::atoi(argv[2]);require(limit>0&&limit<=2400,"frame budget");
    require(std::getenv("SHIELD_VIC_SUSTAINED_TEST") && !std::strcmp(std::getenv("SHIELD_VIC_SUSTAINED_TEST"),"1"),"sustained test opt-in");
    require(!std::strcmp(argv[3],"-")||limit<=8,"raw output limited to eight frames");
    FILE *output=std::strcmp(argv[3],"-")?std::fopen(argv[3],"wb"):nullptr;
    require(!std::strcmp(argv[3],"-")||output,"output");
    const auto all=std::chrono::steady_clock::now();
    AVFormatContext *fmt=nullptr;require(avformat_open_input(&fmt,argv[1],nullptr,nullptr)>=0,"open input");
    require(avformat_find_stream_info(fmt,nullptr)>=0,"stream info");
    int stream=av_find_best_stream(fmt,AVMEDIA_TYPE_VIDEO,-1,-1,nullptr,0);require(stream>=0,"video stream");
    auto *par=fmt->streams[stream]->codecpar;
    require(par->codec_id==AV_CODEC_ID_H264&&par->width==3840&&par->height==2160,"reviewed H264 geometry");
    AVBufferRef *device=nullptr;
    require(av_hwdevice_ctx_create(&device,AV_HWDEVICE_TYPE_VAAPI,"/dev/dri/renderD128",nullptr,0)>=0,"VAAPI device");
    const AVCodec *codec=avcodec_find_decoder(AV_CODEC_ID_H264);require(codec,"H264 decoder");
    AVCodecContext *ctx=avcodec_alloc_context3(codec);require(ctx,"codec context");
    require(avcodec_parameters_to_context(ctx,par)>=0,"codec parameters");
    ctx->hw_device_ctx=av_buffer_ref(device);ctx->get_format=choose;ctx->thread_count=1;
    require(avcodec_open2(ctx,codec,nullptr)>=0,"open decoder");
    auto *hardware=reinterpret_cast<AVHWDeviceContext*>(device->data);
    auto *va=reinterpret_cast<AVVAAPIDeviceContext*>(hardware->hwctx);
    VAImageFormat format{};format.fourcc=VA_FOURCC_NV12;format.byte_order=VA_LSB_FIRST;format.bits_per_pixel=12;
    VAImage image{};require(vaCreateImage(va->display,&format,1920,1080,&image)==VA_STATUS_SUCCESS,"target image");
    std::vector<unsigned char> linear(1920*1080*3/2);
    AVFrame *frame=av_frame_alloc();AVPacket *packet=av_packet_alloc();require(frame&&packet,"frame/packet");
    const char *mode=std::getenv("SHIELD_VIC_PROFILE_MODE");
    if(!mode)mode="copy";
    require(!std::strcmp(mode,"copy")||!std::strcmp(mode,"no-download")||!std::strcmp(mode,"copy2"),"profile mode");
    bool download=std::strcmp(mode,"no-download");
    require(download||!output,"no-download must not write raw output");
    int frames=0;double scale_seconds=0,copy_seconds=0,receive_seconds=0,sync_seconds=0,map_seconds=0,unmap_seconds=0,send_seconds=0,read_seconds=0;
    auto elapsed=[](auto t){return std::chrono::duration<double>(std::chrono::steady_clock::now()-t).count();};
    auto interval=std::chrono::steady_clock::now();
    auto receive=[&] {
        while(frames<limit) {
            auto stage=std::chrono::steady_clock::now();
            int ret=avcodec_receive_frame(ctx,frame);
            receive_seconds+=elapsed(stage);
            if(ret==AVERROR(EAGAIN)||ret==AVERROR_EOF)break;
            require(ret>=0&&frame->format==AV_PIX_FMT_VAAPI&&frame->width==3840&&frame->height==2160,"decoded frame");
            VASurfaceID surface=static_cast<VASurfaceID>(reinterpret_cast<uintptr_t>(frame->data[3]));
            stage=std::chrono::steady_clock::now();
            require(vaSyncSurface(va->display,surface)==VA_STATUS_SUCCESS,"sync decoded surface");
            sync_seconds+=elapsed(stage);
            auto start=std::chrono::steady_clock::now();
            require(vaGetImage(va->display,surface,0,0,3840,2160,image.image_id)==VA_STATUS_SUCCESS,"VIC half-scale");
            scale_seconds+=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
            if(download) {
            stage=std::chrono::steady_clock::now();
            void *mapping=nullptr;require(vaMapBuffer(va->display,image.buf,&mapping)==VA_STATUS_SUCCESS,"map image");
            map_seconds+=elapsed(stage);
            require(image.num_planes==2&&image.pitches[0]>=1920&&image.pitches[1]>=1920,"image planes");
            start=std::chrono::steady_clock::now();
            auto copy=[&](unsigned begin,unsigned end) {
                return shield_copy_nv12_rows(linear.data(),linear.size(),static_cast<unsigned char*>(mapping),
                    image.data_size,image.pitches,image.offsets,begin,end);
            };
            bool first=false,second=false;
            if(!std::strcmp(mode,"copy2")) {
                try {
                    std::thread worker([&]{second=copy(810,1620);});
                    first=copy(0,810);worker.join();
                } catch(const std::system_error&) { require(false,"copy worker creation"); }
                require(first&&second,"parallel copy bounds");
            } else require(copy(0,1620),"copy bounds");
            // The null-output benchmark must still perform the CPU download.
            asm volatile("" : : "r"(linear.data()), "r"(linear.size()) : "memory");
            copy_seconds+=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
            stage=std::chrono::steady_clock::now();
            require(vaUnmapBuffer(va->display,image.buf)==VA_STATUS_SUCCESS,"unmap image");
            if(output)require(std::fwrite(linear.data(),1,linear.size(),output)==linear.size(),"write output");
            unmap_seconds+=elapsed(stage);
            }
            ++frames;av_frame_unref(frame);
            if(frames%240==0) {
                auto now=std::chrono::steady_clock::now();
                double dt=std::chrono::duration<double>(now-interval).count();
                std::fprintf(stderr,"SUSTAINED_WINDOW frames=%d seconds=%.6f fps=%.3f\n",frames,dt,240/dt);
                interval=now;
            }
        }
    };
    auto start=std::chrono::steady_clock::now();
    while(frames<limit) {
        auto stage=std::chrono::steady_clock::now();
        int ret=av_read_frame(fmt,packet);read_seconds+=elapsed(stage);
        if(ret<0)break;
        if(packet->stream_index==stream){stage=std::chrono::steady_clock::now();require(avcodec_send_packet(ctx,packet)>=0,"send packet");send_seconds+=elapsed(stage);receive();}
        av_packet_unref(packet);
    }
    if(frames<limit){require(avcodec_send_packet(ctx,nullptr)>=0,"flush decoder");receive();}
    double seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
    require(frames==limit,"frame count");
    if(output)require(std::fclose(output)==0,"close output");
    require(vaDestroyImage(va->display,image.image_id)==VA_STATUS_SUCCESS,"destroy image");
    av_frame_free(&frame);av_packet_free(&packet);avcodec_free_context(&ctx);av_buffer_unref(&device);avformat_close_input(&fmt);
    std::printf("{\"frames\":%d,\"processing_seconds\":%.6f,\"fps\":%.3f,\"vic_seconds\":%.6f,\"copy_seconds\":%.6f,\"wall_seconds\":%.6f,\"receive_seconds\":%.6f,\"sync_seconds\":%.6f,\"map_seconds\":%.6f,\"unmap_seconds\":%.6f,\"send_seconds\":%.6f,\"read_seconds\":%.6f,\"download\":%s,\"profile_mode\":\"%s\",\"copy_workers\":%u}\n",frames,seconds,frames/seconds,scale_seconds,copy_seconds,std::chrono::duration<double>(std::chrono::steady_clock::now()-all).count(),receive_seconds,sync_seconds,map_seconds,unmap_seconds,send_seconds,read_seconds,download?"true":"false",mode,download?(!std::strcmp(mode,"copy2")?2u:1u):0u);
}
