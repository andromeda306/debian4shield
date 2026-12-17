"""Same release name must not allow stale modules after a config/kernel change."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("module_stage_check", ROOT / "debian/check-module-stage.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class ModuleStageTests(unittest.TestCase):
    def test_same_release_with_different_config_or_kernel_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build, stage = root / "build", root / "stage"
            (build / "include/config").mkdir(parents=True)
            (build / "arch/arm64/boot").mkdir(parents=True)
            stage.mkdir()
            (build / "include/config/kernel.release").write_text("7.3.3-shield-candidate\n")
            config = build / ".config"
            image = build / "arch/arm64/boot/Image.gz"
            config.write_bytes(b"CONFIG_EXAMPLE=y\n")
            image.write_bytes(b"kernel-A")
            metadata = {"kernel_release": "7.3.3-shield-candidate",
                        "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
                        "kernel_image_sha256": hashlib.sha256(image.read_bytes()).hexdigest()}
            (stage / "BUILD-METADATA.json").write_text(json.dumps(metadata))
            checker.validate(stage, build)
            config.write_bytes(b"CONFIG_EXAMPLE=n\n")
            with self.assertRaises(ValueError):
                checker.validate(stage, build)
            config.write_bytes(b"CONFIG_EXAMPLE=y\n")
            image.write_bytes(b"kernel-B")
            with self.assertRaises(ValueError):
                checker.validate(stage, build)
