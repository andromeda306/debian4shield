> Current correction: the optional TMP451 is now disabled/unprobed, with no
> forced-range property. Earlier exported builds enabled it prematurely; retire
> them for further tests. See SHUTDOWN_REVIEW.md and TERMINAL_BOOT.md.

# a04 board and boot-header review

2026-11-06. Result: **source-reviewed a04 candidate prepared; physical execution
is unverified**. This completes the host-side review, not hardware acceptance.

## Evidence

- Previously recorded native Windows Fastboot DTB name is
  tegra210-darcy-p2894-0050-a04-00.dtb.
- The authenticated matching 9.2.4 OTA contains stock a04 and a08 board DTBs.
  Their decompiled properties each match the corresponding official 9.2.1
  reference apart from the build timestamp. Earlier reference work therefore
  applies to this installed-version package too.
- The principal board delta is external thermal sensing and downstream
  thermal/DVFS mappings. The sensor called tegra_nct72 in NVIDIA source actually
  has compatible **ti,tmp451** at I2C 0x7000c000, address 0x4c, with a 1.8 V
  max77620 SD3 supply. It is enabled on a04 and disabled on a08.
- Selected regulator voltage/boot-state comparisons found no differences.
  Many raw DTB differences are phandle renumbering, not changed hardware. The
  full raw and diagnostic classified comparisons are in ignored
  build/ota-analysis/stock-9.2.4/board-dtbs/. Classification is not a substitute
  for binding-aware review of every legacy NVIDIA property.
- Stock a08 adds an early serial console/stdout selection; the project already
  supplies its own earlycon/HDMI boot arguments. It does not imply accessible
  physical UART pins on this Shield.

## Candidate changes

debian/dts/darcy-a04-system.dts reuses the project's common mainline wiring and
sets the correct a04 model/compatible. It defines the stock-described TMP451
using mainline supply/channel bindings, but now leaves it disabled. The forced
extended-range request was removed after reviewing alarm-limit semantics.
It does not copy vendor-only shutdown-limit, conv-rate, misspelled extended-rage
or downstream DVFS/cooling tables. Future monitoring would use polling after actual chip-state validation;
the unvalidated vendor ALERT GPIO setup is not copied.

Existing CPU/GPU/memory SoC sensing, CPU-based fan curve, hardware throttle,
critical trips and userspace thermal guard remain in place. The external sensor
remains in its firmware/hardware state and is not probed by this candidate. Actual fan/polarity,
sensor readings, bus probing and thermal response still require a controlled
physical test before load. TMP451 has no new emergency action configured here.

The existing kernel already builds LM90 as a module, supports ti,tmp451, and the
unchanged USB filesystem contains that exact matching lm90.ko. udev can request
it from the device's modalias; real module binding must be checked after boot.
No kernel or rootfs rebuild is needed for this DTB-only change. a04 Wi-Fi board
firmware aliases are already present in the USB image, alongside a08 aliases.

U-Boot's local compatible label is also changed through a Debian-only extra
patch. Its board code does not branch on the previous a08 label; it reports
the actual cboot-provided board path, uses cboot memory/carveouts, and derives
the EMC table from the hardware RAM code. The existing bounds and fail-closed
table conversion remain. Memory stays at its initial rate; no 1600 MHz change
or other clock/voltage tuning was enabled.

## Header alignment

The Debian profile now explicitly matches authenticated stock recovery:
header v1, page 2048, Android 11.0.0 / wrapper patch field 2026-01, base 0,
kernel offset 0x00991680, ramdisk offset 0x01989680, tags offset 0x00989780.
The patch field describes wrapper compatibility, not a claim that mainline Linux
has Android's patch contents. Upstream default config remains unchanged.

Compiled probe and system wrappers are checked against the actual stock header,
including all load addresses, second-stage fields, page/header version and
encoded OS/date. Kernel/ramdisk sizes differ by design. Both fit the confirmed
25.5 MiB partition and 32 MiB download limits. This proves byte layout, not
cboot's acceptance of custom U-Boot on this particular unit.

## Local validation and remaining first-boot checks

U-Boot rebuilt; its existing safety invariants pass (environment nowhere,
required boot command, disabled networking/EFI/storage writes/GPU driver).
The system DTB compiles; tests check a04 identity, TMP451, retained SoC fan
mapping, matching module presence and early firmware. All 19 tests pass.
Kernel, modules and USB root remain the previously VM-tested versions.

Pre-a04 boot artifacts are preserved under build/pre-a04 and the earlier release.
The new reviewable bundle includes matching stock recovery and a staged manual
rollback procedure. Fastboot write permission remains unproven on this unit.
After explicit unlock/reset approval, review the diagnostic U-Boot report before
approving a Linux recovery-slot write. Stop on an unexpected board/RAM layout,
CRC mismatch or failed flash. Do not flash Android's internal DTB partition.
