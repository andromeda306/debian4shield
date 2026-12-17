# Tegra210 NVENC Falcon readiness

This attended recovery experiment asks whether the encoder firmware starts,
idles, and allows its runtime power domain to suspend. Both DRM submission
interfaces reject encoder access. Jellyfin and Debian userspace are absent
from this RAM-only payload. Its device tree disables eMMC and leaves the
firmware framebuffer available. Keep the Debian USB unplugged during this
test. No rewrite of that USB is needed.

Before applying the experiment, have native Windows Fastboot, a working way
back to the Fastboot menu, and the rollback image available. See
`AGENT/RECOVERY.md` in the source repository. Verify the bundle from
PowerShell using `Verify-Session.ps1 -Directory .`. Deployment requires
explicit approval for a recovery-partition flash. Use only the recovery
partition for this experiment. The Debian rollback file is
`boot-vic-bootfb-rollback.img`. The authenticated Android recovery fallback
is `stock-9.2.4-recovery.img`.

Photograph or record the screen once the diagnostic finishes. A successful
run shows both `NVENC Falcon startup and idle observed` and
`NVENC runtime PM suspend after check: 0`. If the run is incomplete, record
the preceding encoder, Host1x, IOMMU and firmware lines before returning
to Fastboot. The RAM-only image provides neither SSH nor a persistent log.
After restoring the Debian recovery image, reconnect the Debian USB and
boot the usual server. The experiment establishes firmware readiness only.
The first native H.264 encode requires a separate submission implementation.

## Falcon reset probe

The reset variant exercises the Tegra210 engine reset while holding a
runtime PM reference. It boots the firmware, acquires the released CAR
reset handle, pulses reset, releases the handle, and starts the firmware
again. The expected markers are:

- `NVENC Falcon startup and idle observed`
- `NVENC engine reset completed`
- `NVENC Falcon idle after reset observed`
- `NVENC runtime PM suspend after check: 0`
- `PASS: Falcon reset, restart and runtime suspend observed`

This is still a RAM-only test with eMMC disabled. It submits no encoder
job. Even if it passes, cancellation with in-flight encoder DMA and
bitstream output require separate tests.

Build locally with:

```bash
bash debian/build-nvenc-readiness-kernel.sh build/nvenc-research/reset-kernel
bash debian/build-nvenc-readiness-bundle.sh \
    build/nvenc-research/reset-kernel build/releases/shield-nvenc-reset reset
```

The bundle names the diagnostic `boot-nvenc-reset.img`. On the eMMC
deployment, the normal boot slot (LNX) already starts Debian from
internal storage. Any approved diagnostic write belongs in SOS, with
the USB rescue payload kept for restoring SOS afterward.

## Guarded first-frame DMA preflight

The `dma` variant runs the Falcon reset sequence and reserves the eight
first-frame DMA windows together in the NVENC client's Tegra DRM IOMMU
domain. It checks every mapped page and both unmapped guards per window,
then releases the mappings before runtime suspend. The console prints a
line for each buffer and finishes with
`PASS: Falcon restart, guarded DMA preflight and runtime suspend observed`.
A missing or unsupported domain is a failed preflight. The DT still
disables eMMC. The image does not submit an encode or produce a bitstream.

```bash
bash debian/build-nvenc-readiness-kernel.sh build/nvenc-research/guarded-dma-kernel
bash debian/build-nvenc-readiness-bundle.sh \
    build/nvenc-research/guarded-dma-kernel build/releases/shield-nvenc-dma dma
```

The diagnostic is `boot-nvenc-dma.img`. Restore SOS from the bundled
`boot-vic-bootfb-rollback.img` after an attended run.

## Fixed IDR preparation

The `idr-prepare` variant adds the hash-locked tiled input and QP 28
picture setup. After reset and guarded mapping, the driver copies both
inputs and builds the 44-word Host1x gather from the reserved IOVAs and
the channel's allocated syncpoint. It logs the gather CRC32. The
`PASS: fixed IDR gather and guarded DMA prepared` line also requires
successful unmapping and runtime suspend. This image submits no work
to the encoder.

```bash
bash debian/build-nvenc-readiness-kernel.sh build/nvenc-research/idr-prepare-kernel
bash debian/build-nvenc-readiness-bundle.sh \
    build/nvenc-research/idr-prepare-kernel build/releases/shield-nvenc-idr-prepare idr-prepare
```

Carry this preparation into the one-frame submission image after hardware
preflight passes. A separate attended flash just to reproduce the offline
gather comparison is optional.

