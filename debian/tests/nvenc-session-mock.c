/*
 * Host mock for debian/nvenc-idr-submit.c. Compiles the real session loop
 * against stub kernel APIs, a stub gather and a simulated encoder, then
 * checks poisoning, per-frame records, anomaly handling and publishing.
 */
#include <assert.h>
#include <errno.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32, __le32;
typedef long long s64;
typedef long long ktime_t;

#define U32_MAX 0xffffffffU
#define ARRAY_SIZE(a) (sizeof(a) / sizeof(*(a)))
#define cpu_to_le32(x) (x)
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define clamp_t(type, v, lo, hi) ((type)(v) < (type)(lo) ? (type)(lo) : \
				  (type)(v) > (type)(hi) ? (type)(hi) : (type)(v))
#define DIV_ROUND_UP(n, d) (((n) + (d) - 1) / (d))
#define BIT(n) (1U << (n))
#define IS_ERR(p) ((uintptr_t)(p) >= (uintptr_t)-4095)
#define PTR_ERR(p) ((long)(intptr_t)(p))
static inline int IS_ERR_OR_NULL(const void *p) { return !p || IS_ERR(p); }
#define kzalloc_obj(x) calloc(1, sizeof(x))
#define kfree free
#define msecs_to_jiffies(x) (x)

#define HOST1X_CLASS_HOST1X 1
#define NVENC_CLASS 0x21
#define NVENC_IDR_GATHER_WORDS 53
#define NVENC_IDR_BITSTREAM 2
#define NVENC_IDR_STATUS 3
#define NVENC_TYPE_P 0
#define NVENC_TYPE_IDR 3
#define NVENC_IDR_BITSTREAM_BYTES 100864
#define NVENC_IDR_STATUS_HEADER_BYTES 128
#define FALCON_IDLESTATE 0
#define FALCON_CPUCTL 4
#define FALCON_ITFEN 8
#define NVENC_FALCON_DEBUGINFO 12

static char log_text[65536];
static size_t log_bytes;
__attribute__((format(printf, 2, 3)))
static void mock_log(const void *dev, const char *format, ...)
{
	va_list args;

	(void)dev;
	va_start(args, format);
	log_bytes += vsnprintf(log_text + log_bytes, sizeof(log_text) - log_bytes, format, args);
	va_end(args);
}
#define dev_info mock_log
#define dev_err mock_log

typedef struct { int value; } atomic_t;
#define ATOMIC_INIT(v) { (v) }
static int atomic_cmpxchg(atomic_t *a, int before, int after)
{
	int old = a->value;

	if (old == before)
		a->value = after;
	return old;
}

struct completion { bool done; };
static void init_completion(struct completion *c) { c->done = false; }
static void complete(struct completion *c) { c->done = true; }
static int hang_frame;
static unsigned long wait_for_completion_timeout(struct completion *c, unsigned long t)
{
	(void)t;
	return c->done;
}

struct debugfs_blob_wrapper { void *data; size_t size; };
static int blobs;
static void *debugfs_create_blob(const char *name, int mode, void *parent,
				 struct debugfs_blob_wrapper *blob)
{
	(void)name; (void)mode; (void)parent;
	blobs++;
	return blob;
}

static u32 get_unaligned_le32(const void *p)
{
	const u8 *b = p;

	return b[0] | b[1] << 8 | b[2] << 16 | (u32)b[3] << 24;
}
static u16 get_unaligned_le16(const void *p)
{
	const u8 *b = p;

	return b[0] | b[1] << 8;
}
static void put_unaligned_le32(u32 v, void *p)
{
	u8 *b = p;

	b[0] = v; b[1] = v >> 8; b[2] = v >> 16; b[3] = v >> 24;
}
static u32 crc32_le(u32 crc, const u8 *p, size_t n)
{
	crc = ~crc;
	while (n--) {
		crc ^= *p++;
		for (int k = 0; k < 8; k++)
			crc = crc >> 1 ^ (0xedb88320U & -(crc & 1));
	}
	return ~crc;
}

