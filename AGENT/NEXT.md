# Remaining work — 25 November 2026

[Current status](STATUS.md) · [Acceptance evidence](LATEST_BUILD_ACCEPTANCE.md) · [Appliance roadmap](APPLIANCE_TASKS.md)

## First hardware encoder output

- [x] Boot the isolated NVENC readiness image on the Shield, observe firmware
  idle and runtime suspend, and restore the Debian recovery image. The
  restored system responded to the Jellyfin public API.
- [x] Replay the four creation and feed-time tables, and cross-check the
  14 encoder methods and 10 address methods for one 256×256 IDR with the host
  range checks. Exercise the bitstream and completion checker on a CPU fixture.
- [x] Replay the picture header and constant-QP state for the fixed IDR.
  Cross-check the full Baseline 4:2:0 setup and the vendor's output limit.
- [x] Generate the 42-word Falcon command body and verify its encoding
  against the vendor method packers with synthetic address bindings.
- [x] Validate the vendor syncpoint setup and assemble a 44-word offline
  gather. Reject wrong DMA directions, bad ranges, overlapping guard pages
  and the reserved syncpoint.
- [x] Compile and stage a RAM-only Falcon reset/restart check while
  holding a runtime PM reference and acquiring the CAR reset only as needed.
- [x] Stage the fixed 256×256 frame, picture setup and capture checker.
  Prove that the software decoder accepts the reference window and rejects
  out-of-bounds completion and swapped chroma.
- [x] Implement the fixed-frame Tegra IOMMU preflight. Compile and bundle
  the eight guarded allocations with the Falcon reset/restart diagnostic.
- [x] Trace the vendor V4L2/NvMMLite path to selector 0 by default and 1
  when the optional attribute is enabled.
- [x] Load the fixed fixture and construct the 44-word gather inside the
  driver using the allocated IOVAs and syncpoint. Compare it with the
  vendor replay. No separate attended session is needed for this step.
- [x] Verify reset/restart and the guarded IOMMU mapping preflight in
  one attended recovery session. The operator reported the fixed-IDR
  preparation PASS line. SSH verified the restored USB rescue image
  prefix in SOS and the normal eMMC boot.
- [x] Stage a recovery-only submission bundle. The kernel-owned Host1x
  gather is limited to one job, with DMA cache synchronization, guarded DMA
  mappings and both userspace channel APIs closed. The bundle includes the
  proven USB rescue image for SOS restore.
- [x] Run the one-frame LAN diagnostic on the Shield. Host1x timed out
  after submission. Syncpoint 1 stayed at zero and the job was cancelled.
- [x] Verify the restored USB rescue prefix in SOS and the normal eMMC
  boot with Jellyfin HTTP 200.
- [x] Stage an immediate-increment Host1x control job that gates the full
  frame. It reports separate physical counters for transport and encode.
- [x] Run the Host1x transport retry on the Shield. The immediate control
  increment passed. The NVENC-class IDR job timed out at count 1, target 2.
- [x] Verify the second SOS restore and normal eMMC boot with Jellyfin
  HTTP 200.
- [x] Stage a four-word NVENC-class control using the frame's syncpoint
  setup followed by an immediate increment. Add a bounded Falcon register
  snapshot before reset and a guarded status summary after IDR timeout.
- [x] Boot the class retry on the Shield. The final photo shows INCOMPLETE.
- [x] Restore USB rescue after the class retry. Pinned SSH verified the
  rescue image prefix, normal eMMC boot and Jellyfin health.
- [x] Stage failed-run LAN log capture and HDMI summary in the log retry.
- [x] Boot the log retry and collect the physical failure log. Both
  controls passed and firmware wrote IDR status with errors 0x2. The
  completion syncpoint stayed at 2 of 3.
- [x] Verify rescue restoration, normal eMMC boot and Jellyfin readiness
  after the log retry.
- [x] Replay the vendor flush completion command and identify the firmware
  error field separately from low status 2.
