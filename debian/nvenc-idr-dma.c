// SPDX-License-Identifier: GPL-2.0
/* Included by the isolated Tegra DRM NVENC diagnostic. */

enum nvenc_idr_buffer {
	NVENC_IDR_INPUT,
	NVENC_IDR_SETUP,
	NVENC_IDR_BITSTREAM,
	NVENC_IDR_STATUS,
	NVENC_IDR_HISTORY,
	NVENC_IDR_RATE,
	NVENC_IDR_MOTION,
	NVENC_IDR_RECON,
	NVENC_IDR_MEPRED,
};

/* One RAM-only session: several inputs and setups, two picture slots. */
#define NVENC_SESSION_INPUTS 5
#define NVENC_SESSION_INPUT_BYTES SZ_256K
#define NVENC_SESSION_SETUPS 8
#define NVENC_SESSION_SETUP_STRIDE SZ_8K
#define NVENC_SESSION_SLOTS 2
#define NVENC_SESSION_MOTION_BYTES SZ_16K
#define NVENC_SESSION_RECON_BYTES SZ_256K
#define NVENC_SESSION_MEPRED_STRIDE SZ_4K
#define NVENC_SESSION_METHODS 17
#define NVENC_IDR_GATHER_WORDS (2 + 3 * NVENC_SESSION_METHODS)
#define NVENC_IDR_CHROMA_OFFSET SZ_128K
#define NVENC_IDR_BITSTREAM_BYTES 100864
#define NVENC_IDR_STATUS_HEADER_BYTES 128
#define NVENC_TYPE_P 0
#define NVENC_TYPE_IDR 3

struct nvenc_session_frame {
	u8 type, setup, input, picture_index, slot;
	s8 reference;
	u8 mepred;
};

/* Keep in step with FRAMES in debian/prepare-nvenc-session.py. */
static const struct nvenc_session_frame nvenc_session_frames[] = {
	{ NVENC_TYPE_IDR, 0, 0, 1, 0, -1, 0 },	/* Hardware-tested baseline */
	{ NVENC_TYPE_IDR, 1, 0, 1, 0, -1, 0 },	/* Whole-buffer slice limit */
	{ NVENC_TYPE_IDR, 2, 1, 1, 0, -1, 0 },	/* QP 20 */
	{ NVENC_TYPE_IDR, 0, 1, 1, 0, -1, 0 },	/* QP 28 */
	{ NVENC_TYPE_IDR, 3, 1, 1, 0, -1, 0 },	/* QP 36 */
	{ NVENC_TYPE_IDR, 0, 2, 1, 0, -1, 0 },	/* Reference for the P frames */
	{ NVENC_TYPE_P, 4, 3, 2, 1, 0, 0 },	/* Non-reference P, POC 2 */
	{ NVENC_TYPE_P, 5, 4, 3, 1, 0, 1 },	/* Non-reference P, POC 4 */
};

struct nvenc_idr_role {
	const char *name;
	size_t length;
	int prot;
};

static const struct nvenc_idr_role nvenc_idr_roles[] = {
	[NVENC_IDR_INPUT] = { "input", NVENC_SESSION_INPUTS * NVENC_SESSION_INPUT_BYTES, IOMMU_READ },
	[NVENC_IDR_SETUP] = { "picture_setup", NVENC_SESSION_SETUPS * NVENC_SESSION_SETUP_STRIDE, IOMMU_READ },
	[NVENC_IDR_BITSTREAM] = { "bitstream", NVENC_IDR_BITSTREAM_BYTES, IOMMU_WRITE },
	[NVENC_IDR_STATUS] = { "status", 4224, IOMMU_WRITE },
	[NVENC_IDR_HISTORY] = { "history", 52224, IOMMU_READ | IOMMU_WRITE },
	[NVENC_IDR_RATE] = { "rate_process", 256, IOMMU_READ | IOMMU_WRITE },
	[NVENC_IDR_MOTION] = { "reference_motion", NVENC_SESSION_SLOTS * NVENC_SESSION_MOTION_BYTES, IOMMU_READ | IOMMU_WRITE },
	[NVENC_IDR_RECON] = { "reconstruction", NVENC_SESSION_SLOTS * NVENC_SESSION_RECON_BYTES, IOMMU_READ | IOMMU_WRITE },
	[NVENC_IDR_MEPRED] = { "me_predictor", 2 * NVENC_SESSION_MEPRED_STRIDE, IOMMU_READ | IOMMU_WRITE },
};

struct nvenc_idr_mapping {
	struct iova *reservation;
	void *memory;
	dma_addr_t start;
	size_t length;
	bool mapped;
};

static bool nvenc_idr_range_empty(struct iommu_domain *domain,
				  dma_addr_t start, size_t length)
{
	size_t offset;

	for (offset = 0; offset < length; offset += PAGE_SIZE)
		if (iommu_iova_to_phys(domain, start + offset))
			return false;

	return true;
}

