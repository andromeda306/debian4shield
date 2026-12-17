# Stop GPU work after an uncertain failure

The experimental backend now has an irreversible fault latch for the lifetime
of the loaded backend. It records the **first** failure reason:

1. New or legacy submission IOCTL returns an error.
2. Syncpoint wait fails, including timeout/interruption.
3. NVDEC post-wait firmware status is missing, incomplete or reports errors.

A failed allocation or other pre-submission validation error does not itself
poison the backend. Allocation refusal can be handled without implying that a
GPU job is pending. Failed cleanup accounting remains conservative as described
in [DECODER_RESOURCES.md](DECODER_RESOURCES.md).

After latching, the backend refuses new decode/copy operations, engine open/run,
GEM creation/mapping, sync/status success claims and later submission/wait
attempts. Cached mappings are not returned to new callers. CPU application
buffers and cleanup still work. Driver teardown/reinitialization does not clear
the latch. One diagnostic is logged per loaded backend; later refusals do not
spam the journal. Diagnostic logging preserves the originating `errno`.

## What this does and does not establish

The2s userspace wait is shorter than the kernel's10s job timeout. A wait error
therefore cannot mean “the GPU stopped.” Reusing or rewriting its command,
configuration and picture buffers would be unsafe. Serialized API calls plus
the fault latch stop that reuse in the loaded backend.

The reviewed new-submit kernel code retains mapping/BO references for queued
jobs until job release. Userspace can still drop its handles and clean up; this
does not prove when the hardware stops accessing those allocations. The source
review and exact file hashes are recorded in DECODER_RESOURCES.md.

This is **failure containment, not hardware recovery**. No reset, module reload,
clock change, reprobe, automatic retry or deliberate hardware fault was used.
Existing mappings already returned to an application cannot be revoked by this
latch. External callers must still obey mapping and same-context sequence rules.
Other processes are not coordinated, and a new process can load a fresh backend.
Jellyfin/process restart is consequently not a validated recovery procedure.
Production activation still needs kernel cancellation/reset evidence and an
operational policy that prevents blind restarts after a hardware fault.

## Local verification

```sh
bash debian/build-decoder-fault-guards.sh
FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh
```

Builder requires the preserved budget and earlier test candidates and a fresh
output directory. No device access, payload installation or flashing is implied.
Test interposers are host-only and must never be copied onto the Shield.

Tests include:

- Concurrent latching: exactly one winner, first reason cannot be overwritten.
- The actual wait-function body, compiled natively with both new/legacy paths:
  healthy waits stay healthy, failure latches, later waits issue no IOCTL.
- The actual post-wait NVDEC status tail and real status structure, compiled
  natively: missing/partial/error reports latch, valid reports do not.
- Actual ARM64 driver and `DrmDevice` under mocked wait timeout/new/legacy submit
  failures, plus injected status-latch state. No job is started. All later GPU
  paths, including direct engine calls and cached image mapping, are refused;
  no further submission/wait IOCTL occurs. Software buffer operations, cleanup
  and driver reinitialization remain balanced, while the latch stays set.
- Exactly one diagnostic per mocked process, and originating error preserved.
- All prior resource, ownership, layout, API, loader and lifecycle checks.

Build/test logs retain initial missing test include paths/vector and the native
`{0}` initialization warning. The narrow source-body test allows that existing
initialization idiom; it does not rewrite the tested function. Fresh successful
build is `fault-build-errno-final-20261114.log`. The earlier successful pre-errno
candidate and healthy hardware receipts are preserved separately, not overwritten.

No mock failure result substitutes for an actual hardware timeout/recovery test.
Normal-path hardware regression uses only the previously CPU-reviewed bounded
MPEG2 inputs. Exact pixel/conformance and additional codec gates stay unchanged.


## Final artifact and regression result

`build/decoder-research/vaapi-fault-guarded/tegra_drv_video.so`, SHA256
`e9bf1be6bc5783896e90ed804a78c09b952a52ce544611c8fac3a76ceee4bbd5`.
**145 local tests PASS29.449s, no skips**;
`build/decoder-research/regression-fault-errno-final-20261114.log`.

Normal-path Shield regression: eight reviewed fixtures,64actual decode calls,
complete40/40 or675/675 reports, no new kernel messages/faults,peak44C, all output
byte-identical to the prior budget candidate. Receipts:
`build/decoder-research/fault-errno-hardware-20261114`. CPU exact gates unchanged.
Original installed driver/releases unchanged,guardsactive,Jellyfinmasked,
zero failedunits,2.7GiBfree,/tmpempty. No hardware failure was induced.