static ktime_t clock_ns;
static ktime_t ktime_get(void) { return clock_ns; }
static s64 ktime_us_delta(ktime_t later, ktime_t earlier) { return (later - earlier) / 1000; }

static int cleans, invalidates, stops, resets, reads;
static void dcache_clean_inval_poc(unsigned long s, unsigned long e) { assert(e >= s); cleans++; }
static void dcache_inval_poc(unsigned long s, unsigned long e) { assert(e >= s); invalidates++; }

struct host1x_syncpt { u32 id, value; };
struct host1x_client { unsigned int class; struct host1x_syncpt *syncpts[1]; };
struct host1x_bo { int unused; };
struct host1x_job {
	struct host1x_client *client;
	unsigned int class, syncpt_incrs, timeout, words;
	struct host1x_syncpt *syncpt;
	bool serialize, syncpt_recovery, cancelled;
	void *user_data;
	void (*release)(struct host1x_job *job);
	u32 syncpt_end;
	const __le32 *gather;
};
struct nvenc {
	void *dev;
	unsigned char *regs;
	int channel;
	bool diagnostic_quarantined;
	struct { struct host1x_client base; } client;
};
struct nvenc_idr_mapping { void *memory; unsigned long length; };
static const int nvenc_idr_roles[9];
struct nvenc_session_frame { u8 type, setup, input, picture_index, slot; signed char reference; u8 mepred; };
static const struct nvenc_session_frame nvenc_session_frames[] = {
	{ NVENC_TYPE_IDR, 0, 0, 1, 0, -1, 0 }, { NVENC_TYPE_IDR, 1, 0, 1, 0, -1, 0 },
	{ NVENC_TYPE_IDR, 2, 1, 1, 0, -1, 0 }, { NVENC_TYPE_IDR, 0, 1, 1, 0, -1, 0 },
	{ NVENC_TYPE_IDR, 3, 1, 1, 0, -1, 0 }, { NVENC_TYPE_IDR, 0, 2, 1, 0, -1, 0 },
	{ NVENC_TYPE_P, 4, 3, 2, 1, 0, 0 }, { NVENC_TYPE_P, 5, 4, 3, 1, 0, 1 },
};
static int gathers;
static int nvenc_idr_gather(const struct nvenc_idr_mapping *map, u32 syncpoint, u8 selector,
			    const struct nvenc_session_frame *f, __le32 *words)
{
	int count = f->type == NVENC_TYPE_P ? 53 : 44;

	(void)map;
	gathers++;
	words[0] = 0x100b0001;
	words[1] = selector << 8 | syncpoint;
	for (int i = 2; i < count; i++)
		words[i] = (u32)(f - nvenc_session_frames) << 16 | i;
	return count;
}

/* Simulated encoder behaviour. */
static struct nvenc_idr_mapping *hw_map;
static int encodes, fail_frame, stale_frame, wrong_type_frame, poisoned_inputs;
static const __le32 *last_gather;
static struct host1x_bo gather_bo;
static struct host1x_bo *tegra_drm_nvenc_gather(void *dev, const __le32 *gather, unsigned int words)
{
	(void)dev; (void)words;
	last_gather = gather;
	return &gather_bo;
}
static struct host1x_job job_storage;
static struct host1x_job *host1x_job_alloc(int channel, int a, int b, bool c)
{
	(void)a; (void)b; (void)c;
	assert(channel == 1);
	memset(&job_storage, 0, sizeof(job_storage));
	return &job_storage;
}
static struct host1x_syncpt *host1x_syncpt_get(struct host1x_syncpt *s) { return s; }
static void host1x_job_add_gather(struct host1x_job *job, struct host1x_bo *bo, unsigned int words, int o)
{
	(void)bo; (void)o;
	job->words = words;
	job->gather = last_gather;
}
static int host1x_job_pin(struct host1x_job *job, void *dev) { (void)job; (void)dev; return 0; }
static void host1x_job_unpin(struct host1x_job *job) { (void)job; }
static u32 host1x_syncpt_read(struct host1x_syncpt *s) { return s->value; }
static u32 host1x_syncpt_id(struct host1x_syncpt *s) { return s->id; }
static void host1x_job_put(struct host1x_job *job) { (void)job; }
static void host1x_bo_put(struct host1x_bo *bo) { (void)bo; }

