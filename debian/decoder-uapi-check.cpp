// Compile against driver and kernel headers separately, then compare output.
#include <cstdio>
int main()
{
#define ROW(n) printf("%s %llu\n", #n, static_cast<unsigned long long>(n));
    ROW(DRM_IOCTL_TEGRA_CHANNEL_OPEN)
    ROW(DRM_IOCTL_TEGRA_CHANNEL_CLOSE)
    ROW(DRM_IOCTL_TEGRA_CHANNEL_MAP)
    ROW(DRM_IOCTL_TEGRA_CHANNEL_UNMAP)
    ROW(DRM_IOCTL_TEGRA_CHANNEL_SUBMIT)
    ROW(DRM_IOCTL_TEGRA_SYNCPOINT_ALLOCATE)
    ROW(DRM_IOCTL_TEGRA_SYNCPOINT_FREE)
    ROW(DRM_IOCTL_TEGRA_SYNCPOINT_WAIT)
    ROW(DRM_IOCTL_TEGRA_GEM_CREATE)
    ROW(DRM_IOCTL_TEGRA_GEM_MMAP)
    ROW(sizeof(struct drm_tegra_submit_buf))
    ROW(sizeof(struct drm_tegra_submit_cmd))
}
