import hashlib,json,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class DecoderStatusTests(unittest.TestCase):
    def test_progress_counts_and_firmware_error_fields(self):
        code=r'''
#include "decoder-status-check.h"
#include <cassert>
#include <initializer_list>
int main() {
 uint32_t expected=123;
 for(uint32_t w:{0u,1u,128u,130u,716u,65535u,65536u,0xffffffffu})
  for(uint32_t h:{0u,1u,72u,74u,236u,65535u,65536u,0xffffffffu}) {
   bool valid=w&&h&&w<=65535&&h<=65535;
   auto before=expected;
   assert(shield_mpeg2_macroblocks(w,h,expected)==valid);
   if(valid)assert(expected==((uint64_t(w)+15)/16)*((uint64_t(h)+15)/16));
   else assert(expected==before);
  }
 for(uint32_t correct:{0u,1u,39u,40u,41u,0xffffffffu})
  for(uint32_t errors:{0u,1u,0xffffffffu})
   for(uint32_t flags:{0u,1u,0x80000000u})
    for(uint32_t slice:{0u,1u,0xffffffffu})
      assert(shield_decoder_status_ok(correct,errors,flags,slice,40)==
             (correct==40&&!errors&&!flags&&!slice));
 assert(!shield_decoder_status_ok(0,0,0,0,0));
}
'''
        self.compile_run(code)

    def compile_run(self,code,extra=()):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory);(p/'test.cpp').write_text(code)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-I',str(ROOT/'debian'),*extra,str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True)
            subprocess.run([str(p/'test')],check=True,timeout=10)

    def test_actual_endpicture_propagates_decoder_status_failure(self):
        source=(ROOT/'build/decoder-research/vaapi-status-guarded/src/main.cpp')
        if not source.exists():self.skipTest('Status candidate not built')
        text=source.read_text();start=text.index('FUNC(EndPicture,');brace=text.index('{',start);depth=1;end=brace+1
        while depth:
            depth+=(text[end]=='{')-(text[end]=='}');end+=1
        function=text[start:end]
        prefix=r'''
#include "decoder-status-check.h"
#include <va/va.h>
#include <cassert>
#include <cerrno>
#include <memory>
struct Gem {};
struct Op { void setSliceData(Gem*){} void setSliceDataOffsets(Gem*){}
 void setSliceDataLength(uint32_t){} void setNumSlices(uint32_t){} };
struct Context { bool picture_started=true,picture_ready=true;
 std::unique_ptr<Gem> slice_data,slice_data_offsets;uint32_t total_slice_size=0,num_slices=0;Op op; };
struct Objects { Context value;Context*context(uint32_t id){return id==1?&value:nullptr;} };
struct Engine {uint32_t correct=40,errors=0,flags=0,slice=0;int open_result=0,calls=0;
 int open(){return open_result;} int run(Op&){++calls;return shield_decoder_status_ok(correct,errors,flags,slice,40)?0:-EIO;} };
struct Driver { Objects objects;Engine device;Engine *nvdec=&device; };
#define FUNC(name,...) VAStatus test_##name(void *ctx,__VA_ARGS__)
#define DRIVER_DATA static_cast<Driver*>(ctx)
'''
        suffix=r'''
int main() {
 for(unsigned failure=0;failure<5;++failure) {
   Driver d;
   if(failure==0)d.device.correct=0;
   if(failure==1)d.device.correct=39;
   if(failure==2)d.device.errors=1;
   if(failure==3)d.device.flags=1;
   if(failure==4)d.device.slice=1;
   assert(test_EndPicture(&d,1)==VA_STATUS_ERROR_OPERATION_FAILED);
   assert(d.device.calls==1&&!d.objects.value.picture_started&&!d.objects.value.picture_ready);
 }
 Driver good;assert(test_EndPicture(&good,1)==VA_STATUS_SUCCESS);
 Driver failed_open;failed_open.device.open_result=-EIO;
 assert(test_EndPicture(&failed_open,1)==VA_STATUS_ERROR_OPERATION_FAILED&&failed_open.device.calls==0);
 Driver bad;assert(test_EndPicture(&bad,2)==VA_STATUS_ERROR_INVALID_CONTEXT);
 bad.objects.value.picture_ready=false;
 assert(test_EndPicture(&bad,1)==VA_STATUS_ERROR_INVALID_PARAMETER&&bad.device.calls==0);
}
'''
        self.compile_run(prefix+function+suffix,('-I',str(ROOT/'build/decoder-research/sysroot/root/usr/include')))

    def test_built_status_candidate_records_frozen_inputs(self):
        p=ROOT/'build/decoder-research/vaapi-status-guarded'
        if not (p/'BUILD.json').exists():self.skipTest('Status candidate not built')
        receipt=json.loads((p/'BUILD.json').read_text())
        for name,path in {'binary':p/'tegra_drv_video.so','status_patch':ROOT/'debian/patches/vaapi-tegra/0012-check-firmware-status.patch','status_helper':ROOT/'debian/decoder-status-check.h'}.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
