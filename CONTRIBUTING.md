# Contributing

This project targets Debian 13 ARM64 on external USB storage for the NVIDIA
Shield TV 2017, with a headless Jellyfin workload.

Read [AGENTS.md](AGENTS.md), the [current status](AGENT/STATUS.md) and the
[Debian instructions](debian/README.md) before changing build or deployment code.
Keep source pins, firmware provenance and kernel/module pairing explicit.

Run `bash debian/test.sh` for material changes. Distinguish source checks,
compilation, generic ARM64 VM tests and actual Shield hardware tests in reports.
Update the relevant handoff documents and append outcomes to DEBIAN_PORT.md.

Never commit private keys, device identifiers, raw private logs, downloaded
firmware or generated images. Retain license and copyright notices in reused
board-support code. Build and test tools must not implicitly flash a device or
write a physical disk.

Contributions are accepted under the project's MIT license, except changes to
patches or files derived from GPL/LGPL projects, which stay under that project's
license (see the License section of the README). Add an `SPDX-License-Identifier`
to new source files whose license differs from MIT.