static void simulate_encode(unsigned int n, unsigned int words)
{
	const struct nvenc_session_frame *f = &nvenc_session_frames[n];
	u8 *status = hw_map[NVENC_IDR_STATUS].memory;
	u8 *bits = hw_map[NVENC_IDR_BITSTREAM].memory;
	u32 size = 600 + 10 * n;

	assert(words == (f->type == NVENC_TYPE_P ? 55u : 46u));
	encodes++;
	if (status[0] == 0xa5 && bits[0] == 0xa5 && bits[hw_map[NVENC_IDR_BITSTREAM].length - 1] == 0xa5)
		poisoned_inputs++;
	if (encodes == stale_frame)
		return; /* Completion without fresh output. */
	memset(status, 0, NVENC_IDR_STATUS_HEADER_BYTES);
	put_unaligned_le32(f->picture_index, status);
	put_unaligned_le32(2, status + 4);
	put_unaligned_le32(size * 8 - 3, status + 8);
	status[16] = encodes == wrong_type_frame ? 1 : f->type;
	status[18] = 28;
	put_unaligned_le32(0, status + 32);
	put_unaligned_le32(size, status + 36); /* One past the data, as on hardware. */
	for (u32 i = 0; i <= size; i++)
		bits[i] = (u8)(i * 7 + n);
}

static int host1x_job_submit(struct host1x_job *job)
{
	struct host1x_syncpt *s = job->syncpt;

	job->syncpt_end = s->value + 1;
	if (job->class == NVENC_CLASS && job->words > 4) {
		unsigned int n = job->gather[2] >> 16;

		assert(job->gather[job->words - 2] == 0x20000001 &&
		       job->gather[job->words - 1] == (0x100 | s->id));
		clock_ns += 900000 + encodes * 1000;
		if (encodes + 1 == hang_frame) {
			encodes++;
			return 0; /* Never retires. */
		}
		if (encodes + 1 == fail_frame) {
			encodes++;
			job->cancelled = true;
			job->release(job);
			return 0;
		}
		simulate_encode(n, job->words);
	}
	s->value++;
	job->release(job);
	return 0;
}
static int host1x_syncpt_wait(struct host1x_syncpt *s, u32 target, unsigned long t, u32 *observed)
{
	(void)t;
	*observed = s->value;
	return s->value >= target ? 0 : -EAGAIN;
}
static void host1x_channel_stop(int channel) { assert(channel == 1); stops++; }
static u32 readl(const unsigned char *p) { assert(p); reads++; return 0; }
static int nvenc_reset_falcon(struct nvenc *n) { assert(n->channel == 1); resets++; return 0; }

#include "../nvenc-idr-submit.c"

static u8 bitstream_memory[102400], status_memory[8192], other[9][64];

static void reset_mock(void)
{
	nvenc_idr_started.value = 0;
	nvenc_session_blob.size = 0;
	nvenc_idr_bitstream_blob.size = 0;
	encodes = fail_frame = stale_frame = wrong_type_frame = hang_frame = 0;
	poisoned_inputs = gathers = 0;
	cleans = invalidates = stops = resets = reads = blobs = 0;
	log_bytes = 0;
	log_text[0] = 0;
	memset(bitstream_memory, 0, sizeof(bitstream_memory));
	memset(status_memory, 0, sizeof(status_memory));
}

static size_t record_bytes(unsigned int n)
{
	return NVENC_SESSION_HEADER + NVENC_IDR_STATUS_HEADER_BYTES + 600 + 10 * n;
}

static int run(struct nvenc *nvenc, struct nvenc_idr_mapping *maps)
{
	hw_map = maps;
	nvenc->diagnostic_quarantined = false;
	return nvenc_idr_submit(nvenc, maps);
}

static const u8 *record_at(unsigned int n)
{
	size_t offset = 0;

	for (unsigned int i = 0; i < n; i++)
		offset += NVENC_SESSION_HEADER + NVENC_IDR_STATUS_HEADER_BYTES +
			  get_unaligned_le32(nvenc_session + offset + 12);
	return nvenc_session + offset;
}

