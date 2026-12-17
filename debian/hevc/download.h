#ifndef SHIELD_HEVC_DOWNLOAD_H
#define SHIELD_HEVC_DOWNLOAD_H
#include "decoder-tiled-download.h"
#include "p010-half.h"
#include <array>
#include <condition_variable>
#include <mutex>
#include <thread>
// One persistent CPU worker plus the caller. No GPU work is queued here: both
// partitions read only after NVDEC's completed fence and return before reuse.
class ShieldHevcDownload {
 struct Copy {uint8_t *dst;const uint8_t *src;size_t bytes;};
 struct Job {
  void *dst;size_t dst_bytes;const void *src;size_t src_bytes;unsigned width,height,pitch;
  uint8_t *const *planes=nullptr;const int *strides=nullptr;
  std::array<Copy,2> copies{};
  Copy suffix{};
  bool convert(unsigned partition) const {
   if(copies[partition].bytes){
    const auto &copy=copies[partition];
    std::memcpy(copy.dst,copy.src,copy.bytes);
    if(partition==1 && suffix.bytes)std::memcpy(suffix.dst,suffix.src,suffix.bytes);
    return true;
   }
   if(planes)return shield_hevc_half_p010(static_cast<const uint8_t*>(src),src_bytes,
                                        width,height,pitch,planes,strides,partition,2);
   return shield_download_tiled_nv12(dst,dst_bytes,src,src_bytes,width,height,pitch,partition,2);
  }
 };
 std::mutex mutex;
 std::condition_variable ready,finished;
 Job job{};
 bool stopping=false,pending=false,done=true,result=false;
 std::thread worker;
 void loop(){
  std::unique_lock<std::mutex> lock(mutex);
  for(;;){
   ready.wait(lock,[&]{return stopping||pending;});if(stopping)return;
   Job copy=job;pending=false;lock.unlock();
   bool success=copy.convert(1);
   lock.lock();result=success;done=true;finished.notify_one();
  }
 }
 bool run_job(const Job &request){
  {std::lock_guard<std::mutex> lock(mutex);if(!done||pending||stopping)return false;job=request;done=false;pending=true;}
  ready.notify_one();
  bool caller=request.convert(0);
  std::unique_lock<std::mutex> lock(mutex);finished.wait(lock,[&]{return done;});return caller&&result;
 }
public:
 ShieldHevcDownload():worker([this]{loop();}){}
 ShieldHevcDownload(const ShieldHevcDownload&)=delete;
 ShieldHevcDownload&operator=(const ShieldHevcDownload&)=delete;
 ~ShieldHevcDownload(){
  {std::lock_guard<std::mutex> lock(mutex);stopping=true;}
  ready.notify_one();worker.join();
 }
 bool run(void *dst,size_t dst_bytes,const void *src,size_t src_bytes,unsigned width,unsigned height,unsigned pitch){
  return run_job({dst,dst_bytes,src,src_bytes,width,height,pitch});
 }
 bool run_half(const uint8_t *src,size_t src_bytes,unsigned width,unsigned height,unsigned pitch,
               uint8_t *const planes[3],const int strides[3]){
  return planes && strides && run_job({nullptr,0,src,src_bytes,width,height,pitch,planes,strides});
 }
 bool copy_planes(uint8_t *dst,const uint8_t *luma,size_t luma_bytes,
                  const uint8_t *chroma,size_t chroma_bytes){
  if(!dst||!luma||!chroma||!luma_bytes||!chroma_bytes)return false;
  Job request{};
  // Divide the luma plane so both workers copy roughly the same byte count.
  const size_t split=(luma_bytes+chroma_bytes)/2;
  if(split>=luma_bytes)return false;
  request.copies={{{dst,luma,split},{dst+split,luma+split,luma_bytes-split}}};
  request.suffix={dst+luma_bytes,chroma,chroma_bytes};
  return run_job(request);
 }

};
#endif
