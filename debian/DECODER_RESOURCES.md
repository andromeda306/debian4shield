# Experimental decoder resource ceilings

Patch0016 adds shared accounting to the ownership-guarded userspace candidate:

| Resource | Ceiling | Charged until |
|---|---|---|
| GEM requested storage | 256MiB, page-rounded per allocation | Actual `GemBuffer` destruction |
| Application buffer payloads | 64MiB | Payload vector destruction |
| Decode contexts | 16 | Context destruction |

These are conservative diagnostic policy values, not Tegra hardware limits.
Counters are shared across displays in the loaded backend/process. They do not
coordinate separate processes or bound total RSS, allocator/object metadata,
kernel-job references, other GPU drivers or Jellyfin's other memory use.

All `GemBuffer::allocate` paths participate, including internal NVDEC/VIC and
slice buffers. GEM reservations are page-rounded using runtime page size before
issuing the creation IOCTL. The tested kernel is configured for4KiB pages;
the helper also checks16/64KiB arithmetic. Double allocation of a valid GEM is
rejected. The unused legacy unknown-size `openByName` import is refused, keeping
unsupported external storage from bypassing accounting.

Move-only RAII reservations roll back on failed allocation/publication and
follow the actual object, not its public handle. A picture retaining a GEM
therefore retains its charge after surface-handle deletion. CPU payloads reserve
before resizing their vectors; contexts reserve before handle publication.

Failed GEM close, channel unmap or CPU unmap conservatively retains the charge
for the loaded process rather than treating uncertain cleanup as available
capacity. This is accounting quarantine, **not proof of hardware DMA retirement**.
There is no automatic counter reset when a display terminates.

## Verification — 2026-11-14

```sh
bash debian/build-decoder-budget-guards.sh
FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh
```

The builder requires preserved ownership and earlier mock artifacts, verifies
parent binary/main hashes, and refuses existing output. It never deploys or
opens a physical device. Test interposers must never be installed on the Shield.

Native tests cover overflow-safe page rounding, over/under-capacity requests,
move/release behavior, cleanup quarantine and80,000 threaded reservations.
ARM64 tests exercise actual driver APIs with fake GEM records: aggregate budgets
across two displays,16-context exhaustion/reuse, payload exhaustion while mapped,
240MiB of simulated surfaces, rejection before additional IOCTL/publication,
retained-picture charges,100 failed-create rollbacks and independent teardown.
A separately linked actual `GemBuffer` test proves page charging for one-byte
allocations, failed-create rollback and charge retention after injected close
failure. No engine or physical GPU-memory allocation occurs in these tests.

All prior mock APIs, ownership/concurrency, loader and lifecycle checks pass.
Full suite: **141 tests PASS, no skips,28.629s**;
`build/decoder-research/regression-budget-final-20261114.log`.
Initial compile lacked `<cerrno>`; corrected and failed output preserved.
Two native test compilation issues (integer-list types and intentional self-move
under `-Werror`) were corrected; earlier failed focused/full logs are retained.

Candidate `build/decoder-research/vaapi-budget-guarded/tegra_drv_video.so`:
SHA256 `c6d56bf476044b7833fe8a9195ae7a23ae48b27a49de7d522e5f733c3436016d`.
Hardware regression receipts are under `build/decoder-research/budget-hardware-20261114`.
Only the eight previously reviewed valid MPEG2 fixtures are submitted there;
exhaustion/failure cases remain local. No production installation is implied.

## Timeout review and remaining gate

The actual decoder source's `DrmDevice::waitSyncpoint` uses a2s userspace wait.
The matching kernel's new channel submission path sets `job->timeout=10000`.
Userspace timeout therefore does not establish that a job has stopped.

Source inspection confirms that `submit_process_bufs` obtains mapping references
with `tegra_drm_mapping_get`; `release_job` drops them later. Mapping release in
`uapi.c` unpins and drops the underlying host1x BO. This corrects the assumption
that closing a userspace GEM handle necessarily frees active job storage.
It does **not** establish fault-free DMA cancellation, which kernel timeout/reset
paths complete on this hardware, or that reusing command buffers is safe after
a userspace wait failure.

Reviewed files in the exact decoder build source are byte-identical to the base:

- `drivers/gpu/drm/tegra/submit.c`: SHA256
  `fed2d79c1647e68e366587b078df105f6ff2071a22197dd319b36f43f4eeb6a7`.
- `drivers/gpu/drm/tegra/uapi.c`: SHA256
  `c9caf819252967b5cf36ab673480265d8e8aa9b6db10d8a7661bf4adfb153982`.

The separate fault-guarded candidate now latches uncertain submission/wait
failures and refuses further GPU work; see [DECODER_FAULTS.md](DECODER_FAULTS.md)
for host mock proof, normal-path regressions and unresolved recovery limits.
No automatic reset, module reload, clock change or fault injection on the Shield.
Hardware timeout recovery and a system-wide GPU/RSS budget remain unverified.

Hardware result: eight cases, eight decode calls each, complete status, no new
kernel messages, peak45C, byte-identical previous hardware pixels. Final
postcheck: original installed driver unchanged, guardsactive,Jellyfinmasked,
zero failedunits,2.7GiBfree,/tmpempty. No permanent changes or shutdown test.
