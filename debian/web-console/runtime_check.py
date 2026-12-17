"""Fail clearly on ABI/version drift instead of silently using system modules."""
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import hashlib


def verify_runtime():
    root = Path(__file__).resolve().parent
    lock = json.loads((root / "dependencies.lock.json").read_text())
    if platform.machine() != lock["architecture"] or platform.python_version_tuple()[:2] != tuple(lock["python"].split(".")):
        raise RuntimeError("Console runtime ABI changed; rebuild its locked ARM64 wheels before deployment")
    runtime = root / "python"
    versions = {}
    for package in lock["wheels"]:
        distribution = importlib.metadata.distribution(package["name"])
        if distribution.version != package["version"] or not Path(distribution.locate_file("")).resolve().is_relative_to(runtime):
            raise RuntimeError("Console dependency drift: " + package["name"])
        versions[package["name"]] = distribution.version
    return versions


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root / "python"))
    for name, expected in json.loads((root / "FILES-SHA256.json").read_text()).items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise RuntimeError("Console file integrity mismatch: " + name)
    print(json.dumps(verify_runtime(), sort_keys=True))
