"""Malformed recovery patches must fail before producing restoration bytes."""
import bz2
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location(
    "reconstruct", Path(__file__).resolve().parents[1] / "reconstruct-recovery.py"
)
RECOVERY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RECOVERY)


def number(value):
    return value.to_bytes(8, "little")


class RecoveryPatchTests(unittest.TestCase):
    def test_small_patch_and_truncated_streams(self):
        # Independent known answer: add 1 to the middle byte and append '!'.
        control = bz2.compress(number(3) + number(1) + number(0))
        diff = bz2.compress(bytes([0, 1, 0]))
        extra = bz2.compress(b"!")
        patch = b"BSDIFF40" + number(len(control)) + number(len(diff)) + number(4)
        patch += control + diff + extra
        self.assertEqual(RECOVERY.apply_bsdiff(b"abc", patch, 4), b"acc!")
        for broken in (patch[:7], patch[:-1], patch[:32], patch[:16]):
            with self.subTest(length=len(broken)), self.assertRaises((ValueError, OSError, EOFError)):
                RECOVERY.apply_bsdiff(b"abc", broken, 4)
        with self.assertRaises(ValueError):
            RECOVERY.apply_bsdiff(b"abc", patch, 5)

    def test_unbounded_output_is_rejected(self):
        patch = b"BSDIFF40" + number(0) + number(0) + number(RECOVERY.MAX_IMAGE + 1)
        with self.assertRaises(ValueError):
            RECOVERY.apply_bsdiff(b"", patch, RECOVERY.MAX_IMAGE + 1)


if __name__ == "__main__":
    unittest.main()
