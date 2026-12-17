// SPDX-License-Identifier: GPL-2.0
/* Included after the session mapping and gather definitions. */

#include <asm/cacheflush.h>
#include <linux/completion.h>
#include <linux/debugfs.h>
#include <linux/ktime.h>
#include <linux/math.h>
#include <linux/minmax.h>
#include <linux/slab.h>
#include <linux/unaligned.h>

struct nvenc_idr_retirement {
	struct completion done;
	bool cancelled;
};

static atomic_t nvenc_idr_started = ATOMIC_INIT(0);
static u8 nvenc_idr_status[NVENC_IDR_STATUS_HEADER_BYTES];
static u8 nvenc_idr_bitstream[NVENC_IDR_BITSTREAM_BYTES];
static struct debugfs_blob_wrapper nvenc_idr_status_blob = {
	.data = nvenc_idr_status,
	.size = sizeof(nvenc_idr_status),
};
static struct debugfs_blob_wrapper nvenc_idr_bitstream_blob = {
	.data = nvenc_idr_bitstream,
};

/*
 * One record per submitted frame: le32 magic, frame number, elapsed
 * microseconds, bitstream bytes and anomaly flags, then the 128-byte
 * completion and the bitstream. Only failed bounds suppress the bitstream;
 * other anomalies are recorded and the session continues.
 */
#define NVENC_SESSION_MAGIC 0x3252564e /* "NVR2" */
#define NVENC_SESSION_HEADER 20
#define NVENC_SESSION_BYTES (1024 * 1024)
#define NVENC_IDR_POISON 0xa5
#define NVENC_FLAG_STATUS BIT(0)
#define NVENC_FLAG_TYPE BIT(1)
#define NVENC_FLAG_INDEX BIT(2)
#define NVENC_FLAG_SLICES BIT(3)
#define NVENC_FLAG_BOUNDS BIT(7)

static u8 nvenc_session[NVENC_SESSION_BYTES];
static struct debugfs_blob_wrapper nvenc_session_blob = {
	.data = nvenc_session,
};

struct nvenc_session_result {
	unsigned int recorded, clean, bounds;
	bool published;
};

static void nvenc_idr_retire_job(struct host1x_job *job)
{
	struct nvenc_idr_retirement *retired = job->user_data;

	retired->cancelled = job->cancelled;
	complete(&retired->done);
}

/* Validate one completion and append its record. */
static int nvenc_session_record(struct nvenc *nvenc, const struct nvenc_idr_mapping *map,
				unsigned int n, s64 elapsed_us, struct nvenc_session_result *result)
{
	const struct nvenc_session_frame *f = &nvenc_session_frames[n];
	const u8 *status = map[NVENC_IDR_STATUS].memory;
	const u8 *bitstream = map[NVENC_IDR_BITSTREAM].memory;
	u32 index = get_unaligned_le32(status), firmware_status = get_unaligned_le32(status + 4);
	u32 bits = get_unaligned_le32(status + 8);
	u16 type = get_unaligned_le16(status + 16), slices = get_unaligned_le16(status + 18);
	u32 first = get_unaligned_le32(status + 32), last = get_unaligned_le32(status + 36);
	size_t offset = nvenc_session_blob.size, size = 0;
	u32 flags = 0, crc = 0;
	u8 *record;

	/* The encoder writes ceil(bits / 8) bytes; the reported last offset is
	 * one past them on this firmware. R32.7.6 BitsAvailable rejects the
	 * upper 30-bit microcode error field; low status 2 has been observed.
	 */
	if (!first && bits && bits <= NVENC_IDR_BITSTREAM_BYTES * 8 &&
	    DIV_ROUND_UP(bits, 8) <= (size_t)last + 1 && last < NVENC_IDR_BITSTREAM_BYTES)
		size = DIV_ROUND_UP(bits, 8);
	else
		flags |= NVENC_FLAG_BOUNDS;
	if (firmware_status & ~2U)
		flags |= NVENC_FLAG_STATUS;
	if (type != f->type)
		flags |= NVENC_FLAG_TYPE;
	if (index != f->picture_index)
		flags |= NVENC_FLAG_INDEX;
	if (!slices || slices > 256)
		flags |= NVENC_FLAG_SLICES;

	if (NVENC_SESSION_HEADER + NVENC_IDR_STATUS_HEADER_BYTES + size >
	    sizeof(nvenc_session) - offset)
		return -ENOSPC;
	record = nvenc_session + offset;
	put_unaligned_le32(NVENC_SESSION_MAGIC, record);
	put_unaligned_le32(n, record + 4);
	put_unaligned_le32(clamp_t(s64, elapsed_us, 0, U32_MAX), record + 8);
	put_unaligned_le32(size, record + 12);
	put_unaligned_le32(flags, record + 16);
	memcpy(record + NVENC_SESSION_HEADER, status, NVENC_IDR_STATUS_HEADER_BYTES);
	memcpy(record + NVENC_SESSION_HEADER + NVENC_IDR_STATUS_HEADER_BYTES, bitstream, size);
	nvenc_session_blob.size = offset + NVENC_SESSION_HEADER + NVENC_IDR_STATUS_HEADER_BYTES + size;

	if (size)
		crc = crc32_le(0, bitstream, size);
	if (size && !result->recorded) {
		memcpy(nvenc_idr_status, status, sizeof(nvenc_idr_status));
		memcpy(nvenc_idr_bitstream, bitstream, size);
		nvenc_idr_bitstream_blob.size = size;
	}
	result->recorded++;
	if (!flags)
		result->clean++;
	if (flags & NVENC_FLAG_BOUNDS)
		result->bounds++;
	dev_info(nvenc->dev, "NVENC session frame %u/%zu (%s): %lld us, index=%u status=%#x bits=%u type=%u slices=%u range=%u..%u, %zu bytes, CRC32 %08x, flags %#x\n",
		 n, ARRAY_SIZE(nvenc_session_frames), f->type == NVENC_TYPE_P ? "P" : "IDR",
		 elapsed_us, index, firmware_status, bits, type, slices, first, last, size, crc, flags);
	return 0;
}

