import json
import math
import shutil
import subprocess
import tempfile
import unittest
from decimal import Decimal, localcontext
from pathlib import Path

from shield_build.mpeg2_basis import (
    FRAMES, HEIGHT, WIDTH, LEVELS, SCAN, ALTERNATE_SCAN, MODES, basis,
    coefficients, ideal_block, ideal_nv12, settings, stream,
)

ROOT = Path(__file__).resolve().parents[2]


class Mpeg2BasisTests(unittest.TestCase):
    def test_variant_quantization_scan_and_baseline_stability(self):
        import hashlib
        self.assertEqual(hashlib.sha256(stream()).hexdigest(),
                         'ccc99fd49e6c708beb0fd7bf0c5485174e22cb2e9d1fbc1f803074aca37bde0b')
        self.assertEqual(sorted(ALTERNATE_SCAN), list(range(64)))
        self.assertEqual(coefficients(1, 63, 'nonlinear')[1], 126)
        self.assertEqual(coefficients(1, -63, 'nonlinear')[1], -126)
        self.assertEqual(coefficients(1, 63, 'nonuniform')[1], 70)
        self.assertEqual(coefficients(1, -63, 'nonuniform')[1], -70)
        self.assertEqual(coefficients(1, 63, 'alternate')[8], 63)
        self.assertEqual(coefficients(1, 63, 'alternate')[1], 0)
        for mode in ('dc-precision', 'intra-vlc'):
            self.assertNotEqual(stream(mode=mode), stream())
            self.assertEqual(ideal_nv12(mode=mode), ideal_nv12())
        for mode in MODES:
            self.assertTrue(all(sum(coefficients(p, level, mode)) % 2 == 1
                                for p in range(1, 64) for level in LEVELS))
            # All variants stay in the same small capture budget, no clipping.
            self.assertEqual(len(ideal_nv12(mode=mode)), 122880)
        with self.assertRaises(ValueError):
            stream(mode='interlaced')

    def test_matrix_wire_order_independent_of_picture_scan(self):
        for mode in MODES:
            config = settings(mode)
            wire = ''.join(format(byte, '08b') for byte in stream(mode=mode))
            matrix = [int(wire[95+8*i:103+8*i], 2) for i in range(64)]
            self.assertEqual(matrix, [config['matrix'][i] for i in SCAN])

    def test_scan_and_full_signed_basis_coverage(self):
        self.assertEqual(SCAN[:10], (0, 1, 8, 16, 9, 2, 3, 10, 17, 24))
        self.assertEqual(sorted(SCAN), list(range(64)))
        covered = {basis(i) for i in range(FRAMES * WIDTH * HEIGHT // 256 * 6)}
        self.assertEqual(covered, {(p, level) for p in range(1, 64) for level in LEVELS})

    def test_inverse_quantized_mismatch_control(self):
        for position in range(1, 64):
            for level in LEVELS:
                values = coefficients(position, level)
                self.assertEqual(values[0], 1024)
                self.assertEqual(sum(values) % 2, 1)
                expected = level ^ 1 if position == 63 and level % 2 == 0 else level
                self.assertEqual(values[SCAN[position]], expected)
        for args in ((64, 16), (1, 2048), (0, 16)):
            with self.assertRaises(ValueError):
                coefficients(*args)

    def test_idct_orientation_symmetry_and_no_clipping(self):
        # Subtract mismatch-control/DC baseline; horizontal frequency1 is
        # row-constant and antisymmetric across x, independently of scan code.
        baseline = ideal_block(0, 0)
        horizontal = ideal_block(1, 16)
        for y in range(8):
            for x in range(8):
                expected = 16 / (4 * math.sqrt(2)) * math.cos((2*x+1)*math.pi/16)
                self.assertAlmostEqual(horizontal[y*8+x] - baseline[y*8+x], expected, places=11)
        for position in range(1, 64):
            for level in LEVELS:
                self.assertTrue(all(100 < value < 156 for value in ideal_block(position, level)))

    def test_dc_reference_and_fixed_stream_budget(self):
        self.assertEqual(ideal_nv12(True), bytes([128]) * (WIDTH * HEIGHT * 3 // 2 * FRAMES))
        self.assertEqual(len(ideal_nv12()), 122880)
        for dc in (True, False):
            encoded = stream(dc)
            self.assertLess(len(encoded), 8192)
            self.assertTrue(encoded.startswith(bytes.fromhex('000001b3')))
            self.assertTrue(encoded.endswith(bytes.fromhex('000001b7')))
            self.assertEqual(encoded.count(bytes.fromhex('00000100')), 8)

    def test_double_idct_against_decimal_oracle(self):
        # Separate 60-digit Taylor-series cosine checks floating reference
        # precision, including near-rounding cases; no decoder output involved.
        with localcontext() as context:
            context.prec = 60
            pi = Decimal('3.14159265358979323846264338327950288419716939937510582097494')
            def cosine(value):
                value %= 2 * pi
                if value > pi:
                    value -= 2 * pi
                total = term = Decimal(1)
                for k in range(1, 100):
                    term *= -value * value / Decimal((2*k-1)*(2*k))
                    total += term
                    if abs(term) < Decimal('1e-58'):
                        return total
                self.fail('cosine failed to converge')
            table = [[cosine(Decimal((2*x+1)*u)*pi/16) *
                      (Decimal(1)/Decimal(2).sqrt() if u == 0 else 1)
                      for x in range(8)] for u in range(8)]
            for position in range(1, 64):
                for level in LEVELS:
                    values = coefficients(position, level)
                    for y in range(8):
                        for x in range(8):
                            oracle = sum(Decimal(value)*table[i%8][x]*table[i//8][y]
                                         for i,value in enumerate(values) if value)/4
                            actual = ideal_block(position, level)[y*8+x]
                            self.assertLess(abs(Decimal(actual)-oracle), Decimal('1e-11'))

    def test_real_whole_cpu_decode_against_independent_reference(self):
        stage = ROOT / 'build/remediated-20261113/stage'
        if not (stage/'usr/lib/jellyfin-ffmpeg/ffprobe').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Optional staged ARM64 CPU tools unavailable')
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as directory:
            folder = Path(directory)
            for mode, dc in [('baseline', True)] + [(mode, False) for mode in MODES]:
                source = folder / (mode+('-dc' if dc else '-ac')+'.m2v')
                source.write_bytes(stream(dc, mode))
                out = folder / (source.stem+'-checked')
                result = subprocess.run(['python3', str(ROOT/'debian/prepare-decoder-fixture.py'),
                                         str(source), str(out), '--rootfs', str(stage)],
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads((out/'FIXTURE.json').read_text())
                self.assertEqual((report['packets'], report['frames']), (8, 8))
                actual = (out/'cpu.nv12').read_bytes()
                expected = ideal_nv12(dc, mode)
                self.assertEqual(len(actual), len(expected))
                # CPU arithmetic is not the independent reference. Preserve
                # observed small differences; this is a regression bound only.
                self.assertLessEqual(max(abs(a-b) for a,b in zip(actual, expected)), 0 if dc else 1)