## One fixed IDR submission

Use `boot-nvenc-idr-submit.img` only in the recovery slot, with explicit
approval. Normal eMMC boot uses its existing boot image. Before the session,
verify the new bundle and have `boot-vic-bootfb-rollback.img` available to
restore USB rescue to recovery. Unplug the Debian rescue drive.

For output capture, use a separate USB stick with one FAT32 partition.
Place a text file named `NVENCTST.OK` in its root containing
`shield-nvenc-idr`. The output folder `NVENC001` must be absent before
the test. When preparing the marker on Windows, use the actual letter of
this dedicated stick in place of `F:`.

```powershell
Set-Content -LiteralPath 'F:\NVENCTST.OK' -Value 'shield-nvenc-idr' -Encoding Ascii
```

Boot the diagnostic via the recovery menu and record the HDMI output.
The RAM-only diagnostic keeps eMMC disabled. It submits one 256×256 H.264
IDR to NVENC, then checks the hardware syncpoint, retires the Host1x job,
resets the encoder and validates the reported output window. The expected
result is `PASS: one fixed NVENC IDR captured and runtime suspend observed`.

After that line, insert the marked USB stick within 45 seconds. The USB
export verifies the marker while mounted read-only. It then creates a fresh
capture directory and writes `STATUS.BIN` and `FRAME.264`. Collect the
stick after `PASS: STATUS.BIN and FRAME.264 synced and USB unmounted`. If
export is incomplete, photograph the preceding error and keep any files
for diagnosis. Restore the bundled rescue image to recovery, then use
normal boot to return to the eMMC server.

Check the capture with an independent software decoder. If FFmpeg is
outside PATH, pass its path with `--ffmpeg`.

```bash
python3 debian/check-nvenc-idr.py /path/to/NVENC001/FRAME.264 \
    --status /path/to/NVENC001/STATUS.BIN --picture-index 1 \
    --reference-nv12 build/nvenc-research/first-frame-test/input-tight.nv12
```

If the frame lacks SPS or PPS, retain the capture for comparison and use
only parameter sets known to match this firmware and picture setup. The
first hardware pass requires a software-decodable IDR and a comparison of
the decoded Y, U and V planes against the source.

### Wired LAN capture

The `idr-submit-lan` variant uses the same diagnostic kernel and the same
fixed input. It starts without the USB rescue disk or a capture stick.
Connect the Shield's Ethernet cable to a DHCP-enabled LAN before selecting
the recovery kernel. After the hardware pass, the display gives the
address and port for a one-download server. The RAM-only server offers
the synthetic diagnostic capture on that address for up to 180 seconds.

In Windows PowerShell, use the exact URL printed on HDMI:

```powershell
$Capture = Join-Path $env:USERPROFILE 'Downloads\nvenc-idr.bin'
curl.exe --noproxy '*' --fail --show-error --max-time 15 --output "$Capture" 'http://ADDRESS:8081/nvenc-idr.bin'
if ($LASTEXITCODE -ne 0) { throw 'Capture download failed.' }
```

The first 128 bytes are the completion status. The remaining bytes are the
bounded Annex B capture. Share the download path after restoring the
bundled USB rescue image and resuming normal eMMC boot.

### Host1x transport retry

The transport retry first submits a two-word Host1x-only command that
requests one immediate increment on the encoder channel's allocated
syncpoint. It issues the fixed IDR only after that command retires with
the expected hardware counter. The HDMI messages distinguish the two
jobs.

- `NVENC Host1x transport passed` confirms the channel delivered the
  control gather and retired it.
- A cancelled `NVENC fixed IDR syncpoint` after that pass narrows the failure
  to the encoder-class path. Photograph both syncpoint lines.
- A timeout in `NVENC Host1x transport syncpoint` stops before the encoder
  methods. Photograph that line and the preceding Host1x output.
- A successful encode still needs a capture and independent decode. The
  LAN download and recovery restore steps above apply.

### NVENC class retry

The class retry adds a second control job before the fixed IDR. It selects
the NVENC class, sends the same syncpoint setup as the frame job, and
requests an immediate increment. It sends no Falcon encode methods in
that control. This verifies that the command stream can advance through
the class-specific setup. It does not validate Falcon method completion.

Photograph the class-control and fixed-IDR syncpoint lines. On a cancelled
job, also capture the read-only Falcon registers logged before reset. If
the IDR was attempted, a second line reports three words from the guarded
firmware status buffer after successful reset and DMA synchronization.
The diagnostic publishes the LAN capture only after verified completion.

