"""Compare the fused Tegra P010 downscale with an independent planar average."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = r'''
#include "hevc/download.h"
#include <array>
#include <cassert>
#include <vector>

static unsigned sample(unsigned plane, unsigned x, unsigned y)
{
    return (plane * 337 + x * 127 + y * 39 + (x ^ y)) & 1023;
}

static size_t tiled_offset(unsigned pitch, unsigned x, unsigned y)
{
    return size_t(y / 16) * pitch * 16 + (x / 64) * 1024 +
           ((y % 16) / 8) * 512 + ((x % 64) / 32) * 256 +
           ((y % 8) / 2) * 64 + ((x % 32) / 16) * 32 + (y % 2) * 16 + x % 16;
}

int main()
{
    constexpr unsigned width = 288, height = 60;
    ShieldNv12Layout layout{};
    assert(shield_decoder_tiled_surface_layout(width * 2, height, 1, layout));
    std::vector<uint8_t> tiled(layout.bytes, 0xff);
    std::array<std::vector<uint8_t>, 3> output;
    uint8_t *planes[3];
    const int strides[] = {width + 14, width / 2 + 10, width / 2 + 22};
    for (unsigned p = 0; p < 3; ++p) {
        for (unsigned y = 0; y < (p ? height / 2 : height); ++y) {
            for (unsigned x = 0; x < (p ? width / 2 : width); ++x) {
                const unsigned x_byte = p ? x * 4 + (p - 1) * 2 : x * 2;
                const size_t offset = (p ? layout.chroma_offset : 0) +
                                      tiled_offset(layout.pitch, x_byte, y);
                const uint16_t value = (sample(p, x, y) << 6) | 63;
                std::memcpy(tiled.data() + offset, &value, 2);
            }
        }
        output[p].resize(strides[p] * (p ? height / 4 : height / 2), 0x9d);
        planes[p] = output[p].data();
    }
    auto run = [&](size_t size, unsigned pitch, const int steps[3]) {
        return shield_hevc_half_p010(tiled.data(), size, width, height, pitch, planes, steps);
    };
    const auto before = output;
    const int short_strides[] = {width, width / 2 - 1, width / 2};
    assert(!run(layout.bytes - 1, layout.pitch, strides));
    assert(!run(layout.bytes, layout.pitch + 256, strides));
    assert(!run(layout.bytes, layout.pitch, short_strides));
    assert(output == before);
    assert(run(layout.bytes, layout.pitch, strides));
    const auto scalar = output;
    for (auto &plane : output)
        std::fill(plane.begin(), plane.end(), 0x9d);
    ShieldHevcDownload downloader;
    assert(downloader.run_half(tiled.data(), tiled.size(), width, height, layout.pitch, planes, strides));
    assert(output == scalar);
    const uint8_t luma[] = {1, 2, 3, 4, 5, 6, 7, 8};
    const uint8_t chroma[] = {81, 82, 83, 84};
    const uint8_t combined[] = {1, 2, 3, 4, 5, 6, 7, 8, 81, 82, 83, 84};
    uint8_t copied[sizeof(combined)]{};
    assert(downloader.copy_planes(copied, luma, sizeof(luma), chroma, sizeof(chroma)));
    assert(std::memcmp(copied, combined, sizeof(combined)) == 0);
    for (unsigned p = 0; p < 3; ++p) {
        const unsigned w = p ? width / 4 : width / 2;
        for (unsigned y = 0; y < (p ? height / 4 : height / 2); ++y) {
            const auto *row = planes[p] + y * strides[p];
            for (unsigned x = 0; x < w; ++x) {
                uint16_t actual;
                std::memcpy(&actual, row + x * 2, 2);
                const unsigned expected = (sample(p, 2*x, 2*y) + sample(p, 2*x+1, 2*y) +
                                           sample(p, 2*x, 2*y+1) + sample(p, 2*x+1, 2*y+1) + 2) / 4;
                assert(actual == expected);
            }
            for (unsigned x = w * 2; x < unsigned(strides[p]); ++x)
                assert(row[x] == 0x9d);
        }
    }
}
'''


class HevcP010HalfTests(unittest.TestCase):
    def check_implementation(self, compiler, prefix):
        if not shutil.which(compiler) or (prefix and not shutil.which(prefix[0])):
            self.skipTest('required compiler or emulator is unavailable')
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / 'test.cpp'
            output = Path(temporary) / 'test'
            source.write_text(SOURCE)
            subprocess.run([compiler, '-std=c++17', '-O2', '-Wall', '-Wextra',
                            '-Werror', '-pthread', '-I', str(ROOT / 'debian'), str(source),
                            '-o', str(output)], check=True, timeout=30)
            subprocess.run([*prefix, str(output)], check=True, timeout=30)

    def test_scalar_box_average(self):
        self.check_implementation('c++', [])

    def test_arm64_box_average(self):
        self.check_implementation('aarch64-linux-gnu-g++',
                                  ['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu'])
