# Second-pass boot failure review — 2026-11-07

## Revised conclusion

USB root mount and systemd startup are established; physical shutdown is not.
Treat display loss, loss of network, hang/reset and true poweroff as separate
observations until logs or measured power/reset evidence connect them. Do not
promote the TMP451 hypothesis to a diagnosis. No new payload/USB/device changes
were made in this review; prior terminal ZIP remains unchanged.

## Upstream leads recovered

Read archived legacy notes sections First Linux boot, First boot of the installed system,
HDMI/tegra-drm and CPU power management, plus the archived timeline and installation notes.
Upstream had a black screen with a fully booted system; its decisive evidence
was the SSD journal read on another Linux machine. It explicitly records blind
typing as a mistake. Its Ethernet was initialized without a cable, so that
record does not establish our physical-link behavior. Its watchdog handover
worked on its board, which supports the design but does not prove ours.

Our compiled terminal DTB retains the SOR powergate deletion, absence of SOR1
power-domains, HDMI always-on rail in inherited source, and ignore-unused flags.
Those upstream fixes were not simply omitted. tegra_drm is refused by the kernel,
so host1x's soft dependency cannot silently bypass the kernel blacklist. The
repeated blacklist messages are not themselves fatal errors.

## Additional leads

1. HDMI audio is still enabled in the terminal DTB. snd-hda-tegra resets HDA,
   HDA2HDMI and HDA2CODEC_2X and manages their clocks; this block is in the SOR
   domain on Tegra210. Thus GPU-off is not a fully passive display test. A
   temporary HDA-disabled DTB is a reasonable later single-variable comparison,
   but no source or capture proves HDA blanks this unit, and it would not by
   itself explain lost Ethernet. CONFIG_SND_HDA_POWER_SAVE_DEFAULT=0, so a
   presumed default one-second audio powersave timeout is not established.
2. PSCI CPU idle is enabled and cpuidle.off=1 is absent from current system/debug/
   terminal boot arguments. Upstream deliberately tested idle separately before
   adopting it. A hang on idle entry can resemble poweroff. If logs end abruptly,
   compare cpuidle.off=1 as a distinct controlled test, retaining cooling/WDT.
3. DFLL/cpufreq is enabled and upstream's 2014.5 MHz cap is retained. Stock-rated
   frequency and common wiring do not prove mainline voltage transitions on a04.
   Upstream staged its DFLL test at 1020 MHz first. Consider a reviewed lower
   cap/DFLL isolation only after evidence; never invent raw voltage settings.
4. systemd-pstore.service is enabled in the delivered rootfs. Its shipped manual
   documents external archival by default and unlink after successful processing.
   Preserve /var/lib/systemd/pstore/ as well as /var/log/journal/. U-Boot also
   clears records it displays. Empty ramoops later does not prove no prior crash.
   Complete power removal loses RAM-backed evidence, so copy logs before another
   cold-reset experiment whenever possible. No change to archival policy needed.
5. Thermal guard reports active even without usable thermal zones: hottest()
   initializes zero and skips missing/read-failed sensors. VM active-service proof
   therefore does not establish Shield thermal coverage. Read actual zone types,
   temperatures, fan RPM/PWM and module binding; preserve SoC protection.
6. Stock a04 sensor DT explicitly has extended-rage=1 (vendor spelling), with
   local/remote shutdown-limit 120/105 C. This describes intended downstream
   operation, not cboot's actual register programming. It weakens the assumption
   that mainline necessarily changed the range from reset mode. Removing our
   unvalidated probe remains prudent; THERM state/wiring/causality remain unknown.
7. The rootfs really contains rtl_nic/rtl8168g-2.fw, matching r8169 XID4c0's
   requested filename. Wired profile matches eth* and en*, covering rename to
   enp1s0. Missing firmware or eth0-only matching is not a demonstrated omission.
   Physical link, EEE/ASPM, PCIe errors and cable/router behavior remain untested.
8. USB power/data loss can sever both root I/O and logs. Upstream encountered
   power-only storage cable and later USB reset messages. Our flash mounted at
   USB3, so initial enumeration worked; later reset/brownout is not ruled out.
   Test hub/power topology deliberately; do not infer that adding a powered hub
   automatically helps, and do not hot-unplug mounted root.

## Next action: evidence before another flash

Preserve a raw copy of the existing external USB on a host that can safely read
it, then examine the copy read-only. Never accept Windows format/repair prompts.
WSL physical-disk access is not assumed. Native/live Linux is an alternative.
Use ro,noload for ext4 mounting of the copy to avoid journal replay. Keep the
original unmodified; no fsck repair or GPT relocation before preservation.

Copy /var/log/journal/, /var/lib/systemd/pstore/ and /var/log/shield-debug/ if
present. On the host use journalctl --directory=<copied-journal> --list-boots,
then select an explicit boot ID: journalctl --directory=<copied-journal>
--boot=<boot-ID> --no-pager -o short-monotonic. Upstream noted relative -b -1
was misleading in its offline invocation. Do not mistake host logs or stale
image-build/VM journals for the Shield's actual boot. Correlate release, boot ID,
USB device and monotonic times; wall time can be wrong before NTP.

Look for ordered shutdown/logind input, thermal events, watchdog takeover,
USB/ext4 I/O, PCIe/AER and carrier/DHCP; whether logs continue after HDMI loss
is especially decisive. A final missing message cannot exclude a hard fault.

If unavailable/inconclusive, use the existing corrected terminal candidate for
one approved observed boot, then change one independent variable at a time
(HDA, idle, CPU transitions) rather than building an omnibus speculative fix.
Consider external power measurement and router/switch carrier observations;
netconsole depends on a working NIC and cannot substitute for pre-network logs.
Physical UART would be valuable only after verified board pads/electrical levels,
not an assumed plug-in USB serial console. No early console exists over Fastboot.

## Checks performed / limits

Read-only pinned source/compiled DTB/rootfs archive inspection. Confirmed SOR
node absent using fdtget -l (not a failed property lookup), sensor disabled,
HDA enabled, fan levels, kernel config, real firmware path and pstore service.
No regression suite rerun: no executable/configuration changes. No Shield access.
Git network refresh failed DNS in host; online historical timeline and public issues
were consulted through web tooling. The visible open issue concerns 2019, not
this boot fault; this is not an exhaustive audit of all closed issues/history.

Primary references: archived legacy notes, kernel/dts/darcy.dts,
vendor/linux/sound/hda/controllers/tegra.c, rootfs/usr/local/sbin/darcy-thermal-guard,
compiled build/system-terminal/darcy.dtb and build/debian/rootfs.tar;
archived hardware reference
https://www.freedesktop.org/software/systemd/man/latest/pstore.conf.html
https://www.kernel.org/doc/html/latest/admin-guide/pm/cpuidle.html
