import importlib.util
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('nvenc_draft', ROOT/'debian/prepare-nvenc-prototype.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class NvencPrototypeTests(unittest.TestCase):
    def envelope(self):
        blob = bytearray(1536)
        struct.pack_into('<6I', blob, 0, 0x10de, 1, len(blob), 256, 512, 1024)
        struct.pack_into('<4I', blob, 256, 0, 256, 768, 256)
        return blob

    def test_sections_must_fit_exact_envelope_and_dma_alignment(self):
        blob = self.envelope()
        self.assertEqual(module.firmware_layout(blob)['data_offset'], 768)
        for offset, value in ((0, 0), (4, 2), (8, 1535), (12, 500),
                              (16, 0xfffffff0), (20, 1025),
                              (256, 1), (260, 0), (264, 1024), (268, 257)):
            invalid = bytearray(blob)
            struct.pack_into('<I', invalid, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                module.firmware_layout(invalid)
        for length in (0, 23, 256, 1535):
            with self.subTest(length=length), self.assertRaises(ValueError):
                module.firmware_layout(blob[:length])

    def test_prototype_only_matches_t210_and_refuses_legacy_submission(self):
        source = ROOT/'build/decoder-research/kernel-candidate/source/drivers/gpu/drm/tegra/nvdec.c'
        if not source.is_file():
            self.skipTest('Optional reviewed kernel source unavailable')
        text = module.prototype(source.read_text())
        self.assertIn('static bool nvenc_enable_probe;', text)
        guard = text.index('if (!nvenc_enable_probe)')
        self.assertLess(guard, text.index('dma_coerce_mask_and_coherent'))
        self.assertIn('nvidia,tegra210-nvenc', text)
        self.assertNotIn('nvidia,tegra186-nvenc', text)
        self.assertNotIn('nvidia,tegra194-nvenc', text)
        self.assertNotIn('nvidia,tegra234-nvenc', text)
        self.assertIn('.submit = nvenc_submit_disabled,', text)
        self.assertNotIn('.submit = tegra_drm_submit,', text)