static void nvenc_session_publish(struct nvenc *nvenc, struct nvenc_session_result *result)
{
	if (result->published)
		return;
	result->published = true;
	if (IS_ERR_OR_NULL(debugfs_create_blob("nvenc-idr-status", 0400, NULL, &nvenc_idr_status_blob)) ||
	    IS_ERR_OR_NULL(debugfs_create_blob("nvenc-idr-bitstream", 0400, NULL, &nvenc_idr_bitstream_blob)) ||
	    IS_ERR_OR_NULL(debugfs_create_blob("nvenc-idr-session", 0400, NULL, &nvenc_session_blob)))
		dev_err(nvenc->dev, "NVENC session debugfs export failed\n");
	dev_info(nvenc->dev, "NVENC session: %u/%zu frames recorded, %u clean, %u without valid bounds\n",
		 result->recorded, ARRAY_SIZE(nvenc_session_frames), result->clean, result->bounds);
}

static int nvenc_idr_job(struct nvenc *nvenc, const char *stage, unsigned int class,
			 const __le32 *gather, unsigned int words)
{
	struct nvenc_idr_retirement *retired;
	struct host1x_client *client = &nvenc->client.base;
	struct host1x_syncpt *syncpt = client->syncpts[0];
	struct host1x_job *job;
	struct host1x_bo *bo;
	u32 before, target, observed = 0, actual;
	int err;

	retired = kzalloc_obj(*retired);
	if (!retired)
		return -ENOMEM;
	init_completion(&retired->done);
	bo = tegra_drm_nvenc_gather(nvenc->dev, gather, words);
	if (IS_ERR(bo)) {
		err = PTR_ERR(bo);
		goto free_retired;
	}
	job = host1x_job_alloc(nvenc->channel, 1, 0, true);
	if (!job) {
		err = -ENOMEM;
		goto put_bo;
	}

	job->client = client;
	job->class = class;
	job->syncpt = host1x_syncpt_get(syncpt);
	job->syncpt_incrs = 1;
	job->serialize = true;
	job->syncpt_recovery = false;
	job->timeout = 1000;
	job->user_data = retired;
	job->release = nvenc_idr_retire_job;
	host1x_job_add_gather(job, bo, words, 0);
	err = host1x_job_pin(job, nvenc->dev);
	if (err)
		goto put_job;

	before = host1x_syncpt_read(syncpt);
	dev_info(nvenc->dev, "NVENC %s submitting with syncpoint %u starting at %u\n",
		 stage, host1x_syncpt_id(syncpt), before);
	err = host1x_job_submit(job);
	if (err) {
		host1x_job_unpin(job);
		goto put_job;
	}

	target = job->syncpt_end;
	err = host1x_syncpt_wait(syncpt, target, msecs_to_jiffies(1500), &observed);
	host1x_job_put(job);
	host1x_bo_put(bo);
	/* Wait for CDMA to drop its job reference before calling channel_stop. */
	if (!wait_for_completion_timeout(&retired->done, msecs_to_jiffies(1500))) {
		nvenc->diagnostic_quarantined = true;
		return -ETIMEDOUT; /* Keep retirement callback storage and DMA alive. */
	}
	actual = host1x_syncpt_read(syncpt);
	if (retired->cancelled || target != before + 1 || observed != target || actual != target)
		err = err ?: -EIO;
	dev_info(nvenc->dev, "NVENC %s syncpoint: target=%u observed=%u actual=%u cancelled=%u result=%d\n",
		 stage, target, observed, actual, retired->cancelled, err);
	goto free_retired;

put_job:
	host1x_job_put(job);
put_bo:
	host1x_bo_put(bo);
free_retired:
	kfree(retired);
	return err;
}

