"""Compile the real NVENC session kernel diagnostic against host stubs and run it."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

MOCK = Path(__file__).resolve().parent / 'nvenc-session-mock.c'
STUB_HEADERS = ('asm/cacheflush.h', 'linux/completion.h', 'linux/debugfs.h', 'linux/ktime.h',
                'linux/math.h', 'linux/minmax.h', 'linux/slab.h', 'linux/unaligned.h')


@unittest.skipUnless(shutil.which('gcc'), 'gcc is required')
class NvencSessionMockTests(unittest.TestCase):
    def test_session_loop_against_simulated_encoder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for header in STUB_HEADERS:
                (root / 'include' / header).parent.mkdir(parents=True, exist_ok=True)
                (root / 'include' / header).write_text('')
            binary = root / 'mock'
            subprocess.run(['gcc', '-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror',
                            '-Wno-unused-function', '-Wno-unused-parameter',
                            '-fsanitize=address,undefined', '-I', str(root / 'include'),
                            str(MOCK), '-o', str(binary)], check=True)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('PASS: session loop', result.stdout)


if __name__ == '__main__':
    unittest.main()