static int nvenc_idr_map(struct tegra_drm *tegra, const struct nvenc_idr_role *role,
			 struct nvenc_idr_mapping *mapping)
{
	struct iova_domain *pool = &tegra->carveout.domain;
	unsigned long limit = min_t(unsigned long, tegra->carveout.limit,
				    U32_MAX >> PAGE_SHIFT);
	dma_addr_t base;
	size_t length = PAGE_ALIGN(role->length);
	size_t span = length + 2 * PAGE_SIZE;
	size_t offset;
	int err;

	mapping->length = length;
	mapping->memory = alloc_pages_exact(length, GFP_KERNEL | __GFP_ZERO);
	if (!mapping->memory)
		return -ENOMEM;

	mapping->reservation = alloc_iova(pool, span >> PAGE_SHIFT, limit, false);
	if (!mapping->reservation)
		return -ENOSPC;

	base = iova_dma_addr(pool, mapping->reservation);
	mapping->start = base + PAGE_SIZE;
	if (base > U32_MAX || span - 1 > U32_MAX - base)
		return -ERANGE;
	if (!nvenc_idr_range_empty(tegra->domain, base, span))
		return -EBUSY;

	err = iommu_map(tegra->domain, mapping->start, virt_to_phys(mapping->memory),
			length, role->prot, GFP_KERNEL);
	if (err) {
		/* iommu_map() rolls back a partial mapping. Keep backing pages
		 * reserved if any translation nevertheless survives the rollback.
		 */
		mapping->mapped = !nvenc_idr_range_empty(tegra->domain, mapping->start,
							length);
		return err;
	}

	mapping->mapped = true;
	for (offset = 0; offset < length; offset += PAGE_SIZE)
		if (iommu_iova_to_phys(tegra->domain, mapping->start + offset) !=
		    virt_to_phys(mapping->memory + offset))
			return -EIO;

	if (iommu_iova_to_phys(tegra->domain, base) ||
	    iommu_iova_to_phys(tegra->domain, mapping->start + length))
		return -EIO;

	return 0;
}

static int nvenc_idr_unmap(struct tegra_drm *tegra, struct nvenc_idr_mapping *mapping)
{
	if (mapping->mapped) {
		size_t unmapped = iommu_unmap(tegra->domain, mapping->start, mapping->length);

		if (unmapped != mapping->length ||
		    !nvenc_idr_range_empty(tegra->domain, mapping->start, mapping->length))
			return -EIO; /* Keep pages and IOVA reserved until reboot. */
	}

	if (mapping->reservation)
		__free_iova(&tegra->carveout.domain, mapping->reservation);
	if (mapping->memory)
		free_pages_exact(mapping->memory, mapping->length);

	return 0;
}

/*
 * Build one frame's gather from the guarded mappings. The order follows the
 * R32.7.6 Tegra210 feed at 0x2e4a8-0x2e9b8: P pictures add the ME predictor
 * ping-pong pair (0x1ce/0x1cf) and one luma base per reference slot
 * (0x100 + slot; chroma follows from the surface layout). Returns the word
 * count. The Host1x scheduler selects class 0x21 outside this gather.
 */
static int nvenc_idr_gather(const struct nvenc_idr_mapping *map, u32 syncpoint, u8 selector,
			    const struct nvenc_session_frame *f,
			    __le32 words[NVENC_IDR_GATHER_WORDS])
{
	const u32 input = map[NVENC_IDR_INPUT].start + f->input * NVENC_SESSION_INPUT_BYTES;
	const u32 chroma = (input + NVENC_IDR_CHROMA_OFFSET) >> 8;
	u32 methods[NVENC_SESSION_METHODS][2];
	unsigned int count = 0, i;

	if (!syncpoint || syncpoint >= 192 || selector > 1 ||
	    f->input >= NVENC_SESSION_INPUTS || f->setup >= NVENC_SESSION_SETUPS ||
	    f->slot >= NVENC_SESSION_SLOTS || f->mepred > 1 ||
	    (f->type == NVENC_TYPE_P) != (f->reference >= 0) ||
	    f->reference >= NVENC_SESSION_SLOTS || f->reference == f->slot ||
	    (f->type != NVENC_TYPE_P && f->type != NVENC_TYPE_IDR))
		return -EINVAL;

#define NVENC_METHOD(m, v) do { methods[count][0] = (m); methods[count][1] = (v); count++; } while (0)
	NVENC_METHOD(0x1c0, 0x1903);
	NVENC_METHOD(0x1c1, f->picture_index);
	NVENC_METHOD(0x080, 1);
	NVENC_METHOD(0x1c4, (map[NVENC_IDR_SETUP].start + f->setup * NVENC_SESSION_SETUP_STRIDE) >> 8);
	NVENC_METHOD(0x1c6, map[NVENC_IDR_STATUS].start >> 8);
	NVENC_METHOD(0x1c7, map[NVENC_IDR_BITSTREAM].start >> 8);
	NVENC_METHOD(0x1c8, map[NVENC_IDR_HISTORY].start >> 8);
	NVENC_METHOD(0x1c9, map[NVENC_IDR_RATE].start >> 8);
	NVENC_METHOD(0x1cd, input >> 8);
	NVENC_METHOD(0x1d0, chroma);
	NVENC_METHOD(0x1d1, chroma);
	if (f->type == NVENC_TYPE_P) {
		NVENC_METHOD(0x1ce, (map[NVENC_IDR_MEPRED].start +
				     f->mepred * NVENC_SESSION_MEPRED_STRIDE) >> 8);
		NVENC_METHOD(0x1cf, (map[NVENC_IDR_MEPRED].start +
				     (f->mepred ^ 1) * NVENC_SESSION_MEPRED_STRIDE) >> 8);
		NVENC_METHOD(0x100 + f->reference, (map[NVENC_IDR_RECON].start +
				     f->reference * NVENC_SESSION_RECON_BYTES) >> 8);
	}
	NVENC_METHOD(0x1cb, (map[NVENC_IDR_MOTION].start + f->slot * NVENC_SESSION_MOTION_BYTES) >> 8);
	NVENC_METHOD(0x1cc, (map[NVENC_IDR_RECON].start + f->slot * NVENC_SESSION_RECON_BYTES) >> 8);
	NVENC_METHOD(0x0c0, 0x100);
#undef NVENC_METHOD

	words[0] = cpu_to_le32(0x100b0001);
	words[1] = cpu_to_le32(selector << 8 | syncpoint);
	for (i = 0; i < count; i++) {
		words[2 + i * 3] = cpu_to_le32(0x10100002);
		words[3 + i * 3] = cpu_to_le32(methods[i][0]);
		words[4 + i * 3] = cpu_to_le32(methods[i][1]);
	}
	return 2 + 3 * count;
}

