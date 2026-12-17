import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('filter_comparison', ROOT / 'debian/performance/filter_comparison.py')
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


class ReferenceTests(unittest.TestCase):
    def test_pixel_center_nearest_and_alpha(self):
        # 4x4 ->2x2 must select (1,1),(3,1),(1,3),(3,3), not pixel boundaries.
        nv12 = bytes([16,16,16,16,16,235,16,16,16,16,16,16,16,16,16,235] + [128]*8)
        result = benchmark.oracle_rgba(nv12, 4, 4, 2, 2)
        self.assertEqual(list(result), [255,255,255,255,0,0,0,255,0,0,0,255,255,255,255,255])

    def test_mismatch_and_short_output_cannot_pass(self):
        self.assertFalse(benchmark.compare_rgba(bytes([0,0,0,255]), bytes([16,0,0,255]))['passed'])
        with self.assertRaises(ValueError):
            benchmark.compare_rgba(b'ab', b'a')

    def test_cpu_reference_converts_before_resize(self):
        command = benchmark.cpu_command('ffmpeg', 3840, 2160, 1920, 1080, 120, 4, '/dev/null')
        filters = command[command.index('-vf')+1]
        self.assertIn('format=rgba,scale=1920:1080:flags=neighbor', filters)
        self.assertIn('in_color_matrix=bt709', filters)

    def test_shader_spatial_pattern_against_independent_reference(self):
        probe = ROOT / 'build/gpu-probes/x86_64/gpu-video-filter'
        if not probe.is_file():
            self.skipTest('Optional corrected private probe not built')
        env = dict(os.environ, LIBGL_ALWAYS_SOFTWARE='1', GALLIUM_DRIVER='softpipe',
                   LD_LIBRARY_PATH=str(ROOT / 'build/mesa-isolated-x86_64/install/lib')+':'+
                   str(ROOT / 'build/gpu-build-tools/root/usr/lib/x86_64-linux-gnu'))
        w, h = 64, 36
        luma = bytes(16+(x%8)*15+(y%6)*10 for y in range(h) for x in range(w))
        chroma = bytes(value for y in range(h//2) for x in range(w//2)
                       for value in (90+(x%8)*5, 110+(y%6)*7))
        data = luma+chroma
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/'frame.rgba'
            command = [str(probe), '--software-check', '64', '36', '32', '18', '1',
                       '--stdin-nv12', '--dump-first-rgba', str(output)]
            result = subprocess.run(command, input=data, capture_output=True, env=env, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = json.loads(result.stdout)
            self.assertGreaterEqual(receipt['mean_stage_ms']['rgba_readback'], 0)
            comparison = benchmark.compare_rgba(benchmark.oracle_rgba(data,w,h,32,18), output.read_bytes(),2)
            self.assertTrue(comparison['passed'], comparison)
            # Existing captures must never be overwritten by a rerun.
            self.assertNotEqual(subprocess.run(command,input=data,capture_output=True,env=env,timeout=20).returncode,0)


if __name__ == '__main__':
    unittest.main()
