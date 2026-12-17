import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from shield_build.nvenc_buffers import (
    DmaWindow, h264_idr_host1x_gather, h264_output_lengths, h264_outputs,
)

SOURCE = Path(__file__).resolve().parents[1] / 'nvenc-idr-dma.c'


class NvencIdrDmaTests(unittest.TestCase):
    def test_map_guards_partial_rollback_and_quarantine(self):
        plan = h264_outputs(256, 256)
        lengths = h264_output_lengths(plan)
        lengths['input'] = 262144
        access = {'input': 'r', 'picture_setup': 'r', 'bitstream': 'w', 'status': 'w'}
        roles = ['input', 'picture_setup', 'bitstream', 'status', 'history', 'rate_process',
                 'reference_motion', 'reconstruction', 'me_predictor']
        session = dict(lengths, input=5 * 262144, picture_setup=8 * 8192,
                       reference_motion=2 * lengths['reference_motion'],
                       reconstruction=2 * lengths['reconstruction'], me_predictor=2 * 4096)
        self.assertLessEqual(plan.inter_predictor_bytes_per_buffer, 4096)
        # Frame 0 uses input 0, setup 0 and slot 0: the hardware-tested IDR gather.
        windows = {role: DmaWindow(0x100000 + i * 0x200000, (lengths[role] + 4095) & ~4095,
                                   access.get(role, 'rw'))
                   for i, role in enumerate(roles) if role in lengths}
        expected = h264_idr_host1x_gather(windows, syncpoint_id=17, selector=1, picture_index=1)
        role_checks = ''.join(
            f'    assert(strcmp(nvenc_idr_roles[{i}].name, "{role}") == 0 && '
            f'nvenc_idr_roles[{i}].length == {session[role]} && '
            f'nvenc_idr_roles[{i}].prot == {dict(r=1, w=2, rw=3)[access.get(role, "rw")]});\n'
            for i, role in enumerate(roles))
        source = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define PAGE_SHIFT 12
