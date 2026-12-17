import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
STATE=r'''
#include "decoder-fault-state.h"
#include <cassert>
#include <cerrno>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
static ShieldGpuFaultState *active;
ShieldGpuFaultState& shield_gpu_state() noexcept { return *active; }
void shield_stop_gpu(ShieldGpuFailure reason) noexcept { active->latch(reason); }
'''


class DecoderFaultTests(unittest.TestCase):
    def candidate(self):
        folder=ROOT/'build/decoder-research/vaapi-fault-guarded'
        if not (folder/'BUILD.json').is_file():
            self.skipTest('Fault candidate not built')
        return folder

    def compile_run(self,code,extra=()):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory);(p/'test.cpp').write_text(code)
            result=subprocess.run(['c++','-std=c++17','-O2','-pthread','-Wall','-Wextra','-Werror',
                                   '-I',str(ROOT/'debian'),*extra,str(p/'test.cpp'),
                                   '-o',str(p/'test')],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(p/'test')],capture_output=True,text=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_first_failure_stays_latched_under_concurrency(self):
        self.compile_run(r'''
#include "decoder-fault-state.h"
#include <cassert>
#include <thread>
#include <vector>
int main() {
    ShieldGpuFaultState state;std::atomic<unsigned> winners{0};
    assert(!state.faulted()&&!state.latch(static_cast<ShieldGpuFailure>(0)));
    std::vector<std::thread> threads;
    for(unsigned i=0;i<8;++i)threads.emplace_back([&,i] {
        for(unsigned n=0;n<1000;++n)
            if(state.latch(static_cast<ShieldGpuFailure>(1+i%3)))++winners;
    });
    for(auto &thread:threads)thread.join();
    assert(winners==1&&state.faulted()&&state.reason()>=1&&state.reason()<=3);
    auto first=state.reason();
    assert(!state.latch(ShieldGpuFailure::Wait)&&state.reason()==first);
}
''')

    def test_actual_wait_body_new_and_legacy_paths_stop_on_failure(self):
        folder=self.candidate()
        text=(folder/'src/gem.cpp').read_text()
        start=text.index('int DrmDevice::waitSyncpoint(')
        body=text[start:text.index('GemBuffer::GemBuffer(',start)]
        prefix=STATE+r'''
#include <ctime>
#include "uapi_headers/tegra_drm.h"
class DrmDevice {
public:
    bool _new_api,fail=false;unsigned calls=0;
    explicit DrmDevice(bool newer):_new_api(newer){}
    int ioctl(int request,void*) {
        assert(uint32_t(request)==uint32_t(_new_api?DRM_IOCTL_TEGRA_SYNCPOINT_WAIT:DRM_IOCTL_TEGRA_SYNCPT_WAIT));
        ++calls;if(fail){errno=ETIMEDOUT;return -1;}return 0;
    }
    int waitSyncpoint(uint32_t,uint32_t);
};
'''
        suffix=r'''
int main() {
    for(bool newer:{false,true}) {
        ShieldGpuFaultState state;active=&state;DrmDevice device(newer);
        assert(device.waitSyncpoint(1,2)==0&&!state.faulted()&&device.calls==1);
        device.fail=true;
        assert(device.waitSyncpoint(1,2)==-1&&state.reason()==2&&device.calls==2);
        assert(device.waitSyncpoint(1,2)==-EIO&&device.calls==2);
    }
}
'''
        # Preserve the actual legacy source's C-style aggregate {0} initializer.
        self.compile_run(prefix+body+suffix,('-Wno-missing-field-initializers',
            '-include','initializer_list','-I',str(folder/'src'),
            '-I',str(ROOT/'build/gpu-arm64-sysroot/root/usr/include/libdrm')))

    def test_actual_postwait_status_tail_latches_missing_partial_and_error_reports(self):
        folder=self.candidate()
        text=(folder/'src/engines/nvdec.cpp').read_text()
        start=text.index('    static_assert(sizeof(nvdec_status_s) == 56);')
        tail=text[start:text.index('\n}',start)]
        prefix=STATE+r'''
#include "engine_headers/nvdec.h"
#include "decoder-status-check.h"
int check_status(void *status,uint32_t expected) {
'''
        suffix=r'''
}
int main() {
    for(unsigned error=0;error<6;++error) {
        ShieldGpuFaultState state;active=&state;nvdec_status_s report{};
        report.mbs_correctly_decoded=40;
        if(error==1)report.mbs_correctly_decoded=0;
        if(error==2)report.mbs_correctly_decoded=39;
        if(error==3)report.mbs_in_error=1;
        if(error==4)report.error_status=1;
        if(error==5)report.slice_header_error_code=1;
        assert(check_status(&report,40)==(error?-EIO:0));
        assert(state.faulted()==bool(error));
        if(error)assert(state.reason()==3);
    }
}
'''
        self.compile_run(prefix+tail+suffix,('-I',str(folder/'src')))

    def test_actual_arm64_fault_paths_refuse_retries_and_allow_cleanup(self):
        folder=self.candidate()
        if not shutil.which('qemu-aarch64'):self.skipTest('QEMU unavailable')
        receipt=json.loads((folder/'BUILD.json').read_text())
        for name,path in {
            'binary':folder/'tegra_drv_video.so',
            'fault_patch':ROOT/'debian/patches/vaapi-tegra/0017-stop-gpu-work-after-uncertain-failure.patch',
            'fault_helper':ROOT/'debian/decoder-fault-state.h',
            'fault_test':ROOT/'debian/decoder-fault-api-check.cpp',
            'fault_mock':ROOT/'debian/decoder-fault-mock.cpp',
            'main':folder/'src/main.cpp','gem_source':folder/'src/gem.cpp',
            'nvdec':folder/'src/engines/nvdec.cpp','vic':folder/'src/engines/vic.cpp',
        }.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        for mode in ('wait','submit-new','submit-legacy','status'):
            with self.subTest(mode=mode):
                run=subprocess.run([
                    'qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E',
                    'LD_LIBRARY_PATH='+str(folder)+':'+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
                    '-E','LD_PRELOAD='+str(folder/'test-only-fault-mock.so'),
                    str(folder/'check-fault-api'),mode,
                ],env=os.environ,capture_output=True,text=True,timeout=20)
                self.assertEqual(run.returncode,0,run.stdout+run.stderr)
                self.assertIn('CPU cleanup works; no engine or hardware fault',run.stdout)
                self.assertEqual(run.stderr.count('GPU backend stopped'),1)
