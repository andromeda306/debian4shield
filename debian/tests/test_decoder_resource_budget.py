import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DecoderResourceBudgetTests(unittest.TestCase):
    def test_actual_arm64_gem_rounding_and_cleanup_failure(self):
        folder=ROOT/'build/decoder-research/vaapi-budget-guarded'
        if not (folder/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Budget candidate/QEMU not built')
        receipt=json.loads((folder/'BUILD.json').read_text())
        for name,path in {
            'binary':folder/'tegra_drv_video.so',
            'gem_budget_test':ROOT/'debian/decoder-gem-budget-check.cpp',
            'budget_mock':ROOT/'debian/decoder-budget-mock.cpp',
        }.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        run=subprocess.run([
            'qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E',
            'LD_LIBRARY_PATH='+str(folder)+':'+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E','LD_PRELOAD='+str(folder/'test-only-budget-mock.so'),
            str(folder/'check-gem-budget'),
        ],env=os.environ,capture_output=True,text=True,timeout=20)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn('failed-close charge retention; no hardware',run.stdout)

    def compile_run(self, code):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'check.cpp').write_text(code)
            compiled=subprocess.run(['c++','-std=c++17','-O2','-pthread','-Wall','-Wextra','-Werror',
                            '-I',str(ROOT/'debian'),str(folder/'check.cpp'),
                            '-o',str(folder/'check')],capture_output=True,text=True)
            self.assertEqual(compiled.returncode,0,compiled.stderr)
            subprocess.run([str(folder/'check')],check=True,timeout=15)

    def test_page_rounding_reservation_moves_and_cleanup(self):
        self.compile_run(r'''
#include "decoder-resource-budget.h"
#include <cassert>
#include <initializer_list>
int main() {
    uint64_t result=123;
    for(uint64_t page:{4096ull,16384ull,65536ull})
      for(uint64_t bytes:std::initializer_list<uint64_t>{0,1,4096,4097,65536,UINT64_MAX}) {
        auto before=result;
        bool valid=bytes&&bytes<=UINT64_MAX-(page-1);
        assert(shield_page_charge(bytes,page,result)==valid);
        if(valid)assert(result>=bytes&&result-bytes<page&&result%page==0);
        else assert(result==before);
      }
    for(uint64_t page:{0ull,3ull,4095ull})assert(!shield_page_charge(1,page,result));
    ShieldResourceBudget budget(100);
    assert(!budget.reserve(0)&&!budget.reserve(101)&&!budget.reserve(UINT64_MAX));
    assert(!budget.release(1)&&budget.used()==0);
    {
        ShieldBudgetLease first;
        assert(first.acquire(budget,100));
        assert(!first.acquire(budget,1)&&!budget.reserve(1));
        ShieldBudgetLease second(std::move(first));
        assert(budget.used()==100);
        second.reset();assert(budget.used()==0);
        assert(first.acquire(budget,25));
        assert(second.acquire(budget,75));
        first=std::move(second);assert(budget.used()==75);
    }
    assert(budget.used()==0);
    {
        ShieldBudgetLease quarantined;
        assert(quarantined.acquire(budget,100));quarantined.quarantine();
    }
    assert(budget.used()==100&&!budget.reserve(1));
    assert(!budget.release(101)&&budget.used()==100);
}
''')

    def test_concurrent_reservations_never_exceed_capacity(self):
        self.compile_run(r'''
#include "decoder-resource-budget.h"
#include <cassert>
#include <thread>
#include <vector>
int main() {
    ShieldResourceBudget budget(3);
    std::vector<std::thread> threads;
    for(unsigned i=0;i<8;++i)threads.emplace_back([&] {
        for(unsigned j=0;j<10000;++j) {
            ShieldBudgetLease lease;
            while(!lease.acquire(budget,1))std::this_thread::yield();
            assert(budget.used()<=3);
        }
    });
    for(auto &thread:threads)thread.join();
    assert(budget.used()==0);
}
''')

    def test_actual_arm64_aggregate_limits_and_retained_storage(self):
        folder=ROOT/'build/decoder-research/vaapi-budget-guarded'
        parent=ROOT/'build/decoder-research/vaapi-ownership-guarded'
        if not (folder/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Budget candidate/QEMU not built')
        receipt=json.loads((folder/'BUILD.json').read_text())
        for name,path in {
            'binary':folder/'tegra_drv_video.so','parent_binary':parent/'tegra_drv_video.so',
            'budget_patch':ROOT/'debian/patches/vaapi-tegra/0016-bound-aggregate-decoder-resources.patch',
            'budget_test':ROOT/'debian/decoder-budget-api-check.cpp',
            'resource_helper':ROOT/'debian/decoder-resource-budget.h',
            'main':folder/'src/main.cpp','buffer':folder/'src/buffer.h',
            'context':folder/'src/context.h','gem_header':folder/'src/gem.h',
            'gem_source':folder/'src/gem.cpp',
        }.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        run=subprocess.run([
            'qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E',
            'LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E','LD_PRELOAD='+str(ROOT/'build/decoder-research/vaapi-reference-guarded/test-only-image-mock.so'),
            str(folder/'check-budget-api'),str(folder/'tegra_drv_video.so'),
        ],env=os.environ,capture_output=True,text=True,timeout=30)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn('retained charges and rollback; no engine or physical GPU allocations',run.stdout)
