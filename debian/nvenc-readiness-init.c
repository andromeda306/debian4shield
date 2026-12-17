#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <time.h>
#include <unistd.h>

#ifndef NVENC_RESET_TEST
#define NVENC_RESET_TEST 0
#endif
#ifndef NVENC_DMA_TEST
#define NVENC_DMA_TEST 0
#endif
#ifndef NVENC_IDR_PREPARE
#define NVENC_IDR_PREPARE 0
#endif

#ifndef NVENC_IDR_SUBMIT
#define NVENC_IDR_SUBMIT 0
#endif

#if NVENC_IDR_SUBMIT
int nvenc_export_idr(void);
#endif

#ifndef NVENC_IDR_LAN
#define NVENC_IDR_LAN 0
#endif

#if NVENC_IDR_LAN
int nvenc_export_session(const char *log, size_t length);

static char diagnostic[16384];
static size_t diagnostic_bytes;
static char summary[6][256];

static void collect_diagnostic(const char *line)
{
    const char *const markers[] = {
        "NVENC Host1x transport syncpoint", "NVENC class control syncpoint",
        "OP_DONE syncpoint", "NVENC before reset", "NVENC after failed IDR",
        "NVENC session:"
    };

    for (size_t index = 0; index < sizeof(markers) / sizeof(markers[0]); index++) {
        const char *marker = strstr(line, markers[index]);
        if (marker)
            snprintf(summary[index], sizeof(summary[index]), "%s", marker);
    }

    size_t length = strlen(line);
    if (length < sizeof(diagnostic) - diagnostic_bytes) {
        memcpy(diagnostic + diagnostic_bytes, line, length);
        diagnostic_bytes += length;
        diagnostic[diagnostic_bytes++] = '\n';
    }
}
#endif

int main(void)
{
    struct timespec start, now;
    char record[4096];
    bool idle = false, suspended = false;
    bool reset_done = false, idle_after_reset = false, dma_done = false, frame_ready = false;
    bool captured = false;
    int log;

    setvbuf(stdout, NULL, _IONBF, 0);
    puts(NVENC_IDR_SUBMIT ? "Darcy NVENC fixed IDR submission (RAM only)" :
         NVENC_IDR_PREPARE ? "Darcy NVENC fixed IDR preparation (RAM only)" :
         NVENC_DMA_TEST ? "Darcy NVENC guarded DMA check (RAM only)" :
         NVENC_RESET_TEST ? "Darcy NVENC reset check (RAM only)" :
                           "Darcy NVENC readiness (RAM only)");
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID, NULL) < 0)
        perror("mount devtmpfs");
    log = open("/dev/kmsg", O_RDONLY | O_NONBLOCK | O_CLOEXEC);
    if (log < 0) {
        perror("open /dev/kmsg");
    } else if (clock_gettime(CLOCK_MONOTONIC, &start) == 0) {
        do {
            ssize_t bytes = read(log, record, sizeof(record) - 1);
            if (bytes > 0) {
                record[bytes] = '\0';
                char *message = strchr(record, ';');
                if (message) {
                    /* The remaining /dev/kmsg lines are structured metadata. */
                    char *line_end = strchr(message + 1, '\n');
                    if (line_end)
                        *line_end = '\0';
                    message++;
#if NVENC_IDR_LAN
                    if (strstr(message, "544c0000") || strstr(message, "IP-Config:") ||
                        strstr(message, "tegra-smmu") || strstr(message, "tegra-mc"))
                        collect_diagnostic(message);
#endif
                    if (!strstr(message, "544c0000"))
                        continue;
                    puts(message);
                    if (strstr(message, "NVENC Falcon startup and idle observed"))
                        idle = true;
                    if (idle && strstr(message, "NVENC engine reset completed"))
                        reset_done = true;
                    if (reset_done && strstr(message, "NVENC Falcon idle after reset observed"))
                        idle_after_reset = true;
                    if (idle_after_reset && strstr(message, "NVENC fixed IDR prepared"))
                        frame_ready = true;
                    if (frame_ready && strstr(message, "NVENC fixed IDR captured:"))
                        captured = true;
                    if (idle_after_reset && strstr(message, "NVENC guarded DMA preflight passed"))
                        dma_done = true;
                    if (idle && (!NVENC_RESET_TEST || idle_after_reset) &&
                        (!NVENC_DMA_TEST || dma_done) &&
                        (!NVENC_IDR_PREPARE || frame_ready) &&
                        (!NVENC_IDR_SUBMIT || captured) &&
                        strstr(message, "NVENC runtime PM suspend after check: 0"))
                        suspended = true;
                }
            } else if (errno == EAGAIN) {
                if (suspended)
                    break;
                sleep(1);
            } else if (errno != EPIPE && errno != EINTR) {
                perror("read /dev/kmsg");
                break;
            }
        } while (clock_gettime(CLOCK_MONOTONIC, &now) == 0 &&
                 now.tv_sec - start.tv_sec < 20);
    }
    if (log >= 0)
        close(log);
#if NVENC_IDR_SUBMIT && NVENC_IDR_LAN
    {
        const char *result = suspended ? "PASS: NVENC session frames clean and runtime suspend observed" :
                                         "INCOMPLETE: NVENC session anomaly, cleanup or suspend marker missing";
        puts(result);
        collect_diagnostic(result);
        if (nvenc_export_session(diagnostic, diagnostic_bytes) < 0)
            puts("INCOMPLETE: session export failed");
        for (size_t index = 0; index < sizeof(summary) / sizeof(summary[0]); index++)
            if (summary[index][0])
                puts(summary[index]);
    }
#elif NVENC_IDR_SUBMIT
    if (suspended) {
        puts("PASS: NVENC session frames clean and runtime suspend observed");
        if (nvenc_export_idr() < 0)
            puts("INCOMPLETE: IDR export failed");
    } else {
        puts("INCOMPLETE: NVENC session anomaly, cleanup or suspend marker missing");
    }
#else
    if (NVENC_IDR_PREPARE)
        puts(suspended ? "PASS: fixed IDR gather and guarded DMA prepared" :
                         "INCOMPLETE: fixed IDR preparation, DMA or suspend marker missing");
    else if (NVENC_DMA_TEST)
        puts(suspended ? "PASS: Falcon restart, guarded DMA preflight and runtime suspend observed" :
                         "INCOMPLETE: Falcon restart, guarded DMA or suspend marker missing");
    else if (NVENC_RESET_TEST)
        puts(suspended ? "PASS: Falcon reset, restart and runtime suspend observed" :
                         "INCOMPLETE: Falcon reset, restart or suspend marker missing");
    else
        puts(suspended ? "PASS: Falcon idle and runtime suspend observed" :
                         "INCOMPLETE: Falcon idle or runtime suspend marker missing");
#endif
    puts("Diagnostic finished. Record this screen before returning to fastboot.");
    for (;;)
        pause();
}
