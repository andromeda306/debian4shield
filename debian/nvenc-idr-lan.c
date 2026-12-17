/* Serve one fixed diagnostic capture from RAM over the wired interface. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <ifaddrs.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define SESSION_LIMIT (1024 * 1024)
#define LOG_LIMIT 16384
#define CAPTURE_PORT 8081
#define CAPTURE_SECONDS 180
#define DEBUG_ROOT "/sys/kernel/debug"

static unsigned char capture[12 + SESSION_LIMIT + 1 + LOG_LIMIT];

static ssize_t read_blob(const char *name, void *buffer, size_t capacity)
{
    int fd = open(name, O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return -1;
    size_t size = 0;
    while (size < capacity) {
        ssize_t count = read(fd, (char *)buffer + size, capacity - size);
        if (count < 0) {
            close(fd);
            return -1;
        }
        if (count == 0)
            break;
        size += count;
    }
    close(fd);
    return size;
}

static int wired_address(struct in_addr *address)
{
    struct ifaddrs *interfaces;
    if (getifaddrs(&interfaces) < 0)
        return -1;

    int result = -1;
    for (struct ifaddrs *interface = interfaces; interface; interface = interface->ifa_next) {
        if (interface->ifa_addr && interface->ifa_addr->sa_family == AF_INET &&
            !strcmp(interface->ifa_name, "eth0")) {
            *address = ((struct sockaddr_in *)interface->ifa_addr)->sin_addr;
            result = 0;
            break;
        }
    }
    freeifaddrs(interfaces);
    if (result)
        errno = EADDRNOTAVAIL;
    return result;
}

static int send_all(int fd, const void *buffer, size_t size)
{
    const char *bytes = buffer;
    while (size) {
        ssize_t count = send(fd, bytes, size, MSG_NOSIGNAL);
        if (count <= 0)
            return -1;
        bytes += count;
        size -= count;
    }
    return 0;
}

static int receive_request(int fd, const char *path)
{
    char prefix[64];
    int prefix_size = snprintf(prefix, sizeof(prefix), "GET %s HTTP/1.", path);
    if (prefix_size < 0 || (size_t)prefix_size >= sizeof(prefix))
        return -1;
    char request[1025];
    size_t size = 0;
    struct timespec start, now;
    if (clock_gettime(CLOCK_MONOTONIC, &start) < 0)
        return -1;
    do {
        ssize_t count = recv(fd, request + size, sizeof(request) - size - 1, 0);
        if (count <= 0)
            return -1;
        size += count;
        request[size] = '\0';
        if (strstr(request, "\r\n\r\n"))
            return size > (size_t)prefix_size && !memcmp(request, prefix, prefix_size) ? 0 : -1;
    } while (size < sizeof(request) - 1 &&
             clock_gettime(CLOCK_MONOTONIC, &now) == 0 && now.tv_sec - start.tv_sec < 2);
    return -1;
}

static int serve_capture(const char *path, const void *data, size_t size)
{
    struct in_addr address;
    if (wired_address(&address) < 0)
        return -1;

    struct sockaddr_in endpoint = {
        .sin_family = AF_INET,
        .sin_port = htons(CAPTURE_PORT),
        .sin_addr = address,
    };
    char ip[INET_ADDRSTRLEN], header[160];
    int header_size = snprintf(header, sizeof(header),
                               "HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\n"
                               "Content-Length: %zu\r\nConnection: close\r\n\r\n", size);
    if (!inet_ntop(AF_INET, &address, ip, sizeof(ip)))
        return -1;

    int listener = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (listener < 0)
        return -1;

    int result = -1;
    const int reuse = 1;
    if (setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse)) < 0 ||
        bind(listener, (struct sockaddr *)&endpoint, sizeof(endpoint)) < 0 ||
        listen(listener, 2) < 0)
        goto out;

    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) < 0)
        goto out;
    time_t deadline = now.tv_sec + CAPTURE_SECONDS;
    printf("Download within %d seconds: http://%s:%d%s\n", CAPTURE_SECONDS, ip, CAPTURE_PORT, path);
    do {
        struct pollfd ready = { .fd = listener, .events = POLLIN };
        int events = poll(&ready, 1, 1000);
        if (events < 0)
            goto out;
        if (events == 0)
            continue;
        int client = accept4(listener, NULL, NULL, SOCK_CLOEXEC);
        if (client < 0)
            goto out;
        const struct timeval timeout = { .tv_sec = 2 };
        if (setsockopt(client, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) == 0 &&
            setsockopt(client, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) == 0 &&
            receive_request(client, path) == 0 &&
            send_all(client, header, header_size) == 0 &&
            send_all(client, data, size) == 0)
            result = 0;
        close(client);
        if (result == 0)
            break;
    } while (clock_gettime(CLOCK_MONOTONIC, &now) == 0 && now.tv_sec < deadline);
    if (result)
        errno = ETIMEDOUT;
out:
    close(listener);
    return result;
}

static void put_le32(unsigned char *p, unsigned int value)
{
    p[0] = value; p[1] = value >> 8; p[2] = value >> 16; p[3] = value >> 24;
}

/*
 * Serve one file for every outcome: "NVS1", record bytes and log bytes
 * (little-endian), then the kernel's frame records and the diagnostic log.
 */
int nvenc_export_session(const char *log, size_t length)
{
    if ((mkdir("/sys", 0755) < 0 && errno != EEXIST) ||
        mount("sysfs", "/sys", "sysfs", MS_NODEV | MS_NOSUID | MS_NOEXEC, NULL) < 0 ||
        mount("debugfs", DEBUG_ROOT, "debugfs", MS_NODEV | MS_NOSUID | MS_NOEXEC, NULL) < 0)
        perror("mount capture environment");

    ssize_t records = read_blob(DEBUG_ROOT "/nvenc-idr-session", capture + 12, SESSION_LIMIT + 1);
    if (records < 0)
        records = 0;
    if (records > SESSION_LIMIT || length > LOG_LIMIT) {
        fputs("Session capture has an invalid size\n", stderr);
        return -1;
    }
    memcpy(capture, "NVS1", 4);
    put_le32(capture + 4, records);
    put_le32(capture + 8, length);
    memcpy(capture + 12 + records, log, length);

    if (serve_capture("/nvenc-session.bin", capture, 12 + records + length) < 0) {
        perror("LAN session export");
        return -1;
    }
    printf("PASS: %zd record bytes and the log sent in nvenc-session.bin\n", records);
    return 0;
}