static int nvenc_idr_load(struct device *dev, struct nvenc_idr_mapping *map,
			  enum nvenc_idr_buffer role, const char *name)
{
	const struct firmware *fixture;
	int err;

	err = request_firmware_direct(&fixture, name, dev);
	if (err)
		return err;
	if (fixture->size != nvenc_idr_roles[role].length)
		err = -EINVAL;
	else
		memcpy(map[role].memory, fixture->data, fixture->size);
	release_firmware(fixture);
	return err;
}

/* Fixed job submission is embedded here by the diagnostic generator. */

static int nvenc_idr_prepare(struct nvenc *nvenc, struct nvenc_idr_mapping *map)
{
	__le32 gather[NVENC_IDR_GATHER_WORDS];
	u32 syncpoint = host1x_syncpt_id(nvenc->client.base.syncpts[0]);
	int err, words;

	err = nvenc_idr_load(nvenc->dev, map, NVENC_IDR_INPUT,
			     "nvidia/tegra210/nvenc-session-inputs.bin");
	if (err)
		return err;
	err = nvenc_idr_load(nvenc->dev, map, NVENC_IDR_SETUP,
			     "nvidia/tegra210/nvenc-session-setups.bin");
	if (err)
		return err;
	words = nvenc_idr_gather(map, syncpoint, 0, &nvenc_session_frames[0], gather);
	if (words < 0)
		return words;

	dev_info(nvenc->dev, "NVENC fixed IDR prepared: %d words, syncpoint %u, gather CRC32 %08x\n",
		 words, syncpoint, crc32_le(0, (const u8 *)gather, words * sizeof(*gather)));
	if (nvenc_submit_frame)
		return nvenc_idr_submit(nvenc, map);
	return 0;
}

/* Check the translations for all guarded windows before optional submission. */
static int nvenc_verify_idr_dma(struct nvenc *nvenc, bool prepare_frame)
{
	struct host1x_client *client = &nvenc->client.base;
	struct tegra_drm *tegra = nvenc->client.drm;
	struct nvenc_idr_mapping mappings[ARRAY_SIZE(nvenc_idr_roles)] = {};
	unsigned int i;
	int err = 0;

	if (!tegra || !client->group || !tegra->use_explicit_iommu ||
	    !tegra->domain || iommu_get_domain_for_dev(nvenc->dev) != tegra->domain ||
	    tegra->carveout.shift != PAGE_SHIFT || PAGE_SIZE != SZ_4K)
		return -EOPNOTSUPP;

	for (i = 0; i < ARRAY_SIZE(mappings); i++) {
		err = nvenc_idr_map(tegra, &nvenc_idr_roles[i], &mappings[i]);
		if (err) {
			dev_err(nvenc->dev, "NVENC DMA %s mapping failed: %d\n",
				nvenc_idr_roles[i].name, err);
			break;
		}
		dev_info(nvenc->dev, "NVENC DMA %s: %zu bytes, guard pages unmapped\n",
			 nvenc_idr_roles[i].name, mappings[i].length);
	}

	if (!err && prepare_frame)
		err = nvenc_idr_prepare(nvenc, mappings);

	if (nvenc->diagnostic_quarantined)
		return err;

	for (i = ARRAY_SIZE(mappings); i > 0; i--) {
		if (nvenc_idr_unmap(tegra, &mappings[i - 1])) {
			dev_err(nvenc->dev, "NVENC DMA %s unmap incomplete; keeping pages reserved\n",
				nvenc_idr_roles[i - 1].name);
			err = -EIO;
		}
	}

	return err;
}
