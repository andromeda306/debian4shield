// Executes the actual candidate command builder against allocation-only data objects.
// No ioctl, open, mmap, GEM allocation or submission reaches the host kernel.
#include <cassert>
#include <cerrno>
#include <cstdlib>
#include <cstring>
#include <cstdio>
#include <map>
#include <array>
#include <memory>
#include <vector>
#define private public
#include "engines/nvdec.h"
#undef private
#include "uapi_headers/tegra_drm.h"
#include "hevc-known-inputs.h"
#ifdef SHIELD_HEVC_MAIN10_MOCK
static const unsigned pixel_bytes=2;
#else
static const unsigned pixel_bytes=1;
#endif
#ifdef SHIELD_HEVC_4K_MOCK
static const unsigned width=3840,height=2160,pitch=3840,surface_bytes=12472320;
static const unsigned luma_bytes=8294400,chroma_bytes=4177920;
static const unsigned coloc_bytes=8878080,filter_bytes=9530880,tile_width=120,tile_height=68;
#else
static const unsigned width=192,height=192,pitch=256*pixel_bytes,surface_bytes=73728*pixel_bytes;
static const unsigned luma_bytes=49152*pixel_bytes,chroma_bytes=24576*pixel_bytes;
static const unsigned coloc_bytes=39168,filter_bytes=840960,tile_width=6,tile_height=6;
#endif
static std::map<unsigned,GemBuffer*> buffers;
static GemBuffer *expected_outputs[3]{};
#ifdef SHIELD_HEVC_IP_MOCK
static const unsigned char *picture_data(unsigned i){return hevc_picture_for(i);}
static const unsigned char *slice_data(unsigned i){return hevc_slice_for(i);}
static unsigned slice_size(unsigned i){return hevc_slice_size(i);}
#else
static const unsigned char *picture_data(unsigned){return hevc_picture;}
static const unsigned char *slice_data(unsigned){return hevc_slice;}
static unsigned slice_size(unsigned){return sizeof(hevc_slice);}
#endif
#ifdef SHIELD_HEVC_SEQUENCE_MOCK
static unsigned current_slot(unsigned frame){return hevc_slot_for(frame);}
static unsigned reference_mask(unsigned frame){return hevc_mask_for(frame);}
static unsigned scratch_slot(unsigned frame){return hevc_scratch_for(frame);}
static const unsigned frame_count=8;
#else
static unsigned current_slot(unsigned frame){return frame;}
static unsigned reference_mask(unsigned frame){return frame?1:0;}
static unsigned scratch_slot(unsigned){return 0;}
static const unsigned frame_count=2;
#endif
static unsigned next_handle=1,submissions=0,fault_case=0;
ShieldGpuFaultState &shield_gpu_state() noexcept {static ShieldGpuFaultState s;return s;}
void shield_stop_gpu(ShieldGpuFailure reason) noexcept {shield_gpu_state().latch(reason);}
DrmDevice::DrmDevice(int fd):_fd(fd),_new_api(true){}
DrmDevice::~DrmDevice(){}
int DrmDevice::open_channel(uint32_t,uint64_t*){return -ENOSYS;}
int DrmDevice::close_channel(uint64_t){return 0;}
int DrmDevice::allocate_syncpoint(uint64_t,uint32_t*){return -ENOSYS;}
void DrmDevice::free_syncpoint(uint32_t){}
int DrmDevice::waitSyncpoint(uint32_t,uint32_t){return 0;}
GemBuffer::GemBuffer(DrmDevice &dev):_dev(dev),_valid(false),_handle(0),_size(0),_map(nullptr){}
GemBuffer::~GemBuffer(){buffers.erase(_handle);free(_map);}
int GemBuffer::allocate(size_t size){assert(!_valid&&size&&size<=32*1024*1024);_size=size;_map=calloc(1,size);assert(_map);_handle=next_handle++;_valid=true;buffers[_handle]=this;return 0;}
void *GemBuffer::map(){return _map;}
int GemBuffer::channelMap(uint32_t context,bool){_mapping_ids[context]=_handle;return 0;}
int GemBuffer::openByName(uint32_t){return -ENOSYS;}
int32_t GemBuffer::exportFd(bool){return -ENOSYS;}
int DrmDevice::ioctl(int request,void *pointer){
 assert(uint32_t(request)==uint32_t(DRM_IOCTL_TEGRA_CHANNEL_SUBMIT));
 auto &s=*static_cast<drm_tegra_channel_submit*>(pointer);++submissions;
 assert(s.num_cmds==1&&s.num_bufs==41&&s.gather_data_words==137);
 auto *words=reinterpret_cast<uint32_t*>(s.gather_data_ptr);
 auto *relocs=reinterpret_cast<drm_tegra_submit_buf*>(s.bufs_ptr);
 std::map<unsigned,const drm_tegra_submit_buf*> byword;
 for(unsigned i=0;i<s.num_bufs;++i){auto &r=relocs[i];assert(r.reloc.shift==8&&r.reloc.target_offset%256==0);assert(r.reloc.gather_offset_words<s.gather_data_words);assert(buffers.count(r.mapping));assert(r.reloc.target_offset<buffers[r.mapping]->size());assert(!byword.count(r.reloc.gather_offset_words));byword[r.reloc.gather_offset_words]=&r;}
 std::map<unsigned,unsigned> methods;
 for(unsigned i=0;i<135;i+=3){assert(words[i]==0x10100002);unsigned method=words[i+1]*4;assert(!methods.count(method));methods[method]=words[i+2];
  auto it=byword.find(i+2);
  if(it==byword.end())continue;
  auto &r=*it->second;auto *buffer=buffers[r.mapping];auto offset=r.reloc.target_offset;
  unsigned extent=0;
  if(method==0x404){extent=276;assert(!memcmp(buffer->map(),picture_data(submissions-1),276));}
  else if(method==0x408){extent=slice_size(submissions-1);assert(!memcmp(buffer->map(),slice_data(submissions-1),extent));}
  else if(method>=0x430&&method<0x474){extent=luma_bytes;assert(offset==0);
#ifdef SHIELD_HEVC_IP_MOCK
   unsigned slot=(method-0x430)/4;unsigned frame=submissions-1;unsigned wanted=slot==current_slot(frame)?current_slot(frame):((slot<3&&(reference_mask(frame)&(1u<<slot)))?slot:scratch_slot(frame));assert(buffer==expected_outputs[wanted]);
#endif
  }
  else if(method>=0x474&&method<0x4b8){extent=chroma_bytes;assert(offset==luma_bytes);
#ifdef SHIELD_HEVC_IP_MOCK
   unsigned slot=(method-0x474)/4;unsigned frame=submissions-1;unsigned wanted=slot==current_slot(frame)?current_slot(frame):((slot<3&&(reference_mask(frame)&(1u<<slot)))?slot:scratch_slot(frame));assert(buffer==expected_outputs[wanted]);
#endif
  }
  else if(method==0x580){extent=1024;assert(offset==2304);}
  else if(method==0x584){extent=2304;assert(offset==0);auto *tile=static_cast<uint16_t*>(buffer->map());assert(tile[0]==tile_width&&tile[1]==tile_height);}
  else if(method==0x588){extent=filter_bytes;assert(offset==coloc_bytes);}
  else if(method==0x414){extent=coloc_bytes;assert(offset==0);
#ifdef SHIELD_HEVC_IP_MOCK
   auto *mv=static_cast<unsigned char*>(buffer->map());if(submissions>1)assert(mv[0]==0x5a);mv[0]=0x5a;
#endif
  }
  else if(method==0x424){extent=56;auto *status=static_cast<uint32_t*>(buffer->map());status[0]=0;status[2]=5622;if(fault_case==1)status[1]=1;if(fault_case==2)status[3]=1;if(fault_case==3)status[13]=1;if(fault_case==4)status[2]=0;}
  else assert(false);
  assert(offset+extent<=buffer->size());
 }
 assert(methods[0x200]==7&&methods[0x400]==0x57&&methods[0x300]==0x100);
 assert(!methods.count(0x410));assert(words[135]==0x20000001);
 s.syncpt.value=1;return 0;
}
#ifdef SHIELD_HEVC_IP_MOCK
int main(int argc,char **argv){
 if(argc==2)fault_case=std::strtoul(argv[1],nullptr,10);assert(fault_case<=4);
 setenv("SHIELD_HEVC_FIRST_IP_TEST","1",1);
 DrmDevice dev(0);NvdecDevice decoder(dev);decoder._context=1;decoder._syncpt=1;decoder._is210=true;
 assert(!decoder._cmd_bo.allocate(4096));assert(!decoder._config_bo.allocate(4096));assert(!decoder._status_bo.allocate(4096));
 GemBuffer first(dev),second(dev),third(dev),input(dev);expected_outputs[0]=&first;expected_outputs[1]=&second;expected_outputs[2]=&third;
 assert(!first.allocate(73728));assert(!second.allocate(73728));assert(!third.allocate(73728));assert(!input.allocate((slice_size(0)+4095)&~4095u));NvdecOp op;
 for(unsigned frame=0;frame<frame_count;++frame){
  memset(input.map(),0,8192);memcpy(input.map(),slice_data(frame),slice_size(frame));
  op.setCodec(NvdecCodec::HEVC);memcpy(op.hevcConfig().data(),picture_data(frame),276);
  NvdecOp::Surface surf;surf.bo=expected_outputs[current_slot(frame)];surf.width=width;surf.height=height;surf.pitch=pitch;
  op.setOutput(surf);op.setSliceData(&input);op.setSliceDataLength(slice_size(frame));op.setNumSlices(1);
  int result=decoder.run(op);assert((fault_case?result<0:result==0)&&submissions==frame+1);
  if(fault_case)break;
 }
 unsigned submitted=submissions;assert(submitted==(fault_case?1u:frame_count));
 assert(decoder.run(op)<0&&submissions==submitted);
 puts("PASS_MOCK_FIRST_IP_ONLY reference_bindings=valid coloc_persisted=1 extra_job_refused=1");
}
#else
int main(int argc,char **argv){
 if(argc==2)fault_case=std::strtoul(argv[1],nullptr,10);assert(fault_case<=4);
 #ifdef SHIELD_HEVC_4K_MOCK
 setenv("SHIELD_HEVC_4K_IDR_TEST","1",1);
#elif defined(SHIELD_HEVC_MAIN10_MOCK)
 setenv("SHIELD_HEVC_MAIN10_IDR_TEST","1",1);
#else
 setenv("SHIELD_HEVC_ONE_IDR_TEST","1",1);
#endif
 DrmDevice dev(0);NvdecDevice decoder(dev);
 decoder._context=1;decoder._syncpt=1;decoder._is210=true;
 assert(!decoder._cmd_bo.allocate(4096));assert(!decoder._config_bo.allocate(4096));assert(!decoder._status_bo.allocate(4096));
 GemBuffer output(dev),input(dev);assert(!output.allocate(surface_bytes));assert(!input.allocate((slice_size(0)+4095)&~4095u));
 memcpy(input.map(),hevc_slice,sizeof(hevc_slice));NvdecOp op;op.setCodec(NvdecCodec::HEVC);memcpy(op.hevcConfig().data(),hevc_picture,276);
 NvdecOp::Surface surf;surf.bo=&output;surf.width=width;surf.height=height;surf.pitch=pitch;op.setOutput(surf);op.setSliceData(&input);op.setSliceDataLength(slice_size(0));op.setNumSlices(1);
 int result=decoder.run(op);assert((fault_case ? result<0 : result==0)&&submissions==1);
 assert(decoder.run(op)<0&&submissions==1);
 printf("PASS_MOCK_COMMAND_ONLY submissions=1 relocations=41 words=137 repeated_job_refused=1\n");
}

#endif