int main(void)
{
	struct host1x_syncpt syncpt = { .id = 7 };
	struct nvenc nvenc = { .regs = (unsigned char *)other, .channel = 1,
			       .client = { { NVENC_CLASS, { &syncpt } } } };
	struct nvenc_idr_mapping maps[9];
	size_t all = 0;

	for (int i = 0; i < 9; i++)
		maps[i] = (struct nvenc_idr_mapping){ other[i], sizeof(other[i]) };
	maps[NVENC_IDR_BITSTREAM] = (struct nvenc_idr_mapping){ bitstream_memory, sizeof(bitstream_memory) };
	maps[NVENC_IDR_STATUS] = (struct nvenc_idr_mapping){ status_memory, sizeof(status_memory) };
	for (unsigned int n = 0; n < 8; n++)
		all += record_bytes(n);

	/* A clean session: every frame starts from poisoned output. */
	reset_mock();
	assert(run(&nvenc, maps) == 0);
	assert(encodes == 8 && poisoned_inputs == 8 && resets == 1 && stops == 1 && blobs == 3);
	assert(nvenc_session_blob.size == all);
	for (u32 n = 0; n < 8; n++) {
		const u8 *r = record_at(n);

		assert(get_unaligned_le32(r) == NVENC_SESSION_MAGIC && get_unaligned_le32(r + 4) == n);
		assert(get_unaligned_le32(r + 12) == 600 + 10 * n && get_unaligned_le32(r + 16) == 0);
		assert(r[NVENC_SESSION_HEADER + 16] == nvenc_session_frames[n].type);
	}
	assert(nvenc_idr_bitstream_blob.size == 600);
	assert(strstr(log_text, "NVENC session frame 7/8 (P)"));
	assert(strstr(log_text, "NVENC session: 8/8 frames recorded, 8 clean, 0 without valid bounds"));
	assert(strstr(log_text, "NVENC fixed IDR captured: session of 8 clean frames"));

	/* An unexpected type is recorded and the session continues. */
	reset_mock();
	wrong_type_frame = 7;
	assert(run(&nvenc, maps) == -EIO);
	assert(encodes == 8 && blobs == 3 && nvenc_session_blob.size == all);
	assert(get_unaligned_le32(record_at(6) + 16) == NVENC_FLAG_TYPE);
	assert(strstr(log_text, "8 clean") == NULL && strstr(log_text, "7 clean"));
	assert(!strstr(log_text, "NVENC fixed IDR captured"));

	/* Stale output fails bounds, keeps no bitstream, and the session continues. */
	reset_mock();
	stale_frame = 4;
	assert(run(&nvenc, maps) == -EIO);
	assert(encodes == 8 && blobs == 3);
	assert(get_unaligned_le32(record_at(3) + 12) == 0);
	assert(get_unaligned_le32(record_at(3) + 16) & NVENC_FLAG_BOUNDS);
	assert(nvenc_session_blob.size == all - 630);
	assert(strstr(log_text, "1 without valid bounds"));

	/* A cancelled job stops the session; earlier frames are still published. */
	reset_mock();
	fail_frame = 6;
	assert(run(&nvenc, maps) == -EAGAIN);
	assert(encodes == 6 && resets == 1 && blobs == 3 && reads == 4);
	assert(strstr(log_text, "5/8 frames recorded"));
	assert(strstr(log_text, "NVENC after failed IDR"));

	/* A hung job quarantines without reset, but records are published. */
	reset_mock();
	hang_frame = 3;
	assert(run(&nvenc, maps) == -ETIMEDOUT);
	assert(nvenc.diagnostic_quarantined && resets == 0 && stops == 0 && blobs == 3);
	assert(strstr(log_text, "2/8 frames recorded"));

	/* A second start is refused. */
	assert(run(&nvenc, maps) == -EBUSY);
	puts("PASS: session loop, poisoning, anomaly records, cancellation and quarantine");
	return 0;
}