### Failed-run log download

The log retry uses the class-retry kernel. It retains up to 16 KiB of
selected NVENC, Host1x, Tegra memory-controller, and DHCP lines in RAM.
A successful encode still offers `nvenc-idr.bin`. An incomplete run
offers `nvenc-idr.log` instead. Use the exact URL from HDMI:

```powershell
$ShieldIP = Read-Host 'Shield IP shown on HDMI'
curl.exe --noproxy '*' --fail --show-error --max-time 15 `
    --output "$env:USERPROFILE\Downloads\nvenc-idr.log" "http://${ShieldIP}:8081/nvenc-idr.log"
```

After download or timeout, HDMI reprints any available syncpoint results
and Falcon snapshots. If the LAN address is unavailable, that summary
appears immediately. Photograph it before returning to Fastboot.

### OP_DONE retry

The 46-word frame submission appends the vendor flush completion method
after EXECUTE. It requires a single exact hardware increment. Hardware
status and output bounds still apply before a frame is exported. If the
download is `nvenc-idr.bin`, split its first 128 bytes into the status file
and run the independent checker with `--allow-t210-status-2`. This opts in
to the observed low status while still rejecting any upper microcode error
bits, an invalid output range, or a frame that does not decode.

### Repeated fixed IDR

The repeat build encodes the same fixed IDR eight times on one channel
without a reset between frames. Before frames 2–8 it fills the output and
status buffers with 0xA5. Each frame must then pass the completion check
after its OP_DONE fence retires. HDMI shows one `NVENC repeat frame n/8`
line per frame and a `NVENC repeat series` summary with timing. The LAN
download is `nvenc-repeat.bin`, which holds all eight records:

```powershell
$ShieldIP = Read-Host 'Shield IP shown on HDMI'
curl.exe --noproxy '*' --fail --show-error --max-time 15 `
    --output "$env:USERPROFILE\Downloads\nvenc-repeat.bin" "http://${ShieldIP}:8081/nvenc-repeat.bin"
```

Check each frame on the host:

```bash
python3 debian/make-nvenc-parameter-sets.py > params.264
python3 debian/check-nvenc-repeat.py nvenc-repeat.bin --parameter-sets params.264 \
    --allow-t210-status-2 --reference-nv12 build/nvenc-research/first-frame-test/input-tight.nv12 \
    --min-plane-psnr 30
```

Byte-identical repeats are reported but not required. Failed runs still
offer `nvenc-idr.log`.

### Consolidated session: sizing, content, QP and first P frames

The session build runs eight frames in one boot, in this order:

| Frame | Type | What it tests |
| --- | --- | --- |
| 0 | IDR | Hardware-tested baseline, sized from the completion bit count |
| 1 | IDR | `max_slice_size` set to the whole bitstream buffer (one slice expected) |
| 2–4 | IDR | Detailed picture at QP 20, 28 and 36 |
| 5 | IDR | Moving scene, reference for the P frames (slot 0) |
| 6–7 | P | Scene shifted by (4,2) and (8,4), non-reference, predicted from slot 0 |

Prepare the fixtures from the pinned vendor library, then build:

```bash
PYTHONPATH=build/nvenc-research/replay-python python3 debian/prepare-nvenc-session.py \
    build/nvenc-research/vendor-32.7.6/extracted/usr/lib/aarch64-linux-gnu/tegra/libnvtvmr.so \
    --output build/nvenc-session/fixtures
bash debian/build-nvenc-readiness-kernel.sh build/nvenc-session/kernel
bash debian/build-nvenc-readiness-bundle.sh build/nvenc-session/kernel \
    build/releases/shield-nvenc-session idr-submit-lan
```

Each frame's output is poisoned before submission. Only failed bounds suppress
a frame's bitstream. Other anomalies are flagged and the session continues.
Whatever completed is published even if a later job fails. One download covers
every outcome:

```powershell
$ShieldIP = Read-Host 'Shield IP shown on HDMI'
curl.exe --noproxy '*' --fail --show-error --max-time 15 `
    --output "$env:USERPROFILE\Downloads\nvenc-session.bin" "http://${ShieldIP}:8081/nvenc-session.bin"
```

Check it on the host:

```bash
python3 debian/make-nvenc-parameter-sets.py > params.264
python3 debian/check-nvenc-session.py nvenc-session.bin --fixtures build/nvenc-session/fixtures \
    --parameter-sets params.264 --log nvenc-session.log
```
