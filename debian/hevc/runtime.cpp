// Stream-driven Tegra210 HEVC runtime. No embedded samples or test-only mock code.
#include "runtime.h"
#include "unpack.h"
#include "download.h"
#ifdef SHIELD_HEVC_VIC_MAIN10
#include "vic-byte-planes.h"
#endif
#include <algorithm>
#include <array>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <memory>
#include <vector>
#include <fcntl.h>
#include <unistd.h>
#include <sys/utsname.h>
#include "gem.h"
#include "engines/vic.h"
#include <drm_fourcc.h>
#include "decoder-vic-filter.h"
#include "engine_headers/host1x.h"
#include "uapi_headers/tegra_drm.h"
#include "nvdec_drv.h"
#include "decoder-tiled-download.h"
namespace {
constexpr unsigned APP=0x200,CONTROL=0x400,PICTURE=0x404,INPUT=0x408,
 INDEX=0x40c,COLOC=0x414,STATUS=0x424,LUMA=0x430,CHROMA=0x474,
 SCALING=0x580,TILES=0x584,FILTER=0x588,EXECUTE=0x300;
size_t align_size(size_t n,size_t a){return (n+a-1)&~(a-1);}
int clipped_delta(int current,int reference){return int(std::clamp(int64_t(current)-reference,int64_t(-128),int64_t(127)));}
struct Slot {std::unique_ptr<GemBuffer> buffer;int poc=0;bool valid=false;};
}
struct ShieldHevcRuntime {
 std::unique_ptr<DrmDevice> dev;
 uint64_t context=0;uint32_t syncpoint=0xffffffff;
 std::unique_ptr<GemBuffer> commands,config,status,scratch,aux,input,scaled,scaled_uv;
 std::unique_ptr<VicDevice> vic;
 std::array<Slot,17> slots;
 unsigned width=0,height=0,depth=0,maximum;
 uint64_t frames=0;
 const bool profile=std::getenv("SHIELD_HEVC_PROFILE") && !strcmp(std::getenv("SHIELD_HEVC_PROFILE"),"1");
 uint64_t setup_us=0,nvdec_us=0,vic_us=0,download_us=0,planar_us=0;
 using Clock=std::chrono::steady_clock;
 Clock::time_point timestamp()const{return profile?Clock::now():Clock::time_point{};}
 Clock::time_point split(Clock::time_point start,uint64_t &bucket){
  if(!profile)return {};auto now=Clock::now();bucket+=std::chrono::duration_cast<std::chrono::microseconds>(now-start).count();return now;
 }
 ShieldNv12Layout tiled{},linear_layout{};
 size_t filter_offset=0;
 std::vector<uint8_t> linear;
 std::unique_ptr<ShieldHevcDownload> downloader;
 explicit ShieldHevcRuntime(unsigned maximum):maximum(maximum){}
 ~ShieldHevcRuntime(){
  downloader.reset(); // Join CPU worker before surface/context destruction.
  if(profile&&frames)fprintf(stderr,"Shield HEVC profile: {\"frames\":%llu,\"setup_us\":%llu,\"nvdec_us\":%llu,\"vic_us\":%llu,\"download_us\":%llu,\"planar_us\":%llu}\n",
   (unsigned long long)frames,(unsigned long long)setup_us,(unsigned long long)nvdec_us,(unsigned long long)vic_us,(unsigned long long)download_us,(unsigned long long)planar_us);
  // Every accepted job is synchronous; a fault latches and prohibits reuse.
  if(dev){if(syncpoint!=0xffffffff)dev->free_syncpoint(syncpoint);if(context)dev->close_channel(context);}
 }
 int allocate(std::unique_ptr<GemBuffer>&target,size_t bytes){
  auto next=std::make_unique<GemBuffer>(*dev);int error=next->allocate(bytes);
  if(error)return error;void *memory=next->map();if(!memory)return -ENOMEM;
  std::memset(memory,0,bytes);target=std::move(next);return 0;
 }
 int open(unsigned w,unsigned h,unsigned bits){
  if(dev)return (w==width&&h==height&&bits==depth)?0:-EOPNOTSUPP;
  struct utsname kernel{};if(uname(&kernel)||strcmp(kernel.release,"7.3.3-shield-vic-test"))return -EOPNOTSUPP;
  FILE *soc=fopen("/sys/devices/soc0/soc_id","r");char id[16]{};
  if(!soc)return -ENODEV;fread(id,1,sizeof(id)-1,soc);fclose(soc);if(strcmp(id,"33\n"))return -ENODEV;
  int fd=::open("/dev/dri/renderD128",O_RDWR|O_CLOEXEC);if(fd<0)return -errno;
  dev=std::make_unique<DrmDevice>(fd);close(fd);
  if(!dev->isNewApi())return -EOPNOTSUPP;
  int error=dev->open_channel(HOST1X_CLASS_NVDEC,&context);if(error)return error;
  if((error=dev->allocate_syncpoint(context,&syncpoint)))return error;
  width=w;height=h;depth=bits;
  const unsigned byte_width=w*(bits==10?2:1);
  if(!shield_decoder_tiled_surface_layout(byte_width,h,5,tiled)||!shield_nv12_layout(byte_width,h,linear_layout))return -EINVAL;
  const size_t aw=align_size(w,64),ah=align_size(h,64);
  filter_offset=align_size(aw*ah*17/16,256);
  const size_t scratch_size=align_size(filter_offset+4380*ah,4096);
  if(scratch_size>32*1024*1024)return -E2BIG;
  for(auto item:std::array<std::pair<std::unique_ptr<GemBuffer>*,size_t>,5>{{
   {&commands,4096},{&config,4096},{&status,4096},{&scratch,scratch_size},{&aux,4096}}})
   if((error=allocate(*item.first,item.second)))return error;
  // Four retained references plus current: the lowest free index is <=4,
  // so the reusable pool allocates at most five surfaces. The layout count
  // above enforces the existing128MiB pool budget even for4K P010.
  // No tiles: dimensions are in CTUs, populated for each picture below.

  fprintf(stderr,"Shield HEVC NVDEC active: %ux%u Main%u, bounded DRM runtime\n",w,h,bits);
  return 0;
 }
 int decode(const ShieldHevcFrame &f,const uint8_t *nal,size_t bytes,uint8_t *const planes[3],const int strides[3]){
  if(shield_gpu_state().faulted())return -EIO;
  if(f.abi!=SHIELD_HEVC_RUNTIME_ABI||f.width<144||f.height<144||f.width>3840||f.height>2160||
     ((f.width|f.height)&7)||(f.bit_depth!=8&&f.bit_depth!=10)||
     f.num_kept>4||f.num_refs>f.num_kept||f.num_before>f.num_refs||(maximum&&frames>=maximum)||f.scale1080>SHIELD_HEVC_SCALE_P010_HALF||!nal||bytes<3||bytes>4*1024*1024-4)return -EOPNOTSUPP;
  const unsigned kind=(nal[0]>>1)&63;
  if((nal[0]&0x81)||(nal[1]>>3)||!(nal[1]&7)||
     !(kind<=9||(kind>=16&&kind<=21))||bool(f.idr)!=(kind==19||kind==20)||!(nal[2]&0x80))return -EOPNOTSUPP;
  const unsigned sample_bytes=f.bit_depth==10?2:1;
  const bool half_p010 = f.scale1080 == SHIELD_HEVC_SCALE_P010_HALF;
  const bool vic_scale = f.scale1080 == SHIELD_HEVC_SCALE_VIC_SDR;
  const char *pq_scaler=std::getenv("SHIELD_HEVC_PQ_VIC_TEST");
  const bool vic_pq=half_p010 && pq_scaler && !strcmp(pq_scaler,"1");
  if (half_p010 && (f.width != 3840 || f.height != 2160 || f.bit_depth != 10))
   return -EOPNOTSUPP;
  if((vic_scale||vic_pq) && (f.width!=3840||f.height!=2160||
      !shield_vic_bilinear_enabled(3840,2160,1920,1080)))return -EOPNOTSUPP;
 #ifndef SHIELD_HEVC_VIC_MAIN10
  if(vic_pq || (vic_scale && f.bit_depth==10))return -EOPNOTSUPP;
 #endif
  for(unsigned plane=0;plane<3;++plane)
   if(!planes[plane]||strides[plane]<int(((plane?f.width/2:f.width)*sample_bytes) >> half_p010))return -EINVAL;
  nvdec_hevc_pic_s picture{};static_assert(sizeof(picture)==276);
  memcpy(&picture,f.picture,sizeof(picture));
  if(picture.pic_width_in_luma_samples!=f.width||picture.pic_height_in_luma_samples!=f.height||
     picture.bit_depth_luma!=f.bit_depth||picture.bit_depth_chroma!=f.bit_depth||
     picture.chroma_format_idc!=1||picture.enable_encryption||picture.ssm_en||
     picture.tiles_enabled_flag||picture.pcm_enabled_flag||
     picture.tileformat||picture.gob_height||picture.disp_output_mode!=(f.bit_depth==10?1:0)||
     picture.IDR_picture_flag!=f.idr||picture.num_ref_frames!=f.num_refs||
     picture.log2_max_luma_coding_block_size<4||picture.log2_max_luma_coding_block_size>6)return -EOPNOTSUPP;
  auto stage_start=timestamp();
  int error=open(f.width,f.height,f.bit_depth);if(error)return error;
  const unsigned firmware_stride=tiled.pitch/sample_bytes;
  const size_t aw=align_size(width,64),ah=align_size(height,64);
  if(picture.framestride[0]!=firmware_stride||picture.framestride[1]!=firmware_stride||
     picture.colMvBuffersize!=aw*ah/16/256||picture.HevcSaoBufferOffset!=480*ah/256||
     picture.HevcBsdCtrlOffset!=4320*ah/256||picture.stream_len!=bytes+4)return -EINVAL;
  if(f.idr){if(f.num_kept)return -EINVAL;for(auto &slot:slots)slot.valid=false;}
  std::array<int,4> reference{};std::array<bool,17> kept{};
  for(unsigned r=0;r<f.num_kept;++r){
   int found=-1;
   for(unsigned i=0;i<slots.size();++i)if(slots[i].valid&&slots[i].poc==f.keep_poc[r])found=int(i);
   if(found<0)return -ENOENT;if(kept[found])return -EINVAL;kept[found]=true;
  }
  for(unsigned r=0;r<f.num_refs;++r){
   reference[r]=-1;
   for(unsigned i=0;i<slots.size();++i)if(kept[i]&&slots[i].poc==f.ref_poc[r])reference[r]=int(i);
   if(reference[r]<0)return -ENOENT;
   for(unsigned before=0;before<r;++before)if(reference[before]==reference[r])return -EINVAL;
  }
  int current=-1;for(unsigned i=0;i<slots.size();++i)if(!kept[i]){current=int(i);break;}
  if(current<0)return -ENOSPC;
  if(!slots[current].buffer&&(error=allocate(slots[current].buffer,tiled.bytes)))return error;
  int fallback=current;for(unsigned i=0;i<slots.size();++i)if(kept[i]){fallback=int(i);break;}
  const int fallback_delta=f.num_kept?clipped_delta(f.poc,slots[fallback].poc):0;
  picture.curr_pic_idx=current;picture.longtermflag=0;
  for(unsigned i=0;i<16;++i){picture.RefDiffPicOrderCnts[i]=i==unsigned(current)?0:fallback_delta;picture.initreflistidxl0[i]=f.num_refs?reference[i%f.num_refs]:0;
   unsigned after=f.num_refs-f.num_before,j=f.num_refs?i%f.num_refs:0;
   picture.initreflistidxl1[i]=f.num_refs?reference[j<after?f.num_before+j:j-after]:0;}
  for(unsigned i=0;i<16;++i)if(kept[i])picture.RefDiffPicOrderCnts[i]=clipped_delta(f.poc,slots[i].poc);
  if(!input||input->size()<bytes+20){if((error=allocate(input,align_size(bytes+20,4096))))return error;}
  auto *stream=static_cast<uint8_t*>(input->map());memset(stream,0,input->size());stream[3]=1;memcpy(stream+4,nal,bytes);
  memcpy(config->map(),&picture,sizeof(picture));memset(status->map(),0,status->size());
  auto *tile=static_cast<uint16_t*>(aux->map());
  constexpr unsigned scaling_offset = 0x900;
  static_assert(sizeof(f.scaling_lists) == GIP_ASIC_SCALING_LIST_SIZE);
  static_assert(scaling_offset + GIP_ASIC_SCALING_LIST_SIZE <= 4096);
  if (picture.scalingListEnable)
   memcpy(reinterpret_cast<uint8_t*>(tile) + scaling_offset, &f.scaling_lists,
          sizeof(f.scaling_lists));
  const unsigned ctu=1u<<picture.log2_max_luma_coding_block_size;
  tile[0]=(width+ctu-1)/ctu;tile[1]=(height+ctu-1)/ctu;
  auto *words=static_cast<uint32_t*>(commands->map());unsigned count=0;
  std::vector<drm_tegra_submit_buf> relocations;relocations.reserve(41);
  auto method=[&](unsigned name,uint32_t value){if(count+3>1000)return false;words[count++]=host1x_opcode_incr(0x10,2);words[count++]=name>>2;words[count++]=value;return true;};
  auto bind=[&](unsigned name,GemBuffer &buffer,unsigned offset,bool write){
   if(offset%256||offset>=buffer.size()||!method(name,0xdeadbeef))return -EINVAL;
   int result=buffer.channelMap(context,write);if(result)return result;
   drm_tegra_submit_buf relocation{};relocation.mapping=buffer.mappingId(context);
   relocation.reloc.target_offset=offset;relocation.reloc.gather_offset_words=count-1;relocation.reloc.shift=8;
   relocations.push_back(relocation);return 0;
  };
  if(!method(APP,7)||!method(CONTROL,0x57))return -E2BIG;
  if((error=bind(PICTURE,*config,0,false))||(error=bind(INPUT,*input,0,false)))return error;
  for(unsigned i=0;i<17;++i){GemBuffer *surface=slots[i==unsigned(current)?current:kept[i]?int(i):fallback].buffer.get();if(!surface)return -EINVAL;
   if((error=bind(LUMA+4*i,*surface,0,true))||(error=bind(CHROMA+4*i,*surface,tiled.chroma_offset,true)))return error;}
  if((error=bind(SCALING,*aux,scaling_offset,false))||(error=bind(TILES,*aux,0,false))||
     (error=bind(FILTER,*scratch,filter_offset,true))||(error=bind(COLOC,*scratch,0,true))||
     (error=bind(STATUS,*status,0,true)))return error;
  if(!method(INDEX,frames)||!method(EXECUTE,0x100))return -E2BIG;
  words[count++]=host1x_opcode_nonincr(0,1);words[count++]=syncpoint|(1u<<8);
  drm_tegra_submit_cmd gather{};gather.type=DRM_TEGRA_SUBMIT_CMD_GATHER_UPTR;gather.gather_uptr.words=count;
  drm_tegra_channel_submit submit{};submit.context=context;submit.num_bufs=relocations.size();submit.num_cmds=1;submit.gather_data_words=count;
  submit.bufs_ptr=reinterpret_cast<uintptr_t>(relocations.data());submit.cmds_ptr=reinterpret_cast<uintptr_t>(&gather);submit.gather_data_ptr=reinterpret_cast<uintptr_t>(words);submit.syncpt.id=syncpoint;submit.syncpt.increments=1;
  stage_start=split(stage_start,setup_us);
  if(dev->ioctl(DRM_IOCTL_TEGRA_CHANNEL_SUBMIT,&submit))return -EIO;
  if(dev->waitSyncpoint(syncpoint,submit.syncpt.value))return -EIO;
  stage_start=split(stage_start,nvdec_us);
  nvdec_status_s snapshot{};auto *source=static_cast<volatile uint32_t*>(status->map());uint32_t copied[sizeof(snapshot)/4]{};
  for(unsigned i=0;i<sizeof(snapshot)/4;++i)copied[i]=source[i];memcpy(&snapshot,copied,sizeof(snapshot));
  if(!snapshot.cycle_count||snapshot.mbs_in_error||snapshot.error_status||snapshot.slice_header_error_code){
   fprintf(stderr,"Shield HEVC decode failed: errors=%u status=%08x slice=%08x cycles=%u\n",snapshot.mbs_in_error,snapshot.error_status,snapshot.slice_header_error_code,snapshot.cycle_count);
   shield_stop_gpu(ShieldGpuFailure::DecodeStatus);return -EIO;
  }
  stage_start=split(stage_start,setup_us);
  const char *workers=std::getenv("SHIELD_HEVC_DOWNLOAD_WORKERS");
  const bool parallel_download=depth==10 && workers && !strcmp(workers,"2");
  if (half_p010 && !vic_pq) {
   const auto *surface=static_cast<const uint8_t*>(slots[current].buffer->map());
   if (parallel_download && !downloader)downloader=std::make_unique<ShieldHevcDownload>();
   const bool converted=parallel_download ?
     downloader->run_half(surface,tiled.bytes,width,height,tiled.pitch,planes,strides) :
     shield_hevc_half_p010(surface,tiled.bytes,width,height,tiled.pitch,planes,strides);
   if (!converted)
    return -EIO;
   stage_start=split(stage_start,download_us);
  } else {
   const uint8_t *mapped=nullptr,*chroma_view=nullptr;ShieldNv12Layout download_layout=linear_layout;
   unsigned out_width=width,out_height=height;
   if((vic_scale||vic_pq) && depth==10){
#ifdef SHIELD_HEVC_VIC_MAIN10
    ShieldVicBytePlan y_plan,uv_plan;
    if(!shield_vic_byte_plan(width,height,false,true,y_plan,vic_pq)||!shield_vic_byte_plan(width,height,true,true,uv_plan,vic_pq))return -EINVAL;
    if((!scaled||scaled->size()<y_plan.output.bytes)&&(error=allocate(scaled,y_plan.output.bytes)))return error;
    if((!scaled_uv||scaled_uv->size()<uv_plan.output.bytes)&&(error=allocate(scaled_uv,uv_plan.output.bytes)))return error;
    if(!vic){vic=std::make_unique<VicDevice>(*dev);if((error=vic->open()))return error;}
    VicOp y_op,uv_op;shield_vic_byte_op(y_op,*slots[current].buffer,*scaled,y_plan,false,vic_pq);shield_vic_byte_op(uv_op,*slots[current].buffer,*scaled_uv,uv_plan,true,vic_pq);
    if((error=vic->run(y_op))||(error=vic->run(uv_op)))return error;
    mapped=static_cast<const uint8_t*>(scaled->map());chroma_view=static_cast<const uint8_t*>(scaled_uv->map());
    download_layout=y_plan.output;out_width=1920;out_height=1080;
    if(!chroma_view)return -EIO;
    stage_start=split(stage_start,vic_us);
#endif
   }else if(vic_scale){
    if(!scaled && (error=allocate(scaled,3342336)))return error;
    if(!vic){vic=std::make_unique<VicDevice>(*dev);if((error=vic->open()))return error;}
    VicOp operation;VicOp::Surface source,destination;
    source.bo=slots[current].buffer.get();source.width=width;source.height=height;source.pitch=tiled.pitch;
    source.fourcc=DRM_FORMAT_NV12;source.format=DRM_FORMAT_MOD_NVIDIA_16BX2_BLOCK_TWO_GOB;
    destination.bo=scaled.get();destination.width=1920;destination.height=1080;destination.pitch=2048;
    destination.fourcc=DRM_FORMAT_NV12;destination.format=DRM_FORMAT_MOD_LINEAR;
    operation.setSurface(0,source);operation.setOutput(destination);
    if((error=vic->run(operation)))return error;
    if(!shield_nv12_layout(1920,1080,download_layout))return -EINVAL;
    mapped=static_cast<const uint8_t*>(scaled->map());out_width=1920;out_height=1080;
    stage_start=split(stage_start,vic_us);
   }else{
    linear.resize(linear_layout.bytes);
    if(parallel_download){
     if(!downloader)downloader=std::make_unique<ShieldHevcDownload>();
     if(!downloader->run(linear.data(),linear.size(),slots[current].buffer->map(),tiled.bytes,width*sample_bytes,height,tiled.pitch))return -EIO;
    }else if(!shield_download_tiled_nv12(linear.data(),linear.size(),slots[current].buffer->map(),tiled.bytes,width*sample_bytes,height,tiled.pitch))return -EIO;
    mapped=linear.data();
    stage_start=split(stage_start,download_us);
   }
   if(!mapped)return -EIO;
   const uint8_t *chroma=chroma_view?chroma_view:mapped+download_layout.chroma_offset;
   if(vic_pq){
    const size_t luma_size=size_t(download_layout.pitch)*out_height;
    const size_t chroma_size=luma_size/2;
    linear.resize(luma_size+chroma_size);
    if(parallel_download){
     if(!downloader)downloader=std::make_unique<ShieldHevcDownload>();
     if(!downloader->copy_planes(linear.data(),mapped,luma_size,chroma,chroma_size))return -EIO;
    }else{
     memcpy(linear.data(),mapped,luma_size);
     memcpy(linear.data()+luma_size,chroma,chroma_size);
    }
    mapped=linear.data();chroma=mapped+luma_size;
    stage_start=split(stage_start,download_us);
   }else if(vic_scale){
    // GEM mappings are write-combined: byte-wise UV reads serialize expensive
    // device-memory accesses. Fetch the plane contiguously once, then split
    // interleaved U/V from ordinary cached memory. Reuse one bounded buffer.
    linear.resize(size_t(download_layout.pitch)*(out_height/2));
    memcpy(linear.data(),chroma,linear.size());chroma=linear.data();
    stage_start=split(stage_start,download_us);
   }
   if(!shield_hevc_unpack(mapped,chroma,download_layout.pitch,out_width,out_height,vic_scale?8:depth,planes,strides,vic_pq))return -EINVAL;
   stage_start=split(stage_start,planar_us);
  }
  for(unsigned i=0;i<slots.size();++i)slots[i].valid=kept[i];slots[current].valid=true;slots[current].poc=f.poc;++frames;
  return 0;
 }
};
extern "C" ShieldHevcRuntime *shield_hevc_create(unsigned maximum){
 if(maximum>2147483647u)return nullptr;
 try{return new ShieldHevcRuntime(maximum);}catch(...){return nullptr;}
}
extern "C" void shield_hevc_destroy(ShieldHevcRuntime *runtime){delete runtime;}
extern "C" int shield_hevc_decode(ShieldHevcRuntime *runtime,const ShieldHevcFrame *frame,
 const uint8_t *nal,size_t bytes,uint8_t *const planes[3],const int strides[3]){
 if(!runtime||!frame||!planes||!strides)return -EINVAL;
 try{return runtime->decode(*frame,nal,bytes,planes,strides);}
 catch(const std::bad_alloc&){return -ENOMEM;}catch(...){return -EIO;}
}
