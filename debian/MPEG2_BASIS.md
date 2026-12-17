# Independent MPEG2 transform diagnostics

This host-only generator isolates coefficient scan, sign, inverse quantization,
IDCT and pixel layout from motion prediction. It is not a general encoder or
an H.262 conformance suite. Nothing is installed into images or onto the Shield.

Generate into a fresh directory, then apply the separate CPU review gate:

```sh
python3 debian/prepare-mpeg2-basis.py build/decoder-research/my-basis
python3 debian/prepare-decoder-fixture.py \
  build/decoder-research/my-basis/ac.m2v \
  build/decoder-research/my-basis/ac-reviewed \
  --rootfs build/remediated-20261113/stage
```

Repeat CPU review for `dc.m2v`. The staged root is an optional local ARM64 tools
dependency; without `--rootfs`, preparation uses installed host FFmpeg tools.
Generation alone does not authorize or validate a hardware submission.

## Construction and independent reference

Both streams contain eight progressive intra pictures, 128x80, 8-bit 4:2:0,
frame DCT, DC precision zero, standard zigzag and intra VLC format zero.
DC difference is always zero from the reset predictor of 128, giving inverse
DC coefficient 1024. Uniform matrix 8 and linear quantizer scale 2 make escaped
AC coefficients equal the coded signed level after inverse quantization.
Mismatch control toggles coefficient63 when the coefficient sum is even.

The AC fixture cycles all 63 non-DC scan positions at levels +16, -16, +63,
-63 across 1,920 blocks. It does not clip samples. An independent mathematical
IDCT produces the rounded NV12 reference using `floor(x+0.5)`. Double precision
is checked against a separate 60-digit Decimal/Taylor cosine calculation for
every selected block/sample, with absolute discrepancy below 1e-11.

Syntax and reconstruction were cross-checked against primary FFmpeg sources:
[encoder](https://github.com/FFmpeg/FFmpeg/blob/master/libavcodec/mpeg12enc.c),
[decoder](https://github.com/FFmpeg/FFmpeg/blob/master/libavcodec/mpeg12dec.c),
and [VLC tables](https://github.com/FFmpeg/FFmpeg/blob/master/libavcodec/mpeg12data.c).
The mathematical reference does not use CPU-decoded pixels. The generator and
reference share fixture metadata, so a correlated construction error remains
possible; whole-input strict CPU decoding is an additional gate.

## Verified results — 2026-11-14

Host preparation verifies eight packets/eight frames and 122,880 raw bytes per
stream. QEMU and actual Shield CPU outputs match exactly. The reviewed fixtures:

| Stream | SHA256 |
|---|---|
| DC | `73d74213ea7f45dbc70277d08c44e84df85c3f037f2af19568915eec2bd0b2a1` |
| AC | `ccc99fd49e6c708beb0fd7bf0c5485174e22cb2e9d1fbc1f803074aca37bde0b` |

Actual Shield uses the existing decoder kernel and temporary reference-guarded
DSO `ebb60e8773f1a8cc0bdda2b5819f8652c1faf7d1e0d00ff532371718a9b9b57b`.
Each stream produced eight decode calls with eight complete 40/40 macroblock
reports, zero error fields and no new kernel messages/faults. Temperature peaked
at 44C. Existing 20s/process, 2MiB/file, tmpfs and 75C guards applied.

| Comparison | Maximum absolute Y/U/V error | Different Y/U/V samples |
|---|---|---|
| DC GPU vs mathematical reference | 0/0/0 | 0/0/0 |
| AC CPU vs mathematical reference | 1/1/1 | 344/64/88 |
| AC GPU vs mathematical reference | 1/1/1 | 1769/385/425 |
| AC GPU vs CPU | 1/1/1 | 1793/337/433 |

AC exact-hash comparisons **FAIL**. Small differences support an IDCT rounding
explanation for this subset, but do not establish the cause of every error in
complex clips. These distributions are not the normative Annex A test suite.
No prediction, interlaced, saturation, alternate scan, nonlinear quantizer,
other DC precisions, large-picture or other-codec claim follows.

Receipts remain under ignored `build/decoder-research/basis-host-20261114` and
`basis-hardware-20261114`, including full pixel histograms and kernel windows.
The installed driver is unchanged, temporary files removed, guards active,
Jellyfin runtime-masked, zero failed units and 2.7GiB free. No reboot, flash,
module activation, clock change or production promotion occurred.

## Picture-setting variants — 2026-11-14

The generator now accepts `--mode` with these deliberately narrow variants:

| Mode | Change from baseline |
|---|---|
| `nonuniform` | Asymmetric raster matrix, entries8..23; still transmitted in standard zigzag order |
| `nonlinear` | Nonlinear quantizer flag, code4 giving scale4 |
| `alternate` | Alternate vertical coefficient scan |
| `dc-precision` | DC precision3; reset predictor1024 keeps inverse DC1024 |
| `intra-vlc` | Intra VLC format1 with escape coefficients and EOB0110 |

For example, add `--mode nonuniform` to the generation command above and use
a fresh output directory. Matrix wire order is always standard zigzag,
independent of picture coefficient scan. Signed inverse quantization truncates
the magnitude before restoring the sign, followed by mismatch control.
Nonlinear scale and alternate scan were checked against FFmpeg's primary
[MPEG video tables](https://github.com/FFmpeg/FFmpeg/blob/master/libavcodec/mpegvideodata.c).

All five AC variants passed strict whole-file CPU review with eight packets,
eight frames and122,880bytes, and host/device CPU outputs match exactly. Each
CPU and GPU output differs from its mathematical reference by at most1 on Y/U/V;
GPU-vs-CPU maxima are also1/1/1. Their exact comparisons still **FAIL**.
Each actual Shield run recorded8calls,40/40macroblocks,zero firmware errors and
no new kernel messages; peak45C across all seven runs including baseline DC/AC.
Baseline pixels remain byte-identical to the previous candidate.

New temporary candidate is `vaapi-export-guarded`, SHA256
`848c4e9cc83bb6a8ff5b27e4b552b7a2ed6ce1b4d6eb6c4b53ae304ff9dd7fcb`.
Patch0014 refuses the inherited, incorrect DMA-BUF export descriptor: a FourCC
was written into the format-modifier field, descriptor padding/unused fields
were uninitialized, and flag/synchronization/layout interoperability was unproven.
Valid surface export returns UNIMPLEMENTED without creating an FD or touching
caller output; invalid surface/null descriptor/unsupported memory type are
checked. ARM64 mocked APIs cover those cases and all prior allocation/lifetime
checks pass. VIC `GetImage` download remains the tested path. Re-enabling export
requires a correct NVIDIA modifier/descriptor and an independently verified
importer and synchronization contract. See the primary
[libva export contract](https://github.com/intel/libva/blob/master/va/va.h).

All135local tests PASS33.386s, no skips. Receipt:
`build/decoder-research/regression-modes-export-20261114.log`.
Per-fixture hashes/pixels/status/kernel receipts:
`build/decoder-research/modes-host-20261114` and `modes-hardware-20261114`.
Installed driver and release images remain unchanged. Postchecks: guardsactive,
zero failedunits,Jellyfinruntime-masked,2.7GiBfree,/tmpempty. Shutdown tests stay
paused. No interlaced, predicted-picture, clipping, mixed-setting, throughput,
H264/HEVC or formal conformance result follows from these isolated variants.

Source review also identified borrowed output/reference GEM pointers retained
across Begin/Render/End API calls; premature surface destruction and concurrent
API access need dedicated ownership tests/fixes before expanding workloads.
The small single-threaded valid streams do not exercise those lifetime cases.
