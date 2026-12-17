// Host/QEMU integration-test shim only. Never deploy or preload on the Shield.
#include <cstdlib>
#include <cstring>
#include <xf86drm.h>
extern "C" drmVersionPtr drmGetVersion(int)
{
    auto version = static_cast<drmVersionPtr>(calloc(1, sizeof(drmVersion)));
    version->name = strdup("tegra");
    version->name_len = 5;
    return version;
}
extern "C" void drmFreeVersion(drmVersionPtr version)
{
    free(version->name);
    free(version);
}