- [ ] Verify the OP_DONE retry on the Shield. Require one physical
  increment, bounded frame capture, and independent software decode.
  Record the syncpoint, valid bounded completion and runtime suspend.
  Prefer the staged wired LAN download `nvenc-idr.bin`. A marked FAT32
  export remains available. Independently decode
  the result and compare its planes to the synthetic source. Restore SOS and
  verify Jellyfin health on the normal eMMC boot.
  [Attended procedure](../debian/NVENC_READINESS.md#one-fixed-idr-submission)
- [x] First hardware IDR decoded (41.9/50.6/50.4 dB). Eight repeated IDRs
  without reset are deterministic at a median of 423 µs per frame.
- [x] Size output from the completion bit count (exact). The 28-way slicing is
  the vendor `max_slice_size` of 256; the whole-buffer limit gives one slice.
  Varied input and QP 20/28/36 IDRs decode with the expected trends.
- [x] First hardware P frames (session2): valid non-reference P slices that
  decode after their IDR at about 37.7 dB Y.
- [ ] Make P prediction effective. The P frames are IDR-sized and their slices
  start intra. Check the 0x100 reference base and its reconstruction layout, the
  ME predictor pair, and the `md_control`/`me_control` settings, on the host first.
- [ ] Confirm SOS restore and eMMC/Jellyfin health after the session2 run.
- [ ] Once the first frame passes, add repeated H.264 frames and prove timing,
  syncpoints, rate control and repeatability before integrating with Jellyfin.
  Evaluate HEVC encoding separately.

[Replay details and commands](../debian/NVENC_RESEARCH.md)

## Appliance and playback

1. **Fresh appliance setup.** Finish the Jellyfin wizard, register the
   intended media storage and confirm that access works after startup.
2. **Shutdown durability.** The active eMMC deployment passed one reboot
   and two attended cold cycles. Preserve the earlier USB journal evidence
   for any later storage comparison.
   [Durability follow-up](../debian/HDMI_DURABILITY_FOLLOWUP.md)
3. **Client, media and Wi-Fi.** Verify Android TV visual playback, A/V sync,
   subtitles and seeks. Test SSD registration, Samba write and unplug behavior.
   Correct the generic Wi-Fi MAC and verify association and fallback.
4. **Soak.** The 24-hour eMMC service baseline is running. First sample
   healthy. Inspect the full receipt after the window completes. Jellyfin
   was still at first-run setup when monitoring began. Use the extended
   storage checks for the 72-hour run on the configured server.
5. **SDR and HDR.** Keep the accepted Main8/Main10 SDR and Direct Play paths.
   Finish longer and varied 24/30 fps HDR titles, independent color checks,
   custom HEVC scaling-list coverage and opt-in Android TV playback.
6. **CI and lifecycle.** Isolated image CI passed locally. Hosted Actions
   are paused. Verify the private input release and artifact upload once
   workflows resume. [CI setup](../debian/CI.md)
   Close C1/C2/C8 source, licensing and support gaps. Finish C3 ownership
   remapping and restore activation. C4/C5 passed signed installation, full
   appliance boots and Jellyfin health-gated rollback and confirmation in
   one QEMU instance. Rehearse a real Jellyfin version/schema migration,
   watchdog-driven rollback and interruption during a slot write before
   moving to a paired-kernel eMMC layout.
7. **Internal eMMC deployment.** PASS USB-free normal boot, an ordinary
   reboot, two attended cold starts, and tested USB rescue in SOS.
   Finish fresh appliance setup and soak. Prototype signed internal
   image updates with rollback and state preservation separately.
   [Internal storage and updates](../debian/INTERNAL_STORAGE.md)

Keep the running Shield available. Recovery flashing, shutdown and reboot
trials, physical disk writes and internal storage changes require explicit
approval. See [RECOVERY.md](RECOVERY.md) before scheduling any hardware work.

For the console presentation check, pair the staged eMMC boot payload with
the Debian Terminus font setup at the next approved maintenance window.
Check early messages, the tty1 login prompt, and the journal. Keep the
validated USB rescue available. [Boot console](../debian/APPLIANCE_BUILD.md#boot-console)
