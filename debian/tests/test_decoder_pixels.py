import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from shield_build.decoder_pixels import compare, dimensions

ROOT = Path(__file__).resolve().parents[2]


class DecoderPixelTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.reference = Path(self.work.name) / 'reference.nv12'
        self.candidate = Path(self.work.name) / 'candidate.nv12'
        self.frame = bytes([100] * 12)  # 4x2: eight Y, two U, two V samples.

    def write(self, left, right):
        self.reference.write_bytes(left)
        self.candidate.write_bytes(right)

    def test_exact_match_has_zero_error_but_never_claims_conformance(self):
        self.write(self.frame * 2, self.frame * 2)
        report = compare(self.reference, self.candidate, 4, 2, 2)
        self.assertTrue(report['exact_match'])
        self.assertEqual(report['exact_hash_gate'], 'PASS')
        self.assertFalse(report['conformance_verified'])
        self.assertFalse(report['hardware_verified_by_this_tool'])
        self.assertEqual(report['reference_sha256'], hashlib.sha256(self.frame * 2).hexdigest())
        for name, samples in [('Y', 16), ('U', 4), ('V', 4)]:
            plane = report['planes'][name]
            self.assertEqual(plane['samples'], samples)
            self.assertEqual(plane['signed_error_histogram'], {'0': samples})
            self.assertEqual(plane['different_samples'], 0)
            self.assertIsNone(plane['psnr_db'])
        json.dumps(report, allow_nan=False)

    def test_signed_errors_chroma_order_and_frame_boundaries(self):
        different = bytearray(self.frame)
        different[0], different[7] = 101, 98
        different[8], different[10], different[11] = 103, 96, 101
        self.write(self.frame * 2, self.frame + different)
        report = compare(self.reference, self.candidate, 4, 2, 2)
        self.assertFalse(report['exact_match'])
        self.assertEqual(report['exact_hash_gate'], 'FAIL')
        self.assertTrue(report['frames'][0]['exact_match'])
        self.assertFalse(report['frames'][1]['exact_match'])
        y, u, v = (report['frames'][1]['planes'][name] for name in ('Y', 'U', 'V'))
        self.assertEqual(y['signed_error_histogram'], {'-2': 1, '0': 6, '1': 1})
        self.assertEqual(y['different_samples'], 2)
        self.assertEqual(y['mean_absolute_error'], 3 / 8)
        self.assertEqual(y['mean_signed_error'], -1 / 8)
        self.assertAlmostEqual(y['rmse'], math.sqrt(5 / 8))
        self.assertAlmostEqual(y['psnr_db'], 10 * math.log10(255 ** 2 * 8 / 5))
        self.assertEqual(u['signed_error_histogram'], {'-4': 1, '3': 1})
        self.assertEqual(v['signed_error_histogram'], {'0': 1, '1': 1})
        self.assertEqual(report['planes']['Y']['mean_absolute_error'], 3 / 16)

    def test_full_unsigned_byte_difference_range(self):
        self.write(bytes(12), bytes([255] * 12))
        forward = compare(self.reference, self.candidate, 4, 2, 1)
        reverse = compare(self.candidate, self.reference, 4, 2, 1)
        self.assertEqual(forward['planes']['Y']['signed_error_histogram'], {'255': 8})
        self.assertEqual(reverse['planes']['Y']['signed_error_histogram'], {'-255': 8})
        self.assertEqual(forward['planes']['Y']['psnr_db'], 0)

    def test_rejects_missing_partial_or_extra_frames(self):
        for size in (0, 11, 13, 24):
            self.write(self.frame, bytes(size))
            with self.subTest(size=size), self.assertRaises(ValueError):
                compare(self.reference, self.candidate, 4, 2, 1)

    def test_rejects_invalid_dimensions_and_unbounded_inputs(self):
        for values in ((0, 2, 1), (3, 2, 1), (2, 3, 1), (4098, 2, 1),
                       (2, 2, 0), (2, 2, 257), (True, 2, 1),
                       (4096, 4096, 3), (4.0, 2, 1)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                dimensions(*values)

    def cli(self):
        return subprocess.run(['python3', str(ROOT / 'debian/compare-decoder-pixels.py'),
                               '--reference', str(self.reference), '--candidate', str(self.candidate),
                               '--width', '4', '--height', '2', '--frames', '1'],
                              text=True, capture_output=True, timeout=5)

    def test_cli_emits_diagnostics_and_distinct_exit_statuses_without_writes(self):
        self.write(self.frame, self.frame)
        self.assertEqual(self.cli().returncode, 0)
        self.candidate.write_bytes(bytes(12))
        result = self.cli()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)['exact_hash_gate'], 'FAIL')
        self.assertEqual(self.reference.read_bytes(), self.frame)
        self.assertEqual(self.candidate.read_bytes(), bytes(12))
        self.candidate.write_bytes(b'')
        self.assertEqual(self.cli().returncode, 2)

    def test_fifo_is_rejected_without_waiting_for_a_writer(self):
        self.reference.write_bytes(self.frame)
        os.mkfifo(self.candidate)
        result = self.cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn('regular file', result.stderr)
