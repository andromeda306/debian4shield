// Exercise the headless libva ABI with a test-only DRM shim and /dev/null FD.
// No engine submissions, buffers, render nodes or video decode are involved.
#include <cstdio>
#include <dlfcn.h>
#include <fcntl.h>
#include <unistd.h>
#include <va/va_backend.h>
#include <va/va_drmcommon.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 64;
    void *handle = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    using Init = VAStatus (*)(VADriverContextP);
    auto init = reinterpret_cast<Init>(dlsym(handle, "__vaDriverInit_1_0"));
    int fd = open("/dev/null", O_RDWR | O_CLOEXEC);
    if (!init || fd < 0) return 2;
    for (int iteration = 0; iteration < 8; ++iteration) {
        VADriverContext context = {};
        VADriverVTable table = {};
        drm_state state = {};
        context.vtable = &table;
        context.drm_state = &state;
        state.fd = fd;
        if (init(&context) != VA_STATUS_SUCCESS) return 3;
        VAProfile profiles[32] = {};
        int count = 0;
        if (table.vaQueryConfigProfiles(&context, profiles, &count) != VA_STATUS_SUCCESS || count != 4) return 4;
        bool mpeg2 = false;
        for (int index = 0; index < count; ++index) {
            if (profiles[index] == VAProfileMPEG2Main) mpeg2 = true;
            VAEntrypoint entries[16] = {};
            int entries_count = 0;
            if (table.vaQueryConfigEntrypoints(&context, profiles[index], entries, &entries_count) != VA_STATUS_SUCCESS ||
                entries_count != 1 || entries[0] != VAEntrypointVLD) return 5;
        }
        if (!mpeg2 || table.vaTerminate(&context) != VA_STATUS_SUCCESS) return 6;
        // Driver owns only its duplicate, never the caller's file descriptor.
        if (fcntl(fd, F_GETFD) < 0) return 7;
    }
    close(fd);
    dlclose(handle);
    puts("PASS: mocked headless VA lifecycle/profile ABI and borrowed FD ownership; hardware decode NOT tested");
}
