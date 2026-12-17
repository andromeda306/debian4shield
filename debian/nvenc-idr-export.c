/* Export one completed diagnostic to an explicitly marked USB stick. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <unistd.h>

#define USB_ROOT "/mnt"
#define USB_PART "/dev/sda1"
#define DEBUG_ROOT "/sys/kernel/debug"
#define USB_FLAGS (MS_NODEV | MS_NOSUID | MS_NOEXEC)

static int check_marker(void)
{
    const char marker[] = "shield-nvenc-idr";
    char contents[sizeof(marker) + 2];
    int fd = open(USB_ROOT "/NVENCTST.OK", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0)
        return -1;
    ssize_t size = read(fd, contents, sizeof(contents));
    close(fd);
    if (size >= (ssize_t)sizeof(marker) - 1 &&
        !memcmp(contents, marker, sizeof(marker) - 1) &&
        (size == (ssize_t)sizeof(marker) - 1 ||
         (size == (ssize_t)sizeof(marker) && contents[size - 1] == '\n') ||
         (size == (ssize_t)sizeof(marker) + 1 && !memcmp(contents + size - 2, "\r\n", 2))))
        return 0;
    errno = EINVAL;
    return -1;
}

static int export_blob(const char *source, const char *destination,
                       size_t minimum, size_t maximum)
{
    int input = open(source, O_RDONLY | O_CLOEXEC);
    if (input < 0)
        return -1;
    int output = open(destination, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    int result = -1;
    if (output < 0)
        goto out;

    size_t copied = 0;
    for (;;) {
        char buffer[4096];
        size_t limit = maximum - copied + 1;
        ssize_t count = read(input, buffer, limit > sizeof(buffer) ? sizeof(buffer) : limit);
        if (count < 0)
            goto out;
        if ((size_t)count > maximum - copied) {
            errno = EFBIG;
            goto out;
        }
        if (!count)
            break;
        for (ssize_t written = 0; written < count;) {
            ssize_t chunk = write(output, buffer + written, count - written);
            if (chunk <= 0) {
                if (!chunk)
                    errno = EIO;
                goto out;
            }
            written += chunk;
        }
        copied += count;
    }
    if (copied < minimum) {
        errno = EINVAL;
        goto out;
    }
    result = fsync(output);
out:
    if (output >= 0 && close(output) < 0)
        result = -1;
    close(input);
    return result;
}

int nvenc_export_idr(void)
{
    char *device = NULL;
    int directory = -1;
    int result = -1;
    const char *stage = "mount export environment";

    if (mkdir("/sys", 0755) < 0 || mkdir(USB_ROOT, 0755) < 0 ||
        mount("sysfs", "/sys", "sysfs", USB_FLAGS, NULL) < 0 ||
        mount("debugfs", DEBUG_ROOT, "debugfs", USB_FLAGS, NULL) < 0)
        goto fail;

    puts("Looking for a marked FAT32 USB stick (45 seconds)...");
    for (unsigned int i = 0; i < 45 && access(USB_PART, F_OK) < 0; i++)
        sleep(1);
    stage = "confirm USB partition";
    device = realpath("/sys/class/block/sda1", NULL);
    if (!device)
        goto fail;
    if (!strstr(device, "/usb")) {
        errno = ENODEV;
        goto fail;
    }
    stage = "mount USB read-only";
    if (mount(USB_PART, USB_ROOT, "vfat", USB_FLAGS | MS_RDONLY,
              "codepage=437,iocharset=iso8859-1") < 0)
        goto fail;

    stage = "validate NVENCTST.OK";
    if (check_marker() < 0)
        goto unmount;
    stage = "remount marked USB";
    if (mount(NULL, USB_ROOT, NULL, USB_FLAGS | MS_REMOUNT, NULL) < 0)
        goto unmount;
    stage = "create empty capture directory NVENC001";
    if (mkdir(USB_ROOT "/NVENC001", 0700) < 0)
        goto unmount;
    stage = "write and sync capture";
    if (export_blob(DEBUG_ROOT "/nvenc-idr-status", USB_ROOT "/NVENC001/STATUS.BIN", 128, 128) < 0 ||
        export_blob(DEBUG_ROOT "/nvenc-idr-bitstream", USB_ROOT "/NVENC001/FRAME.264", 1, 100864) < 0)
        goto unmount;
    directory = open(USB_ROOT "/NVENC001", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (directory < 0 || syncfs(directory) < 0)
        goto unmount;
    result = 0;
unmount:
    if (result)
        perror(stage);
    if (directory >= 0)
        close(directory);
    if (umount(USB_ROOT) < 0) {
        perror("unmount capture USB");
        result = -1;
    }
    free(device);
    if (result == 0)
        puts("PASS: STATUS.BIN and FRAME.264 synced and USB unmounted");
    return result;
fail:
    perror(stage);
    free(device);
    return -1;
}
