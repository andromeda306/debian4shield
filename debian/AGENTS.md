# Debian layer instructions

Read the repository-root AGENTS.md and AGENT/ handoff first.

- Keep all automatic operations local to source/build output. No adb, Fastboot,
  physical block-device writes, or upstream installation-script invocation.
- Never bake login/private SSH keys or host keys into rootfs artifacts. The user
  requested an accessible initial image: documented temporary console/SSH password
  is authorized for bring-up. Production key-only mode must fail closed without
  a separately supplied key. Do not conflate these modes in tests or release notes.
- Preserve numeric owners/modes. Use signed APT repositories and stage modules
  from the matching kernel build. Early XUSB firmware and root-critical built-ins
  must be verified, not assumed from a defconfig.
- Keep Jellyfin startup free-space headroom; at least 4 GiB initial image and
  more than 2 GiB free. The first live test caught this requirement.
- Run `debian/test.sh` after material code changes. Use a disposable generic
  ARM64 VM for userspace checks; label Shield hardware behavior unverified.
- Update AGENT/STATUS.md, TESTS.md, relevant decisions and DEBIAN_PORT.md with
  failures as well as passes. Do not claim service readiness from active state
  alone: require the HTTP/API response after initial migrations.
