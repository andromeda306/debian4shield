import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]

class DecoderHandleTests(unittest.TestCase):
    def test_live_index_bound_and_id_exhaustion(self):
        source=r'''
#include "decoder-handle-table.h"
#include <cassert>
int main() {
 int object=1;
 ShieldDecoderHandleTable<int> table;
 uint32_t last=0;
 for(unsigned i=0;i<200000;++i) {
   auto id=table.insert(&object);assert(id>last);last=id;
   assert(table.size()==1&&table.lookup(id)==&object);
   assert(table.remove(id)==&object);
   assert(table.size()==0&&!table.lookup(id)&&!table.remove(id));
 }
 for(unsigned i=0;i<65536;++i)table.insert(&object);
 assert(table.size()==65536);
 try {table.insert(&object);assert(false);} catch(const std::bad_alloc &) {}
 unsigned destroyed=0;table.clear([&](int *){++destroyed;});
 assert(destroyed==65536&&table.size()==0);
 auto id=table.insert(&object);assert(id>last&&!table.lookup(last));
 ShieldDecoderHandleTable<int> end(UINT32_MAX-1);
 assert(end.insert(&object)==UINT32_MAX-1);
 assert(end.remove(UINT32_MAX-1)==&object);
 try {end.insert(&object);assert(false);} catch(const std::bad_alloc &) {}
 assert(!end.lookup(0)&&!end.lookup(UINT32_MAX));
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            p=Path(temporary);(p/'test.cpp').write_text(source)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-I',str(ROOT/'debian'),str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True)
            subprocess.run([str(p/'test')],check=True,timeout=5)

    def test_actual_arm64_handle_cap_and_image_rollback(self):
        p=ROOT/'build/decoder-research/vaapi-handle-guarded'
        if not (p/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Handle candidate/QEMU not built')
        receipt=json.loads((p/'BUILD.json').read_text())
        for name,path in {'binary':p/'tegra_drv_video.so','handle_patch':ROOT/'debian/patches/vaapi-tegra/0008-bound-handle-index.patch','handle_helper':ROOT/'debian/decoder-handle-table.h','handle_api_test':ROOT/'debian/decoder-handle-api-check.cpp'}.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        run=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),'-E','LD_PRELOAD='+str(p/'test-only-image-mock.so'),str(p/'check-handle-api'),str(p/'tegra_drv_video.so')],env=os.environ,capture_output=True,text=True,timeout=30)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn('100000 retirements without stale-ID reuse',run.stdout)
