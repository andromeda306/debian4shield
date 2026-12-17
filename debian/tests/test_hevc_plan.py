"""Real packet envelope failures and differential scratch sizing; no device access."""
import hashlib,importlib.util,json,random,shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('hevc_plan',ROOT/'debian/hevc/plan.py')
plan=importlib.util.module_from_spec(spec);spec.loader.exec_module(plan)
class HevcPlanTests(unittest.TestCase):
 def test_actual_reviewed_idr_and_malformed_packets(self):
  source=ROOT/'build/hevc-20261116/fixtures-main/first-main8.hevc'
  if not source.exists():self.skipTest('Reviewed synthetic fixture unavailable')
  data=source.read_bytes();payload,info=plan.first_idr_payload(data)
  self.assertEqual(info['slice_count'],1);self.assertIn((payload[4]>>1)&63,(19,20))
  self.assertTrue({32,33,34}.issubset(info['nal_types']))
  for bad in (b'',data[:4],b'x'+data,payload+payload,payload[:6],b'\0\0\1'+bytes([payload[4]|128])+payload[5:],payload[:5]+b'\0'+payload[6:],b'x'*(4*1024*1024+1)):
   with self.assertRaises(ValueError):plan.first_idr_payload(bad)
 def test_workspace_matches_pinned_reference_arithmetic(self):
  source=ROOT/'build/hevc-priority-20261117/source/nvtegra-hevc.patch.txt'
  if not source.exists() or not shutil.which('cc'):self.skipTest('Public reference/toolchain unavailable')
  raw=source.read_bytes()
  self.assertEqual(hashlib.sha256(raw).hexdigest(),'6c933394bffe1c787f75243e2926ea23accf4d75c423b850a4f60b06b9488a48')
  text='\n'.join(line[1:] for line in raw.decode().splitlines() if line.startswith('+'))
  begin=text.index('    aligned_width      =');end=text.index('    err = av_nvtegra_map_create(&ctx->common_map',begin)
  calculations=text[begin:end]
  # Compile the reference's actual calculations, not a second copy of our planner.
  c='''#include <stdio.h>
#include <stdlib.h>
#define FFALIGN(x,a) (((x)+(a)-1)&~((a)-1))
#define AV_NVTEGRA_MAP_ALIGN 256
#define CTU_SIZE 64
#define MB_SIZE 16
#define FILTER_SIZE 480
#define SAO_SIZE 3840
#define BSD_SIZE 60
int main(int argc,char **argv){
struct {unsigned coded_width,coded_height;} context={atoi(argv[1]),atoi(argv[2])},*avctx=&context;
struct {unsigned coloc_off,filter_off;} storage,*ctx=&storage;
unsigned aligned_width,aligned_height,coloc_size,filter_buffer_size,common_map_size;
'''+calculations+'''printf("%u %u %u %u %u",aligned_width,aligned_height,coloc_size,ctx->filter_off,common_map_size);
return 0;}
'''
  with tempfile.TemporaryDirectory() as temporary:
   p=Path(temporary);(p/'reference.c').write_text(c)
   subprocess.run(['cc',str(p/'reference.c'),'-o',str(p/'reference')],check=True,capture_output=True)
   rng=random.Random(210)
   sizes=[(144,144),(192,192),(3840,2160),(1920,1080)]+[(rng.randrange(18,481)*8,rng.randrange(18,271)*8) for _ in range(40)]
   for w,h in sizes:
    expected=list(map(int,subprocess.check_output([str(p/'reference'),str(w),str(h)],text=True).split()))
    got=plan.workspace(w,h)
    self.assertEqual([got[k] for k in ('aligned_width','aligned_height','coloc_bytes','filter_offset','total_bytes')],expected)
    self.assertEqual(got['coloc_bytes'],17*got['coloc_slot_units']*256)
    self.assertLessEqual(got['bsd_offset'],got['filter_bytes'])
    self.assertLessEqual(got['filter_offset']+got['filter_bytes'],got['total_bytes'])
 def test_invalid_dimensions_never_produce_a_plan(self):
  for dimensions in [(0,64),(64,0),(63,64),(64,65),(3848,2160),(3840,2168),(1<<62,64),(True,64),(64.0,64)]:
   with self.assertRaises(ValueError):plan.workspace(*dimensions)
