# Current acceptance matrix — 18 November 2026

Physical system: root release `shield-appliance-20261117T225250Z`, packages
`0.2.0~dev3`, `/usr/lib/shield-hevc`, kernel `7.3.3-shield-vic-test`.
User subsequently deployed `boot-uboot-darcy-supported-vic-bootfb-test.img`
without rewriting USB. Shutdown helper permissions were also corrected live.
The original immutable release is therefore not identical to all current live fixes.

Private evidence: `build/live-dev3-20261118/`. Earlier command-by-command
observations are [archived](archive/ACCEPTANCE-through-20261118.md); this table
supersedes their pending/result labels, without erasing negative evidence.

| Check | Current result | Evidence and limits |
|---|---|---|
| USB root/GPT | PASS physical | `/dev/sda1`; primary/physical-backup metadata matched rewrite plan; subsequent boots work. Not power-loss certification. |
| Packages/modules | PASS | Four dev3 packages, clean dpkg audit, intentional bring-up SSH conffile, one paired module tree. Shutdown script modes corrected separately live/source. |
| HDMI console | PASS user + configuration | Bootfb profile resolves signal loss; both SOR nodes disabled. Firmware framebuffer/local tty login; native KMS/hotplug not claimed. |
| Startup/services | PASS sampled | Latest27.086s kernel+userspace, zero failed units; SSH/Jellyfin/dashboard/guards active. Timing excludes cboot and is not a controlled comparison. |
| Ethernet | PASS bounded |1000Mbit/s full duplex; no observed RX/TX errors/drops. Optional firmware absent live. |
| Dashboard | PASS browser/hardware | Ghostty WASM/PTY, identity/client panels, mobile, reconnect/logout and current/previous/kernel log downloads. |
| Main8/Main10 SDR | PASS bounded hardware | NVDEC/VIC4K→1080p; current packaged runtime and actual Jellyfin path tested. Formal codec conformance unproven. |
| Main10 full stream | PASS measured |2878 unlooped frames, GPU decode/scale + CPUx26434.246fps,84.039s,55°C peak. One tested source/configuration. |
| Post-HDMI GPU regression | PASS |288/288 Main10 decode/scale frames26.136fps,43.5°C peak, no health errors, staging removed. No encoding in this short test. |
| Sampled correctness | PASS |24 Main10 scaled seek frames match earlier accepted hashes. Not an exhaustive visual/conformance result. |
| Live Jellyfin | PASS API | Byte-exact Direct Play; Main8/Main10 HLS1080p, AAC, external SRT/WebVTT, poster extraction, seeks24/8/0s, independent segment decode, worker cleanup. |
| Resources/concurrency | PASS bounded | Main10 HLS peak1.067GB, no throttle/OOM/HTTP failures. GPU HLS+two Direct Play clients314MB exact; max API77ms/web27ms/SSH800ms. |
| Fallback | PASS sampled | Two-frame CPU fallback for H264, non-admitted small HEVC and unsupported hflip filter. Historical H264 acceleration is separate; no blanket installed H264 admission claim. |
| Root/log caps | PASS configured/observed | Journal128MiB/keep-free512MiB; service tmpfs256MiB transcodes/32MiB logs; rolling8MiB×3; storage guard. Not a disk-fill or long-soak test. |
| Missing media | PASS physical guard | No media mounted; share closed and underlying `/srv/media` unwritable by shield/Jellyfin. Real SSD transfer/removal pending. |
| Physical poweroff | PASS user-observed once | Green light went out by itself; manual startup succeeded. Repeated clean shutdown and automatic Debian re-entry not established. |
| Shutdown durability | FAIL/OPEN | Ext4 replay on next boots; two additional active journals damaged on latest cycle. Previous closed journals retain hashes; current journals verify. Root cause unproven. |
| Online file persistence | PASS limited | Three8MiB fsync/O_DIRECT trials; retained1MiB canary +five closed-journal hashes unchanged across cycle. Does not clear shutdown gate. |
| Shutdown diagnostics | FIXED modes; final evidence incomplete | Source/live capture+late hook0755, manual bounded/fsynced capture works. Need final teardown capture on future approved cycle. |
| Wi-Fi | PARTIAL | Scan sees networks; association/fallback untested; generic NVRAM MAC needs correction. |
| Android TV actual client | USER PENDING | Two SDR/AAC/SRT clips in Shield Validation. Automated~21ms A/V timestamp offset is not perceptual lip-sync acceptance. |
| Long soak | PENDING | Two-sample smoke only; no24/72h result. |
| HDR/NVENC | UNSUPPORTED | SDR output8-bit; no HDR tone mapping or hardware encoding claim. |
| Atomic state/OS updates | LAB ONLY | Offline state staging and signed inactive-loop-slot VM PASS; activation/boot trials/full OS+DB rollback unimplemented. |

Jellyfin temporary bring-up setup was authorized; no initialized live DB, tokens
or login keys were baked into reusable images. Test library is live-only.

## New dev4 candidate (not physically deployed)

Bundle:`build/releases/shield-appliance-20261118T131301Z`, packages0.2.0~dev4.
Clean mmdebstrap ARM64 factory assembly, not a live backup/factory clone.
PASS284 package inventory files/identity absence, corrected executable shutdown
helpers, actual Realtek rtl8168g-2.fw, ext4 fsck, GPT+whole partition hash.
PASS243 local tests136.977s. Exact-image ARM64 VM: Jellyfin/web200, fresh
identities, zero failed units before shutdown, paired modules, real1MiB SMB
Unicode upload/download hash, wrong-password refusal, media mount/account order,
missing-media root fallback prevention. VM late shutdown hook ran with root ro,
all filesystems unmounted and QEMU exit0; this is not Shield durability evidence.
PASS bundle PowerShell checksum verification (portable Linux runtime), ZIP CRC
and Windows Downloads ZIP-copy SHA. New whole image SHA:
`3a697666087ddbda48e978924d234b91da093d5448c5c4dff8db08b327c25c5e`.
Kernel/runtime unchanged; boot-hevc-server.img matches the already deployed HDMI
fix. No physical USB write, flash, shutdown or new hardware acceptance performed.
Receipts:`build/appliance-20261118/`; physical matrix above remains dev3+live fixes.
