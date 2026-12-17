#!/usr/bin/env python3
"""Generate and compile a guarded, uninstalled Tegra210 Host1x NVENC draft.

This reuses the checked kernel's NVDEC/Falcon client plumbing to establish API
compilation feasibility. It does NOT establish NVENC hardware compatibility.
No kernel build, module, firmware or device tree is changed or installed.
"""
import hashlib
import json
from pathlib import Path
import re
import shlex
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def firmware_layout(data):
    if len(data) < 24:
        raise ValueError('Truncated Falcon firmware')
    magic, version, size, header, payload, payload_size = struct.unpack_from('<6I', data)
    if (magic != 0x10de or version != 1 or size != len(data) or
            header < 24 or header+16 > payload or payload+payload_size != size):
        raise ValueError('Invalid Falcon firmware envelope')
    code, code_size, section, section_size = struct.unpack_from('<4I', data, header)
    for offset, length in ((code, code_size), (section, section_size)):
        if not length or offset+length > payload_size or offset % 256 or length % 256:
            raise ValueError('Invalid Falcon firmware section')
    return {'format': version, 'bytes': size, 'payload_offset': payload,
            'payload_bytes': payload_size, 'code_offset': code, 'code_bytes': code_size,
            'data_offset': section, 'data_bytes': section_size}


def prototype(source):
    text = source.replace('NVDEC', 'NVENC').replace('nvdec', 'nvenc')
    start = text.index('#define NVIDIA_TEGRA_186_NVENC_FIRMWARE')
    end = text.index('static const struct of_device_id tegra_nvenc_of_match[]', start)
    text = text[:start]+text[end:]
    text, count = re.subn(r'static const struct of_device_id tegra_nvenc_of_match\[\] = \{.*?\n\};',
        'static const struct of_device_id tegra_nvenc_of_match[] = {\n'
        '\t{ .compatible = "nvidia,tegra210-nvenc", .data = &nvenc_t210_config },\n'
        '\t{ },\n};', text, count=1, flags=re.S)
    if count != 1:
        raise ValueError('Expected one compatible table')
    for soc in ('186', '194'):
        text, count = re.subn(r'#if IS_ENABLED\(CONFIG_ARCH_TEGRA_'+soc+
            r'_SOC\)\nMODULE_FIRMWARE\(NVIDIA_TEGRA_'+soc+r'_NVENC_FIRMWARE\);\n#endif', '', text)
        if count != 1:
            raise ValueError('Expected firmware table for '+soc)
    guard = '''
/* Host-only draft: never enable this on a device without separate review.
 * Engine registers, firmware bootstrap/power sequence and submission ABI
 * are not validated merely because shared Falcon plumbing compiles. */
static bool nvenc_enable_probe;
module_param(nvenc_enable_probe, bool, 0400);
MODULE_PARM_DESC(nvenc_enable_probe, "Unvalidated host-only NVENC draft; default off");

'''
    text = text.replace('struct nvenc_config {', guard+'struct nvenc_config {', 1)
    needle = '\t/* inherit DMA mask from host1x parent */'
    if text.count(needle) != 1:
        raise ValueError('Expected probe insertion point')
    text = text.replace(needle,
        '\tif (!nvenc_enable_probe)\n'
        '\t\treturn dev_err_probe(dev, -EOPNOTSUPP, "NVENC draft disabled; host-only prototype\\n");\n\n'+needle)
    # A valid channel is not an encoder API. Refuse both the legacy open path
    # and submission until memory/command validation is implemented and reviewed.
    start = text.index('static int nvenc_open_channel(')
    end = text.index('\nstatic void nvenc_close_channel(', start)
    text = text[:start]+'''static int nvenc_open_channel(struct tegra_drm_client *client,
                              struct tegra_drm_context *context)
{
    return -EOPNOTSUPP;
}

static int nvenc_submit_disabled(struct tegra_drm_context *context,
                                 struct drm_tegra_submit *args,
                                 struct drm_device *drm,
                                 struct drm_file *file)
{
    return -EOPNOTSUPP;
}
'''+text[end:]
    text = text.replace('.submit = tegra_drm_submit,', '.submit = nvenc_submit_disabled,')
    return text


def main():
    candidate = ROOT/'build/decoder-research/kernel-candidate'
    source, build = candidate/'source', candidate/'build'
    proof = json.loads((candidate/'BUILD.json').read_text())
    for name, expected in proof['files'].items():
        if digest(candidate/name) != expected:
            raise ValueError('Preserved kernel artifact changed: '+name)
    baseline = source/'drivers/gpu/drm/tegra/nvdec.c'
    firmware = ROOT/'build/decoder-research/firmware/nvidia/tegra210/nvenc.bin'
    manifest = json.loads((firmware.parents[2]/'MANIFEST.json').read_text())
    firmware_sha256 = manifest['files']['nvidia/tegra210/nvenc.bin']['sha256']
    if digest(firmware) != firmware_sha256:
        raise ValueError('NVENC firmware provenance mismatch')
    layout = firmware_layout(firmware.read_bytes())
    output = ROOT/'build/nvenc-research/host-prototype'
    output.mkdir(parents=True, exist_ok=False)
    draft = output/'nvenc.c'
    draft.write_text(prototype(baseline.read_text()))
    command_file = build/'drivers/gpu/drm/tegra/.nvdec.o.cmd'
    command = shlex.split(command_file.read_text().splitlines()[0].split(' := ', 1)[1])
    original_source = str(baseline)
    for i, token in enumerate(command):
        if token == original_source:
            command[i] = str(draft)
        elif token == 'drivers/gpu/drm/tegra/nvdec.o':
            command[i] = str(output/'nvenc.o')
        elif token.startswith('-Wp,-MMD,'):
            command[i] = '-Wp,-MMD,'+str(output/'nvenc.d')
    command.insert(1, '-I'+str(baseline.parent))
    (output/'COMPILE-COMMAND.json').write_text(json.dumps(command, indent=2)+'\n')
    compiled = subprocess.run(command, cwd=build, capture_output=True, text=True)
    (output/'compile.log').write_text(compiled.stdout+compiled.stderr)
    if compiled.returncode:
        raise RuntimeError('Draft compile failed; see '+str(output/'compile.log'))
    for name, expected in proof['files'].items():
        if digest(candidate/name) != expected:
            raise ValueError('Preserved kernel artifact mutated: '+name)
    result = {'status': 'PASS', 'scope': 'Host compile/API and firmware envelope only',
              'source_sha256': digest(draft), 'object_sha256': digest(output/'nvenc.o'),
              'firmware_sha256': firmware_sha256, 'firmware_layout': layout,
              'kernel_artifacts_preserved': True, 'probe_default': 'disabled',
              'legacy_channel_open': 'EOPNOTSUPP', 'legacy_submission': 'EOPNOTSUPP',
              'registered_or_installed': False, 'firmware_boot_verified': False,
              'encoder_command_abi_verified': False, 'hardware_encoding_verified': False}
    (output/'BUILD.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
