"""Diagnostic filtering and extended budget require explicit, matching opt-ins."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]
class VicFilteredSustainedTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('g++'),'C++ compiler required')
    def test_opt_ins_and_geometry(self):
        source=r'''
#include <cassert>
#include "decoder-vic-filter.h"
#include "decoder-vic-sustained.h"
int main() {
 unsetenv("SHIELD_VIC_HALF_TEST");unsetenv("SHIELD_VIC_BILINEAR_TEST");
 unsetenv("SHIELD_VIC_SUSTAINED_TEST");unsetenv("SHIELD_H264_BENCH_TEST");
 assert(!shield_vic_sustained_enabled());
 setenv("SHIELD_VIC_SUSTAINED_TEST","1",1);
 assert(!shield_vic_sustained_enabled());
 setenv("SHIELD_H264_BENCH_TEST","1",1);
 assert(!shield_vic_sustained_enabled());
 setenv("SHIELD_VIC_HALF_TEST","1",1);
 assert(shield_vic_sustained_enabled());
 assert(!shield_vic_bilinear_enabled(3840,2160,1920,1080));
 setenv("SHIELD_VIC_BILINEAR_TEST","1",1);
 assert(shield_vic_bilinear_enabled(3840,2160,1920,1080));
 assert(!shield_vic_bilinear_enabled(1920,1080,1920,1080));
 assert(!shield_vic_bilinear_enabled(3840,2160,1280,720));
 setenv("SHIELD_VIC_HALF_TEST","0",1);
 assert(!shield_vic_bilinear_enabled(3840,2160,1920,1080));
 assert(!shield_vic_sustained_enabled());
}'''
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'test.cpp').write_text(source)
            subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Werror','-I'+str(ROOT/'debian'),str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True)
            subprocess.run([str(p/'test')],check=True,capture_output=True)

    def test_hardware_runner_requires_explicit_opt_in(self):
        import sys
        args=[sys.executable,str(ROOT/'debian/test-vic-sustained-ssh.py')]
        for name in ('host','identity','known-hosts','driver','probe','clip','output'):
            args+=['--'+name,'unused']
        r=subprocess.run(args,capture_output=True,text=True)
        self.assertEqual(r.returncode,2)
        self.assertIn('Hardware access requires --run-on-shield',r.stderr)

    def test_pixel_hardware_runner_requires_explicit_opt_in(self):
        import sys
        args=[sys.executable,str(ROOT/'debian/test-vic-h264-pixels-ssh.py')]
        for name in ('host','identity','known-hosts','driver','clip','output'):
            args+=['--'+name,'unused']
        r=subprocess.run(args,capture_output=True,text=True)
        self.assertEqual(r.returncode,2)
        self.assertIn('Hardware access requires --run-on-shield',r.stderr)
