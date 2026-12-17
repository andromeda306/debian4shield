#!/usr/bin/env python3
"""Host-only layout checks against NVIDIA's pinned Tegra-era header."""
import hashlib
import json
from pathlib import Path
import subprocess

from shield_build.nvenc_buffers import h264_outputs, linear_input

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/nvenc-research'
HEADER = OUT / 'nvenc_drv-tegra-2021.h'
EXPECTED = 'c17cc68441d14f474396f7fe3b2ae3c46da73ec3fb1631f3b7ce7df9cdea40a1'


def main():
    if hashlib.sha256(HEADER.read_bytes()).hexdigest() != EXPECTED:
        raise SystemExit('Pinned NVIDIA header checksum mismatch')
    outputs = {}
    for name, compiler, runner in (
        ('native', 'g++', []),
        ('aarch64', 'aarch64-linux-gnu-g++', ['qemu-aarch64']),
    ):
        binary = OUT / ('nvenc-abi-' + name)
        command = [compiler, '-std=c++17', '-Wall', '-Werror', '-static',
                   '-I', str(OUT), str(ROOT / 'debian/nvenc-abi-check.cpp'),
                   '-o', str(binary)]
        subprocess.run(command, check=True)
        outputs[name] = subprocess.check_output(runner + [str(binary)], text=True)
    if outputs['native'] != outputs['aarch64']:
        raise SystemExit('Native and ARM64 layouts disagree')
    expected_descriptor = 'linear_input_130x74=' + linear_input(130, 74).descriptor().hex()
    if expected_descriptor not in outputs['native'].splitlines():
        raise SystemExit('Python surface descriptor differs from NVIDIA C structure')
    reconstruction = h264_outputs(256, 256).reconstruction.descriptor().hex()
    if 'reconstruction_256x256=' + reconstruction not in outputs['native'].splitlines():
        raise SystemExit('Python reconstruction descriptor differs from NVIDIA C structure')
    receipt = {'status': 'PASS', 'scope': 'Structure layout only; no hardware access',
               'header_sha256': EXPECTED, 'outputs': outputs,
               'firmware_abi_proven': False, 'encoding_tested': False}
    (OUT / 'ABI-CHECK.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
