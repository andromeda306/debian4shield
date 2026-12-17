"""Runtime-only reuse and packaging retain their artifact trust checks."""
import importlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

builder = importlib.import_module("build-ffmpeg-hevc")
packager = importlib.import_module("prepare-hevc-runtime-addon")


class HevcBuildReuseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.base = self.root / "build/previous"
        self.paths = [
            self.base / "build/ffmpeg",
            self.base / "lib/libshield-hevc.so",
            self.root / "debian/hevc/runtime.h",
            self.root / "debian/hevc/runtime.cpp",
            self.root / "debian/ffmpeg/hevc_shield.inc",
        ]
        for path in self.paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"original")
        self.hashes = {str(path.relative_to(self.root)): builder.digest(path) for path in self.paths}
        self.write_receipt()

    def write_receipt(self, **fields):
        (self.base / "BUILD.json").write_text(json.dumps({"sha256": self.hashes, **fields}))

    def test_private_runtime_changes_allowed_but_parser_abi_and_binary_are_pinned(self):
        with patch.object(builder, "ROOT", self.root):
            self.paths[3].write_bytes(b"new implementation")
            self.assertEqual(builder.checked_reuse(self.base), self.base)
            for path in (self.paths[0], self.paths[1], self.paths[2], self.paths[4]):
                with self.subTest(path=path.name):
                    path.write_bytes(b"changed")
                    with self.assertRaisesRegex(ValueError, "Reuse input changed"):
                        builder.checked_reuse(self.base)
                    path.write_bytes(b"original")
            del self.hashes[str(self.paths[2].relative_to(self.root))]
            self.write_receipt()
            with self.assertRaisesRegex(ValueError, "Missing ABI"):
                builder.checked_reuse(self.base)

    def test_reuse_rejects_redirected_input(self):
        with tempfile.TemporaryDirectory() as outside, patch.object(builder, "ROOT", self.root):
            target = Path(outside) / "runtime.cpp"
            target.write_bytes(b"original")
            self.paths[3].unlink()
            self.paths[3].symlink_to(target)
            with self.assertRaisesRegex(ValueError, "Invalid Reuse input path"):
                builder.checked_reuse(self.base)

    def test_packaging_requires_both_artifacts_in_build_receipt(self):
        with patch.object(packager, "ROOT", self.root):
            del self.hashes[str(self.paths[1].relative_to(self.root))]
            self.write_receipt()
            with self.assertRaisesRegex(ValueError, "receipt is missing.*libshield-hevc"):
                packager.checked_inputs(self.base)
