#!/usr/bin/env python3
"""Read-only upstream version/EOL report. Never installs or changes pins."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import re
import urllib.request

ROOT = Path(__file__).resolve().parent.parent


def fetch(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fail-on-outdated", action="store_true")
    parser.add_argument("--kernel-source", type=Path, default=ROOT / "vendor/linux")
    args = parser.parse_args()
    lock = json.loads((ROOT / "debian/web-console/dependencies.lock.json").read_text())
    urls = {p["name"]: f'https://pypi.org/pypi/{p["name"]}/json' for p in lock["wheels"]}
    urls.update(ghostty="https://registry.npmjs.org/ghostty-web/latest", kernel="https://www.kernel.org/releases.json")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {name: pool.submit(fetch, url) for name, url in urls.items()}
        data = {name: future.result() for name, future in futures.items()}
    dependencies = [{"name": p["name"], "locked": p["version"], "latest": data[p["name"]]["info"]["version"]}
                    for p in lock["wheels"]]
    dependencies.append({"name": "ghostty-web", "locked": lock["ghostty_web"]["version"], "latest": data["ghostty"]["version"]})
    for entry in dependencies:
        entry["update_available"] = entry["locked"] != entry["latest"]
    makefile = (args.kernel_source / "Makefile").read_text()
    version = ".".join(re.search(r"^" + key + r"\s*=\s*(\d+)", makefile, re.M)[1]
                       for key in ["VERSION", "PATCHLEVEL", "SUBLEVEL"])
    branch = ".".join(version.split(".")[:2])
    releases = data["kernel"]["releases"]
    current = next((r for r in releases if r["version"].startswith(branch + ".")), None)
    report = {"dependencies": dependencies,
              "kernel": {"baseline": version, "branch_eol": current.get("iseol") if current else None,
                         "latest_stable": next(r["version"] for r in releases if r["moniker"] == "stable" and not r.get("iseol"))},
              "policy": "Debian trixie + trixie-updates + trixie-security; no sid/testing or automatic boot updates",
              "note": "Version check is not a vulnerability scan or hardware compatibility test"}
    print(json.dumps(report, indent=2))
    if args.fail_on_outdated and (any(p["update_available"] for p in dependencies) or not current or current.get("iseol")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
