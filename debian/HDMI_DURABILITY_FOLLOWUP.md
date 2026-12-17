# HDMI and external-root durability follow-up

2026-11-18, physical dev3 appliance, kernel `7.3.3-shield-vic-test`.

The user observed the green LED go out without pulling power, then manually
started Debian. Services and networking returned. This establishes physical
poweroff/startup once, not unattended Linux boot selection or durable writes.
The kernel replayed ext4's journal before fsck reported clean. Do not describe
that fsck result as proof of a clean previous unmount.

## Journal evidence

Three closed journals fail both Shield and independent host verification.
Current and newly rotated system/user journals verify. The failing system/user
objects have zero-filled tails; incomplete persistence is a hypothesis, not a
proven USB, kernel, RAM or GPU fault. No new kernel USB I/O error was observed.
Three fsynced 8 MiB patterns passed cache-bypassing O_DIRECT file readback on the
external root in 28.25 seconds; scratch removed. This is a small online check,
not full-media capacity/health or power-loss certification.

A 1 MiB mode0600 canary remains at
`/var/lib/shield-diagnostics/powercycle-canary.bin`. Expected hash and hashes of
closed journals are private in
`build/live-dev3-20261118/next-powercycle-baseline.json`. Compare after the next
separately approved power cycle, together with boot fsck/replay messages and
journal verification. Preserve files before rotation/cleanup; never delete the
old corrupt archives to make verification appear green.

The shutdown capture and late hook lacked executable bits in dev3. Source and
live modes are now0755; actual package-extraction regression checks both. Manual
capture ran successfully and fsynced its bounded output. This fixes missing
evidence, not the unexplained journal damage. The immutable deployed release is
unchanged; future builds include the correction.

## HDMI lead and isolated candidate

Both native display controllers are disabled in the reviewed decoder/VIC
profile. Simpledrm initially displays the firmware framebuffer. The live DRM
state has no active native HDMI CRTC; framebuffer unblank0 did not restore the
user's signal. Cable replug cannot be assumed to restore firmware scanout.

The exact matching source, `drivers/gpu/drm/tegra/sor.c`, reparents the output
clock to `clk_safe` in `tegra_sor_probe`, then resumes/suspends the SOR client
while registering its pad clock. This can disturb bootloader display state even
with the DCs disabled. It is a source-backed causal lead, not yet a hardware
proof. The warning about missing output heads is consistent with absent DCs.
Do not load Nouveau, unbind a shared DRM device, or write display clocks live.

An optional `supported-vic-bootfb-test` profile inherits the reviewed VIC server
and disables both SOR nodes (SOR0 was already disabled). Its compiled tree
changes only SOR1 status. Kernel, initramfs and U-Boot bytes match the preserved
server payload; root/PMIC/NVDEC/VIC settings are unchanged. This aims to preserve
early framebuffer output; it does not implement native KMS, EDID or hotplug.
HDMI audio is unchanged so its possible contribution remains a separate lead.

Build locally, using the configured local host tools on PATH:

```bash
bash debian/build-boot.sh supported-vic-bootfb-test
```

Candidate: `build/boot-uboot-darcy-supported-vic-bootfb-test.img`, 12,732,416 bytes,
SHA256 `97411737c5ed0509401eeaf47e8a3a3103952646a1732d52cacc52231a710145`.
Receipt: `build/live-dev3-20261118/BOOTFB-PAYLOAD-CHECK.json`.
This is local compilation/structure validation only; hardware testing PENDING.
No USB rewrite or module change is needed for this candidate. Recovery-only
flashing and another shutdown require explicit user approval and native Windows
execution; keep the existing `boot-hevc-server.img` as Linux rollback. Never
flash a DTB partition or change Android/internal userdata.

Attended acceptance: visible local console survives systemd and several minutes
idle; SSH/Jellyfin/thermal guard healthy; bounded HEVC regression passes; no new
GPU/display faults. If it fails, retain logs and restore the preserved server
payload through the separately approved recovery-only procedure.

## Attended result — 2026-11-18

PASS HDMI preservation: user reports the candidate fixed signal loss; SSH
confirms disabled SOR nodes and unchanged kernel. Services healthy, bounded
Main10 NVDEC/VIC288frames26.136fps/43.5C PASS. Native KMS/hotplug and repeated
cold boots remain separate tests.

Storage comparison: canary and all five previously closed journal hashes
unchanged. However two journals active at shutdown are newly damaged and ext4
replayed again. Shutdown durability remains unresolved despite the display fix.
Private new-archive preservation:bootfb-new-damaged-journals.tar in current QA
directory. No further reboot/poweroff performed by agent.

## 2026-11-23 — storage shutdown review

A read-only SSH check found the Shield still on the November 18 boot after
more than five days. Jellyfin, the web console and thermal guard were active
with zero restarts. Root had 2.6 GiB available and the 1 MiB canary matched
its recorded SHA-256. The retained logs had the known startup ext4 replay and
journal corruption messages and no later matches for the queried storage errors.
This was one observation of an uninterrupted boot.

The running USB root reports `write through` in
`/sys/block/sda/queue/write_cache`. The kernel boot log says it **assumed**
write-through. In the reviewed kernel source, `sd_shutdown()` sends
SYNCHRONIZE CACHE only if the device is runtime-active, media is present and
write caching is reported. `kernel_power_off()` calls device shutdown before
the final power-off handler. An absent SCSI cache-sync message is therefore
expected for this reported mode and does not show that the PMIC cut power early.
The device's actual persistence behavior is still unknown.

For the next approved attended check:

1. Keep the existing root as a rollback. Capture the current build/kernel,
   boot ID, root disk/USB transport, reported cache mode and canary checksum.
   Save the closed journal hashes and any damage already present.
2. Record HDMI continuously from the poweroff command until the LED goes out.
   Look for root remount read-only, the Shield late shutdown hook with root
   `ro`, final sync and `Power down`. Note the last line if any are absent.
   There is no requirement to see a SCSI cache-sync line on write-through media.
3. On restart, preserve live/previous journal evidence before any cleanup.
   Check whether the kernel replayed ext4, confirm the canary and carried-over
   closed hashes, and look for newly damaged journal files. Record physical
   LED-off separately from clean teardown and persistence.
4. If replay or new corruption repeats, compare a spare USB SSD using the same
   root image, payload, USB port and comparable workload. Back up the target
   first and obtain separate approval for imaging and power cycles. Keep the
   first boot of a fresh image apart from its subsequent shutdown checks.

A successful durability cycle requires a clean next boot without ext4 replay
or new journal damage and matching retained checksums. If the console stops
before the final sync, record where it stops and investigate teardown first.
If only the stick fails with the same visible teardown sequence, prioritize
media/bridge diagnosis. Leave cache settings and PMIC timing alone until the
control test provides evidence for a change.
