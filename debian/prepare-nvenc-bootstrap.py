#!/usr/bin/env python3
"""Compile/link a guarded NVENC DRM integration in isolated regular files only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import difflib
import json
from pathlib import Path
import shlex
import shutil
import subprocess

from shield_build.integrity import digest, verify_hashes
from shield_build.nvenc_bootstrap import sources

ROOT = Path(__file__).resolve().parents[1]
TEGRA = Path("drivers/gpu/drm/tegra")


def stage_sources(original, generated, output):
    tree = output / "source"
    shutil.copytree(original, tree)
    patches = []
    for name, text in generated.items():
        source = original / name
        before = source.read_text() if source.exists() else ""
        (tree / name).write_text(text)
        relative = str(TEGRA / name)
        patches.extend(difflib.unified_diff(before.splitlines(True), text.splitlines(True),
                                          fromfile="a/" + relative, tofile="b/" + relative))
    (output / "bootstrap-only.patch").write_text("".join(patches))


def compile_command(build, original, output, name):
    baseline_name = "nvdec.o" if name == "nvenc.o" else name
    saved = build / TEGRA / f".{baseline_name}.cmd"
    command = shlex.split(saved.read_text().splitlines()[0].split(" := ", 1)[1])
    original_file = (original / Path(baseline_name).with_suffix(".c")).resolve()
    original_object = str(TEGRA / baseline_name)
    if command.count(original_object) != 1:
        raise ValueError("Expected exactly one saved object path for " + baseline_name)
    source_count = 0
    for index, token in enumerate(command):
        if token.endswith(".c") and Path(token).resolve() == original_file:
            command[index] = str(output / "source" / Path(name).with_suffix(".c"))
            source_count += 1
        elif token == original_object:
            command[index] = str(output / "objects" / name)
        elif token.startswith("-Wp,-MMD,"):
            command[index] = f"-Wp,-MMD,{output / 'objects' / ('.' + name + '.d')}"
        elif token.startswith("-I/") and Path(token[2:]).resolve() == original:
            command[index] = f"-I{output / 'source'}"
        elif name == "nvenc.o" and token == '-DKBUILD_BASENAME="nvdec"':
            command[index] = '-DKBUILD_BASENAME="nvenc"'
    if source_count != 1:
        raise ValueError("Expected exactly one saved source path for " + baseline_name)
    command.insert(1, "-DCONFIG_DRM_TEGRA_NVENC_EXPERIMENTAL=1")
    return command


def compile_integration(build, original, output):
    for directory in ("objects", "logs"):
        (output / directory).mkdir()
    names = [Path(line).name for line in (build / TEGRA / "tegra-drm.mod").read_text().splitlines()]
    names.append("nvenc.o")

    def compile_object(name):
        command = compile_command(build, original, output, name)
        log_path = output / "logs" / f"{name}.log"
        with log_path.open("w") as log:
            result = subprocess.run(command, cwd=build, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(f"Compile failed for {name}. See {log_path}")
        return {"object": name, "command": command, "sha256": digest(output / "objects" / name)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        objects = list(pool.map(compile_object, names))
    aggregate = output / "tegra-drm-bootstrap.o"
    command = ["aarch64-linux-gnu-ld", "-EL", "-maarch64elf", "-z", "noexecstack",
               "--no-warn-rwx-segments", "-r", "-o", str(aggregate)]
    command.extend(str(output / "objects" / name) for name in names)
    with (output / "logs/link.log").open("w") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    return objects, aggregate


def main():
    default = ROOT / "build/nvenc-research/bootstrap-integration"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=default)
    output = parser.parse_args().output.resolve()
    if not output.is_relative_to(ROOT / "build") or output.exists():
        parser.error("A fresh output directory under build/ is required")

    candidate = ROOT / "build/decoder-research/kernel-candidate"
    original = (candidate / "source" / TEGRA).resolve(strict=True)
    proof = json.loads((candidate / "BUILD.json").read_text())
    draft_dir = ROOT / "build/nvenc-research/host-prototype"
    draft_proof = json.loads((draft_dir / "BUILD.json").read_text())
    verify_hashes(candidate, proof["files"], label="Preserved kernel artifact")
    verify_hashes(draft_dir, {"nvenc.c": draft_proof["source_sha256"]}, label="Draft source")
    generated = sources(original, (draft_dir / "nvenc.c").read_text())

    output.mkdir(parents=True)
    stage_sources(original, generated, output)
    objects, aggregate = compile_integration(candidate / "build", original, output)
    verify_hashes(candidate, proof["files"], label="Preserved kernel artifact")
    receipt = {
        "status": "PASS", "scope": "Host compile/link only; no module or boot image",
        "compiled_objects": len(objects), "objects": objects,
        "aggregate_sha256": digest(aggregate), "patch_sha256": digest(output / "bootstrap-only.patch"),
        "legacy_and_new_uapi_guarded": True, "probe_default": "disabled",
        "firmware_check_default": "disabled", "kconfig_default": "n", "dt_changed": False,
        "kernel_artifacts_preserved": True, "installed_or_activated": False,
    }
    (output / "BUILD.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({key: value for key, value in receipt.items() if key != "objects"}, indent=2))


if __name__ == "__main__":
    main()
