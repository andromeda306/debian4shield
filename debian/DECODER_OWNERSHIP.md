# Decoder storage ownership and API serialization

## Reproduced problem

The export-guarded parent kept raw `GemBuffer*` pointers in `NvdecOp` after
`BeginPicture` and `RenderPicture` returned. `DestroySurfaces` deleted the
surface and its backing buffer immediately. Table lookup used a short mutex,
but the returned object pointer was used after that mutex had been released.

The new ARM64 API test reproduces this locally: create a surface, begin a
picture, destroy the surface, then check GEM-close counters. The old candidate
closes the GEM while `op.output().bo` still points to it. The test deliberately
stops at the counter assertion, without dereferencing the stale pointer or
opening a codec engine. Expected old-candidate assertion failure, exit134, is
retained in `build/decoder-research/ownership-red-20261114.log`. This was a host
mock failure, not a Shield crash.

## Implementation

Patch0015 changes surface/image buffer storage to `shared_ptr<GemBuffer>`.
Each decode context holds a fixed array of17 storage references: output plus
up to16 reference allocations. Raw pointers passed to engine setup therefore
remain backed by owned objects across API boundaries. Deleting a surface
retires its public handles immediately, but does not free storage still held
by a picture. Monotonic handle IDs remain unchanged.

A new accepted `BeginPicture` replaces the previous storage references;
context destruction releases them too. Accepted MPEG2 picture parameters
replace both reference slots. H264 host-only preflight replaces all16 slots,
including clearing unused references. Rejected parameters leave previous
storage ownership intact, while the existing readiness guard prevents an
incomplete picture from submitting. Output/reference aliases share allocation
ownership without double-freeing it; alias decode correctness is not claimed.

Surface/image creation uses `make_shared` before publishing handles, avoiding
a new control-block allocation failure after publication. Existing rollback
and mapped-image guards remain in effect. Mapped application parameter buffers
are rejected by `RenderPicture`; the driver cannot serialize client writes
through pointers returned by `MapBuffer`.

All47 VA entrypoints and driver initialization take one process-local recursive
mutex. Recursive locking supports `CreateSurfaces` calling `CreateSurfaces2`.
The mutex outlives `DriverData`, allowing teardown to delete driver objects
while still holding the lock. Calls with a null/retired driver state fail;
reinitialization of an already initialized driver is rejected. This deliberately
serializes multiple displays within the process as well as engine submissions.

## Verified checks — 2026-11-14

Build locally; never install the test interposers on the Shield:

```sh
bash debian/build-decoder-ownership-guards.sh
FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh
```

Requires preserved export-guarded parent, prior API mocks and ARM64 build/QEMU
tools. Builder refuses an existing output and verifies parent binary/main hashes.
No device, Fastboot, physical USB write or kernel/module action is implicit.

Actual ARM64 entrypoints under allocation-only mocks verify:

- Output storage survives handle deletion and is released on replacement.
- Both MPEG2 references survive deletion; valid replacements release old storage.
- Rejected metadata preserves ownership; aliases do not cause double closes.
- All16 H264 reference slots retain/release correctly; no H264 engine executes.
- Mapped application metadata is refused.
- 2,000 buffer lifecycles across8 threads and128 reference-retirement races
  finish with balanced allocation/close counts and no engine IOCTL requests.
- A deliberately paused allocation blocks a simultaneous query until the
  complete entrypoint returns; a source check covers every entrypoint guard.
- Context cancellation and final teardown release retained storage, and duplicate
  initialization/retired driver access fail safely.

All prior image, buffer, surface, lifetime, handle, mapping, tiled, reference and
export API checks pass, alongside loader/lifecycle tests. Full suite: **137 tests
PASS, no skips,33.944s**, `regression-ownership-20261114.log`.

New candidate:
`build/decoder-research/vaapi-ownership-guarded/tegra_drv_video.so`, SHA256
`54f1bf932221927c76d3369c84d26c5bdbefbf54241d6ffd31a181823dd6efea`.

Eight previously reviewed valid MPEG2 fixtures ran on the Shield using a
temporary copy only: baselineDC/AC, five isolated picture-setting variants and
the packet-bounded716x236 progressive clip. Each produced8decode calls and
complete error-free status,40/40macroblocks for small fixtures or675/675 for the
larger clip. Every hardware output is byte-identical to its prior candidate
output; no new kernel messages/faults. Exact CPU gates remain unchanged: DC
matches, AC basis variants differ by at most1/plane, independent clip3/2/2.
These are regression results, not decoder conformance certification.

Per-run captures/status/kernel windows are ignored host artifacts under
`build/decoder-research/ownership-hardware-20261114`. The original installed
driver is unchanged, temporary files removed, guards active, Jellyfin runtime-
masked, no failed units and2.7GiB root free. No reboot, flash, module activation,
clock change or persistent installation occurred. Shutdown testing remains paused.

## Remaining limits

This protects allocation ownership and serializes individual calls within one
driver instance/process. It does not make multiple Begin/Render/End sequences
on the same context an atomic transaction; callers must coordinate those
sequences and stop writing mappings before unmap/submission. The caller must
keep the external libva display/context structures alive while invoking APIs.
Separate processes are not coordinated by this mutex.

Up to17 allocations may remain retained per idle decode context until the next
picture or context destruction. This is bounded reference metadata, not a global
GPU-memory quota. Aggregate context/memory accounting remains a production gate.

Synchronous successful decode is the tested path. Firmware timeout, incomplete
DMA, and safe recovery/quarantine after an engine fault remain unverified;
this change does not establish when faulted hardware stops accessing memory.
Malformed/concurrent cases stay in host mocks. DMA-BUF export remains refused,
and H264/HEVC, interlaced handling, broad conformance and Jellyfin transcoding
remain separate acceptance gates.
