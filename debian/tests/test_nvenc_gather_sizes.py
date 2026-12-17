"""The private gather allocator must admit every job size the session submits."""
from pathlib import Path
import re
import unittest

DEBIAN = Path(__file__).resolve().parents[1]


class NvencGatherSizeTests(unittest.TestCase):
    def test_allocator_admits_transport_control_idr_and_p_jobs(self):
        source = (DEBIAN / 'shield_build/nvenc_bootstrap.py').read_text()
        allowed = {int(n) for n in re.findall(r'count != (\d+)', source)}
        dma = (DEBIAN / 'nvenc-idr-dma.c').read_text()
        methods = int(re.search(r'#define NVENC_SESSION_METHODS (\d+)', dma).group(1))
        idr_methods = 14  # 11 common, motion, reconstruction, execute.
        op_done = 2
        self.assertEqual(allowed, {2, 4, 2 + 3 * idr_methods + op_done,
                                   2 + 3 * methods + op_done})


if __name__ == '__main__':
    unittest.main()
