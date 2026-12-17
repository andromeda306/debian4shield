# Agent instructions: Debian Shield port

This repository's active objective is **Debian 13 ARM64 on external USB storage
for a headless Jellyfin server**, with Debian userspace.

## Start here

Read these before acting:

1. `AGENT/STATUS.md` — current state and what is actually verified.
2. `AGENT/RECOVERY.md` — device modification blocker and safety constraints.
3. `AGENT/NEXT.md` — outstanding work in priority order.
4. `AGENT/ASSUMPTIONS.md`, `AGENT/DECISIONS.md` and `AGENT/TESTS.md` — rationale and evidence.
5. `DEBIAN_PORT.md` — chronological implementation/command log.

Use `AGENT/RUNBOOK.md` and `debian/README.md` for commands. Inspect scripts before
running them. Initial upstream documentation describes an Arch workflow and
must not be followed as the Debian installation procedure.

## Authorization and safety

- The user authorized local preparation, source/build work, and local tests.
  Continue reversible work without repeatedly asking for permission.
- Do not unlock, flash, repartition, erase, or write a physical USB disk without
  explicit user approval for that action. Recovery must be established before
  unlocking/flashing even if the Debian root is on USB.
- Never flash DTB, bootloader, BCT, TOS, EKS, staging blobs, or partition tables.
  Never install into internal userdata. Unlocking itself factory-resets Android.
- Do not run `fastboot boot`; upstream reports a freeze. Recovery-slot testing
  is experimental. Never relock with custom images installed.
- Device Fastboot runs in native Windows PowerShell or on a native Linux host
  (read-only Linux Fastboot queries verified 17 Dec 2026). Do not assume WSL USB
  passthrough. The user has unlocked/flashed recovery under specific approvals;
  the agent does not launch Windows device tools. Authorized live SSH diagnosis,
  OS fixes and bounded media tests are documented in the current handoff.
- Stock Android is 9.2.4; repository recovery defaults are 9.1.1. Public 9.2.1
  recovery is not approved for restoring this device. Exact 9.2.4 stock material
  has since been authenticated through the installed OTA key; see STOCK_RECOVERY.
  Do not run flash-all or sideload the full OTA.
- Never bake SSH private/login keys into reusable images. The user subsequently
  requested easy access for the **initial bring-up image**, allowing a documented
  temporary password for console/SSH. Keep a separate production key-only option.
  Host keys and machine identity remain generated uniquely on first boot.

## Implementation and verification

- Keep Shield-specific hardware support; isolate Debian changes under `debian/`.
- External root is `PARTLABEL=darcy-root`. Use Debian userspace.
- Test locally with the framework, real filesystem images and disposable VMs
  where possible. No test may use a physical disk or Shield implicitly.
- Distinguish source checks, compilation, filesystem validation, generic ARM64
  VM testing, and Shield hardware testing. None substitutes for the next.
- Keep kernel and modules from the same build. Do not use upstream update or
  install scripts for Debian without inspection and deliberate adaptation.
- Require evidence for each payload: the current terminal image has physical
  USB root/Ethernet evidence; new images, hardware video acceleration and
  unattended crash recovery retain separate acceptance gates.
- Actual Fastboot DTB name is **p2894-0050-a04**, not the project's a08. Assess
  downstream DTS differences; use the separately reviewed Debian a04 profiles.
  Headless boot, attended Nouveau rendering and the separate decoder kernel
  have run on hardware. Current packaged Main8/Main10 SDR HEVC NVDEC/VIC and
  actual Jellyfin HLS have finite hardware acceptance; x264 encoding remains
  on the CPU. The SOR-isolated bootfb profile restores local HDMI. Full codec
  conformance, HDR tone mapping, hardware encoding and production durability
  remain open. See AGENT/LATEST_BUILD_ACCEPTANCE.md and AGENT/CURRENT_GPU.md.
  Shutdown write durability is the immediate blocker: ext4 replay and damaged
  active journals recur despite physical poweroff. Preserve evidence; a clean
  fsck result after replay does not prove clean previous unmount.
- Jellyfin requires at least 2 GiB free at startup on the tested version. The
  image builder now defaults to at least 4 GiB and reserves headroom. Grow ext4
  to the deployment partition size and monitor free space.

## Persistent handoff

After meaningful changes or tests, update `AGENT/STATUS.md`, `AGENT/TESTS.md`
and the relevant decision/recovery/next file. Append concrete commands, outcomes
and failures to `DEBIAN_PORT.md`. Use explicit pass/fail/pending labels; record
the exact artifact or configuration tested. Never call an incomplete build or
a generic-kernel VM result Shield-boot verified. Do not commit private keys,
device identifiers, downloaded firmware, images, or raw private logs.
