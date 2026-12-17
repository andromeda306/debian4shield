// Diagnostic only: decode on NVDEC, scale into a smaller VAImage, then download.
// Requires the separately guarded half-scale driver; no production VPP claim.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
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
    int limit=std::atoi(argv[2]);require(limit>0&&limit<=48,"frame budget");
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
    int frames=0;double scale_seconds=0,copy_seconds=0;
    auto receive=[&] {
        while(frames<limit) {
            int ret=avcodec_receive_frame(ctx,frame);
            if(ret==AVERROR(EAGAIN)||ret==AVERROR_EOF)break;
            require(ret>=0&&frame->format==AV_PIX_FMT_VAAPI&&frame->width==3840&&frame->height==2160,"decoded frame");
            VASurfaceID surface=static_cast<VASurfaceID>(reinterpret_cast<uintptr_t>(frame->data[3]));
            require(vaSyncSurface(va->display,surface)==VA_STATUS_SUCCESS,"sync decoded surface");
            auto start=std::chrono::steady_clock::now();
            require(vaGetImage(va->display,surface,0,0,3840,2160,image.image_id)==VA_STATUS_SUCCESS,"VIC half-scale");
            scale_seconds+=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
            void *mapping=nullptr;require(vaMapBuffer(va->display,image.buf,&mapping)==VA_STATUS_SUCCESS,"map image");
            require(image.num_planes==2&&image.pitches[0]>=1920&&image.pitches[1]>=1920,"image planes");
            start=std::chrono::steady_clock::now();
            for(unsigned p=0;p<2;++p) {
                unsigned rows=p?540:1080;size_t offset=p?1920*1080:0;
                require(size_t(image.offsets[p])+size_t(rows-1)*image.pitches[p]+1920<=image.data_size,"plane bounds");
                for(unsigned y=0;y<rows;++y)
                    std::memcpy(linear.data()+offset+y*1920,static_cast<unsigned char*>(mapping)+image.offsets[p]+size_t(y)*image.pitches[p],1920);
            }
            // The null-output benchmark must still perform the CPU download.
            asm volatile("" : : "r"(linear.data()), "r"(linear.size()) : "memory");
            copy_seconds+=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
            require(vaUnmapBuffer(va->display,image.buf)==VA_STATUS_SUCCESS,"unmap image");
            if(output)require(std::fwrite(linear.data(),1,linear.size(),output)==linear.size(),"write output");
            ++frames;av_frame_unref(frame);
        }
    };
    auto start=std::chrono::steady_clock::now();
    while(frames<limit&&av_read_frame(fmt,packet)>=0) {
        if(packet->stream_index==stream){require(avcodec_send_packet(ctx,packet)>=0,"send packet");receive();}
        av_packet_unref(packet);
    }
    if(frames<limit){require(avcodec_send_packet(ctx,nullptr)>=0,"flush decoder");receive();}
    double seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
    require(frames==limit,"frame count");
    if(output)require(std::fclose(output)==0,"close output");
    require(vaDestroyImage(va->display,image.image_id)==VA_STATUS_SUCCESS,"destroy image");
    av_frame_free(&frame);av_packet_free(&packet);avcodec_free_context(&ctx);av_buffer_unref(&device);avformat_close_input(&fmt);
    std::printf("{\"frames\":%d,\"processing_seconds\":%.6f,\"fps\":%.3f,\"vic_seconds\":%.6f,\"copy_seconds\":%.6f,\"wall_seconds\":%.6f}\n",frames,seconds,frames/seconds,scale_seconds,copy_seconds,std::chrono::duration<double>(std::chrono::steady_clock::now()-all).count());
}
