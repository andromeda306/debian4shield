// No device access: validate dynamic symbols and rejection of invalid displays.
#include <cstdio>
#include <dlfcn.h>
#include <va/va_backend.h>
#include <va/va_drmcommon.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 64;
    void *handle = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    using Init = VAStatus (*)(VADriverContextP);
    auto init = reinterpret_cast<Init>(dlsym(handle, "__vaDriverInit_1_0"));
    if (!init || init(nullptr) != VA_STATUS_ERROR_INVALID_DISPLAY) return 2;
    VADriverContext context = {};
    VADriverVTable table = {};
    drm_state state = {};
    context.vtable = &table;
    context.drm_state = &state;
    state.fd = -1;
    if (init(&context) != VA_STATUS_ERROR_INVALID_DISPLAY) return 3;
    dlclose(handle);
    puts("PASS: ARM64 DSO resolves; invalid DRM displays rejected; no hardware opened");
}
