// Host/emulator ABI inspection only. No DRM headers, handles or engine jobs.
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cassert>
#include SHIELD_NVDEC_HEADER
int main() {
 uint32_t endian=1;assert(*reinterpret_cast<uint8_t*>(&endian)==1);
 std::printf("{\"h264\":{\"stream_len\":%zu,\"slice_count\":%zu,\"timer\":%zu,\"width\":%zu,\"height\":%zu}",
  offsetof(nvdec_h264_pic_s,stream_len),offsetof(nvdec_h264_pic_s,slice_count),offsetof(nvdec_h264_pic_s,gptimer_timeout_value),offsetof(nvdec_h264_pic_s,PicWidthInMbs),offsetof(nvdec_h264_pic_s,FrameHeightInMbs));
#ifdef SHIELD_HEVC_HEADER
 nvdec_hevc_pic_s picture{};picture.chroma_format_idc=1;picture.bit_depth_luma=8;picture.bit_depth_chroma=8;
 uint32_t packed=0;std::memcpy(&packed,reinterpret_cast<uint8_t*>(&picture)+offsetof(nvdec_hevc_pic_s,pic_width_in_luma_samples)+4,4);
 assert(packed==0x881);
 std::printf(",\"hevc\":{\"size\":%zu,\"unversioned_prefix\":%zu,\"stream_len\":%zu,\"strides\":%zu,\"colocated_size\":%zu,\"sao_offset\":%zu,\"bsd_offset\":%zu,\"width\":%zu,\"height\":%zu,\"main8_word\":%u}",
  sizeof(picture),offsetof(nvdec_hevc_pic_s,v1),offsetof(nvdec_hevc_pic_s,stream_len),offsetof(nvdec_hevc_pic_s,framestride),offsetof(nvdec_hevc_pic_s,colMvBuffersize),offsetof(nvdec_hevc_pic_s,HevcSaoBufferOffset),offsetof(nvdec_hevc_pic_s,HevcBsdCtrlOffset),offsetof(nvdec_hevc_pic_s,pic_width_in_luma_samples),offsetof(nvdec_hevc_pic_s,pic_height_in_luma_samples),packed);
#endif
 std::puts("}");
}