static int nvenc_idr_submit(struct nvenc *nvenc, const struct nvenc_idr_mapping *map)
{
	struct host1x_client *client = &nvenc->client.base;
	u32 syncpoint = host1x_syncpt_id(client->syncpts[0]);
	/* Host1x class method 0, condition 0 (immediate), one increment. */
	const __le32 transport[] = { cpu_to_le32(0x20000001), cpu_to_le32(syncpoint) };
	__le32 encoder_control[4], frame[NVENC_IDR_GATHER_WORDS + 2];
	struct nvenc_session_result result = {};
	bool frame_attempted = false;
	unsigned int i, n, completed = 0;
	u32 frame_start = 0;
	int err, reset_err, words;

	if (atomic_cmpxchg(&nvenc_idr_started, 0, 1))
		return -EBUSY;

	words = nvenc_idr_gather(map, syncpoint, 0, &nvenc_session_frames[0], frame);
	if (words < 0)
		return words;
	encoder_control[0] = frame[0];
	encoder_control[1] = frame[1];
	encoder_control[2] = transport[0];
	encoder_control[3] = transport[1];

	err = nvenc_idr_job(nvenc, "Host1x transport", HOST1X_CLASS_HOST1X,
			   transport, ARRAY_SIZE(transport));
	if (!err) {
		dev_info(nvenc->dev, "NVENC Host1x transport passed\n");
		err = nvenc_idr_job(nvenc, "class control", client->class,
				   encoder_control, ARRAY_SIZE(encoder_control));
	}
	if (!err) {
		dev_info(nvenc->dev, "NVENC class control passed\n");
		frame_start = host1x_syncpt_read(client->syncpts[0]);
	}
	for (n = 0; !err && n < ARRAY_SIZE(nvenc_session_frames); n++) {
		ktime_t begin;
		s64 elapsed_us;

		words = nvenc_idr_gather(map, syncpoint, 0, &nvenc_session_frames[n], frame);
		if (words < 0) {
			err = words;
			break;
		}
		/* R32.7.6 NvRmStreamFlush adds method 0, condition 1 (OP_DONE). */
		frame[words] = transport[0];
		frame[words + 1] = cpu_to_le32(0x100 | syncpoint);
		/* Fresh output must replace a known pattern on every frame. */
		memset(map[NVENC_IDR_BITSTREAM].memory, NVENC_IDR_POISON, map[NVENC_IDR_BITSTREAM].length);
		memset(map[NVENC_IDR_STATUS].memory, NVENC_IDR_POISON, map[NVENC_IDR_STATUS].length);
		/* These guarded pages use explicit IOMMU mappings, not dma_map(). */
		for (i = 0; i < ARRAY_SIZE(nvenc_idr_roles); i++) {
			unsigned long start = (unsigned long)map[i].memory;

			dcache_clean_inval_poc(start, start + map[i].length);
		}
		frame_attempted = true;
		begin = ktime_get();
		err = nvenc_idr_job(nvenc, nvenc_session_frames[n].type == NVENC_TYPE_P ?
				   "session P OP_DONE" : "session IDR OP_DONE",
				   client->class, frame, words + 2);
		elapsed_us = ktime_us_delta(ktime_get(), begin);
		if (err)
			break;
		completed++;
		/* The OP_DONE fence retired; read this frame before the next one. */
		for (i = NVENC_IDR_BITSTREAM; i <= NVENC_IDR_STATUS; i++) {
			unsigned long start = (unsigned long)map[i].memory;

			dcache_inval_poc(start, start + map[i].length);
		}
		err = nvenc_session_record(nvenc, map, n, elapsed_us, &result);
	}
	if (nvenc->diagnostic_quarantined) {
		nvenc_session_publish(nvenc, &result);
		return err;
	}

	host1x_channel_stop(nvenc->channel);
	if (err)
		dev_info(nvenc->dev, "NVENC before reset: idle=%08x cpuctl=%08x itfen=%08x debug=%08x\n",
			 readl(nvenc->regs + FALCON_IDLESTATE), readl(nvenc->regs + FALCON_CPUCTL),
			 readl(nvenc->regs + FALCON_ITFEN), readl(nvenc->regs + NVENC_FALCON_DEBUGINFO));
	reset_err = nvenc_reset_falcon(nvenc);
	if (reset_err) {
		nvenc->diagnostic_quarantined = true;
		nvenc_session_publish(nvenc, &result);
		return reset_err;
	}
	if (err && frame_attempted) {
		const u8 *status = map[NVENC_IDR_STATUS].memory;
		unsigned long start = (unsigned long)status;

		dcache_inval_poc(start, start + map[NVENC_IDR_STATUS].length);
		dev_info(nvenc->dev, "NVENC after failed IDR: index=%u errors=%#x bits=%u\n",
			 get_unaligned_le32(status), get_unaligned_le32(status + 4),
			 get_unaligned_le32(status + 8));
	}
	if (!err && host1x_syncpt_read(client->syncpts[0]) != frame_start + completed) {
		dev_err(nvenc->dev, "NVENC syncpoint changed after job retirement\n");
		err = -EIO;
	}
	nvenc_session_publish(nvenc, &result);
	if (err)
		return err;
	if (result.clean != ARRAY_SIZE(nvenc_session_frames))
		return -EIO;
	dev_info(nvenc->dev, "NVENC fixed IDR captured: session of %zu clean frames\n",
		 ARRAY_SIZE(nvenc_session_frames));
	return 0;
}