#define PAGE_SIZE (1UL << PAGE_SHIFT)
#define SZ_4K PAGE_SIZE
#define SZ_128K (128 * 1024)
#define SZ_8K (8 * 1024)
#define SZ_16K (16 * 1024)
#define SZ_256K (256 * 1024)
#define static_assert _Static_assert
#define cpu_to_le32(x) (x)
#define U32_MAX UINT32_MAX
#define PAGE_ALIGN(n) (((n) + PAGE_SIZE - 1) & ~(PAGE_SIZE - 1))
#define GFP_KERNEL 0
#define __GFP_ZERO 0
#define IOMMU_READ 1
#define IOMMU_WRITE 2
#define ARRAY_SIZE(a) (sizeof(a) / sizeof(*(a)))
#define min_t(type, a, b) ((type)(a) < (type)(b) ? (type)(a) : (type)(b))
#define dev_info(dev, fmt, ...) do { (void)(dev); if (false) printf(fmt, __VA_ARGS__); } while (0)
#define dev_err(...)
typedef uint32_t u32, __le32;
typedef uint8_t u8;
typedef int8_t s8;
typedef uintptr_t dma_addr_t;
typedef uintptr_t phys_addr_t;
struct iova_domain { unsigned long next; };
struct iova { dma_addr_t base; };
struct iommu_domain { phys_addr_t pages[2048]; };
struct tegra_drm {
    struct iommu_domain *domain;
    bool use_explicit_iommu;
    struct { struct iova_domain domain; unsigned long limit, shift; } carveout;
};
struct device { int unused; };
struct firmware { size_t size; const u8 *data; };
struct host1x_client { bool group; u32 syncpts[1]; };
struct nvenc { struct device *dev; bool diagnostic_quarantined; struct { struct host1x_client base; struct tegra_drm *drm; } client; };
static u32 host1x_syncpt_id(u32 id) { return id; }
static u32 crc32_le(u32 seed, const u8 *buf, size_t length)
{
    (void)buf;
    return seed + length;
}
static int request_firmware_direct(const struct firmware **fw, const char *name,
                                   struct device *dev)
{
    (void)fw; (void)name; (void)dev;
    return -ENOENT;
}
static void release_firmware(const struct firmware *fw) { (void)fw; }
static bool fail_map, short_unmap;
static unsigned int releases, frees;
static int permissions;
static struct iommu_domain *iommu_get_domain_for_dev(void *dev) { return dev; }
static void *alloc_pages_exact(size_t bytes, int flags)
{
    (void)flags;
    return aligned_alloc(PAGE_SIZE, bytes);
}
static void free_pages_exact(void *buf, size_t bytes)
{
    assert(bytes % PAGE_SIZE == 0);
    frees++;
    free(buf);
}
static struct iova *alloc_iova(struct iova_domain *pool, unsigned long count,
                               unsigned long limit, bool align)
{
    if (pool->next + count - 1 > limit)
        return NULL;
    assert(!align);
    struct iova *slot = malloc(sizeof(*slot));
    slot->base = pool->next * PAGE_SIZE;
    pool->next += count;
    return slot;
}
static void __free_iova(struct iova_domain *pool, struct iova *slot)
{
    (void)pool;
    releases++;
    free(slot);
}
static dma_addr_t iova_dma_addr(struct iova_domain *pool, struct iova *slot)
{
    (void)pool;
    return slot->base;
}
static phys_addr_t virt_to_phys(void *memory) { return (phys_addr_t)memory; }
static phys_addr_t iommu_iova_to_phys(struct iommu_domain *domain, dma_addr_t address)
{
    return domain->pages[address / PAGE_SIZE];
}
static int iommu_map(struct iommu_domain *domain, dma_addr_t start, phys_addr_t physical,
                     size_t bytes, int prot, int flags)
{
    (void)flags;
    permissions = prot;
    if (fail_map)
        return -ENOMEM;  /* The kernel's map API rolls the failed call back. */
    for (size_t i = 0; i < bytes; i += PAGE_SIZE)
        domain->pages[(start + i) / PAGE_SIZE] = physical + i;
    return 0;
}
static size_t iommu_unmap(struct iommu_domain *domain, dma_addr_t start, size_t bytes)
{
    if (short_unmap)
        bytes -= PAGE_SIZE;
    for (size_t i = 0; i < bytes; i += PAGE_SIZE)
        domain->pages[(start + i) / PAGE_SIZE] = 0;
    return bytes;
}
static bool nvenc_submit_frame;
struct nvenc_idr_mapping;
static int nvenc_idr_submit(struct nvenc *nvenc, const struct nvenc_idr_mapping *map);
''' + SOURCE.read_text() + '\nstatic const __le32 expected[] = {' + ', '.join(map(hex, expected)) + '};\n' + r'''
static int nvenc_idr_submit(struct nvenc *nvenc, const struct nvenc_idr_mapping *map)
{
    (void)nvenc;
    (void)map;
    abort();  /* None of the tests below submits a job. */
}
int main(void)
{
    struct iommu_domain domain = {};
    struct tegra_drm tegra = { .domain = &domain, .use_explicit_iommu = true,
                               .carveout = { { 1 }, 2047, PAGE_SHIFT } };
    struct nvenc nv = { .dev = (struct device *)&domain, .client = { { true, {17} }, &tegra } };
''' + role_checks + r'''
    assert(nvenc_verify_idr_dma(&nv, false) == 0);
    assert(releases == 9 && frees == 9);
    assert(nvenc_idr_range_empty(&domain, 0, sizeof(domain.pages) / sizeof(phys_addr_t) * PAGE_SIZE));

    struct nvenc_idr_mapping map = {};
    tegra.carveout.domain.next = 1;
    nv.dev = NULL;
    assert(nvenc_verify_idr_dma(&nv, false) == -EOPNOTSUPP);
    assert(releases == 9 && frees == 9);

    fail_map = true;
    assert(nvenc_idr_map(&tegra, &nvenc_idr_roles[2], &map) == -ENOMEM);
    assert(!map.mapped && nvenc_idr_unmap(&tegra, &map) == 0);
    assert(releases == 10 && frees == 10);
    fail_map = false;

    map = (struct nvenc_idr_mapping){};
    assert(nvenc_idr_map(&tegra, &nvenc_idr_roles[2], &map) == 0);
    assert(permissions == IOMMU_WRITE);
    assert(map.length == 25 * PAGE_SIZE);
    assert(!iommu_iova_to_phys(&domain, map.start - PAGE_SIZE));
    assert(!iommu_iova_to_phys(&domain, map.start + map.length));
    short_unmap = true;
    assert(nvenc_idr_unmap(&tegra, &map) == -EIO);
    assert(releases == 10 && frees == 10);
    assert(iommu_iova_to_phys(&domain, map.start + map.length - PAGE_SIZE));
    short_unmap = false;
    assert(nvenc_idr_unmap(&tegra, &map) == 0);
    assert(releases == 11 && frees == 11);

    tegra.carveout.limit = 1;
    map = (struct nvenc_idr_mapping){};
    assert(nvenc_idr_map(&tegra, &nvenc_idr_roles[2], &map) == -ENOSPC);
    assert(nvenc_idr_unmap(&tegra, &map) == 0);
    assert(releases == 11 && frees == 12);

    struct nvenc_idr_mapping buffers[ARRAY_SIZE(nvenc_idr_roles)] = {};
    __le32 gather[NVENC_IDR_GATHER_WORDS];
    for (size_t i = 0; i < ARRAY_SIZE(buffers); i++)
        buffers[i].start = 0x100000 + i * 0x200000;
    assert(nvenc_idr_gather(buffers, 17, 1, &nvenc_session_frames[0], gather) == 44);
    assert(sizeof(expected) == 44 * sizeof(*gather));
    assert(memcmp(gather, expected, sizeof(expected)) == 0);
    assert(nvenc_idr_gather(buffers, 17, 0, &nvenc_session_frames[0], gather) == 44);
    assert(gather[1] == 17);
    assert(nvenc_idr_gather(buffers, 0, 0, &nvenc_session_frames[0], gather) == -EINVAL);
    assert(nvenc_idr_gather(buffers, 192, 0, &nvenc_session_frames[0], gather) == -EINVAL);
    assert(nvenc_idr_gather(buffers, 17, 2, &nvenc_session_frames[0], gather) == -EINVAL);

    /* Second P: setup 5, input 4, slot 1, reference slot 0, predictor 1 -> 0. */
    const struct nvenc_session_frame *p = &nvenc_session_frames[7];
    const u32 recon = buffers[NVENC_IDR_RECON].start, mepred = buffers[NVENC_IDR_MEPRED].start;
    const u32 input = buffers[NVENC_IDR_INPUT].start + 4 * 262144;
    const u32 methods[][2] = {
        { 0x1c0, 0x1903 }, { 0x1c1, 3 }, { 0x080, 1 },
        { 0x1c4, (buffers[NVENC_IDR_SETUP].start + 5 * 8192) >> 8 },
        { 0x1c6, buffers[NVENC_IDR_STATUS].start >> 8 },
        { 0x1c7, buffers[NVENC_IDR_BITSTREAM].start >> 8 },
        { 0x1c8, buffers[NVENC_IDR_HISTORY].start >> 8 },
        { 0x1c9, buffers[NVENC_IDR_RATE].start >> 8 },
        { 0x1cd, input >> 8 }, { 0x1d0, (input + SZ_128K) >> 8 }, { 0x1d1, (input + SZ_128K) >> 8 },
        { 0x1ce, (mepred + 4096) >> 8 }, { 0x1cf, mepred >> 8 }, { 0x100, recon >> 8 },
        { 0x1cb, (buffers[NVENC_IDR_MOTION].start + 16384) >> 8 },
        { 0x1cc, (recon + 262144) >> 8 }, { 0x0c0, 0x100 },
    };
    assert(p->type == NVENC_TYPE_P);
    assert(nvenc_idr_gather(buffers, 17, 1, p, gather) == 53);
    assert(gather[0] == 0x100b0001 && gather[1] == (1 << 8 | 17));
    for (size_t i = 0; i < ARRAY_SIZE(methods); i++)
        assert(gather[2 + 3 * i] == 0x10100002 && gather[3 + 3 * i] == methods[i][0] &&
               gather[4 + 3 * i] == methods[i][1]);
    struct nvenc_session_frame bad = *p;
    bad.reference = -1;
    assert(nvenc_idr_gather(buffers, 17, 1, &bad, gather) == -EINVAL);
    bad = *p; bad.reference = 1;
    assert(nvenc_idr_gather(buffers, 17, 1, &bad, gather) == -EINVAL);
    bad = nvenc_session_frames[0]; bad.reference = 1;
    assert(nvenc_idr_gather(buffers, 17, 1, &bad, gather) == -EINVAL);
    bad = *p; bad.input = 5;
    assert(nvenc_idr_gather(buffers, 17, 1, &bad, gather) == -EINVAL);

    tegra.carveout.limit = 2047;
    tegra.carveout.domain.next = 1;
    nv.dev = (struct device *)&domain;
    assert(nvenc_verify_idr_dma(&nv, true) == -ENOENT);
    assert(releases == 20 && frees == 21);
    assert(nvenc_idr_range_empty(&domain, 0, sizeof(domain.pages) / sizeof(phys_addr_t) * PAGE_SIZE));
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path/'check.c').write_text(source)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                            str(path/'check.c'), '-o', str(path/'check')], check=True)
            subprocess.run([str(path/'check')], check=True, timeout=5)
