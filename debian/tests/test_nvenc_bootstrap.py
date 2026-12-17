import os
import subprocess
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
INTEGRATION = Path(os.environ.get(
    'SHIELD_NVENC_TEST_BUILD', ROOT/'build/nvenc-research/bootstrap-integration'))


def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start)
    depth = 1
    cursor = end+1
    while depth:
        if text[cursor] == '{':
            depth += 1
        elif text[cursor] == '}':
            depth -= 1
        cursor += 1
    return text[start:cursor]


class NvencBootstrapTests(unittest.TestCase):
    def test_actual_legacy_and_new_open_paths_deny_before_hardware_or_pm(self):
        generated = INTEGRATION/'source'
        if not generated.is_dir():
            self.skipTest('Optional host bootstrap integration unavailable')
        helper = function((generated/'drm.h').read_text(),
                          'static inline int tegra_drm_client_uapi_check(')
        legacy = function((generated/'drm.c').read_text(), 'static int tegra_client_open(')
        modern = function((generated/'uapi.c').read_text(), 'int tegra_drm_ioctl_channel_open(')
        source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <errno.h>
struct tegra_drm_client; struct tegra_drm_context;
struct host1x { int unused; };
struct host1x_client { void *dev; };
struct host1x_memory_context { int unused; };
struct tegra_drm_client_ops {
 int (*open_channel)(struct tegra_drm_client *,struct tegra_drm_context *);
 void (*close_channel)(struct tegra_drm_context *);
 int (*can_use_memory_ctx)(struct tegra_drm_client *,bool *);
};
struct tegra_drm_client {
 struct host1x_client base; void *shared_channel;
 unsigned version; const struct tegra_drm_client_ops *ops; bool deny_user_channels;
};
struct tegra_drm_context {
 void *channel; struct host1x_memory_context *memory_context;
 int mappings,id; struct tegra_drm_client *client;
};
struct tegra_drm_file { int contexts,legacy_contexts; };
struct tegra_drm { int unused; };
struct drm_device { void *dev_private; };
struct drm_file { void *driver_priv; };
struct drm_tegra_channel_open { uint32_t flags,host1x_class,context,version,capabilities; };
static int pm_calls,channel_calls,legacy_calls,allocations,frees,xa_calls;
static struct tegra_drm_context *stored;
static struct tegra_drm_client selected;
static int legacy_open(struct tegra_drm_client *client,struct tegra_drm_context *ctx)
 { (void)client;(void)ctx;legacy_calls++;return 0; }
static void legacy_close(struct tegra_drm_context *ctx) { (void)ctx; }
static struct tegra_drm_client_ops ops={legacy_open,legacy_close,NULL};
static int pm_resume(void) { pm_calls++;return 0; }
static void *channel_request(void) { channel_calls++;return &selected; }
static void *allocate(size_t bytes) { allocations++;return calloc(1,bytes); }
static void release(void *ptr) { frees++;free(ptr); }
static int allocate_context(uint32_t *id,struct tegra_drm_context *ctx)
 { xa_calls++;*id=1;stored=ctx;return 0; }
static struct tegra_drm_client *tegra_drm_find_client(struct tegra_drm *drm,uint32_t cl)
 { (void)drm;return cl==0x21 ? &selected : NULL; }
#define GFP_KERNEL 0
#define XA_FLAGS_ALLOC1 0
#define DEV_DMA_COHERENT 1
#define PIDTYPE_TGID 0
#define current NULL
#define tegra_drm_to_host1x(drm) ((struct host1x *)(drm))
#define pm_runtime_resume_and_get(dev) pm_resume()
#define pm_runtime_put(dev) ((void)(dev))
#define idr_alloc(array,ctx,start,end,flags) 3
#define kzalloc_obj(value) allocate(sizeof(value))
#define kfree(ptr) release(ptr)
#define host1x_channel_get(channel) channel_request()
#define host1x_channel_request(client) channel_request()
#define host1x_channel_put(channel) ((void)(channel))
#define device_iommu_mapped(dev) false
#define get_task_pid(task,type) NULL
#define put_pid(pid) ((void)(pid))
#define host1x_memory_context_alloc(host,dev,pid) ((void)(host),(void)(dev),(void)(pid),(struct host1x_memory_context *)0)
#define host1x_memory_context_put(ctx) ((void)(ctx))
#define IS_ERR(ptr) false
#define PTR_ERR(ptr) (-EIO)
#define XA_LIMIT(start,end) 0
#define xa_alloc(array,id,ctx,limit,flags) ((void)(array),allocate_context(id,ctx))
#define xa_init_flags(array,flags) ((void)(array))
#define device_get_dma_attr(dev) DEV_DMA_COHERENT
#define DRM_TEGRA_CHANNEL_CAP_CACHE_COHERENT 1
'''+helper+'\n'+legacy+'\n'+modern+r'''
int main(void) {
 struct tegra_drm_file private={0};struct tegra_drm drm_private={0};
 struct drm_device drm={.dev_private=&drm_private};
 struct drm_file file={.driver_priv=&private};
 struct tegra_drm_context context={0};
 struct drm_tegra_channel_open args={.host1x_class=0x21};
 selected.ops=&ops;selected.version=0x21;selected.deny_user_channels=true;
 assert(tegra_client_open(&private,&selected,&context)==-EOPNOTSUPP);
 assert(pm_calls==0 && channel_calls==0 && legacy_calls==0);
 assert(tegra_drm_ioctl_channel_open(&drm,&args,&file)==-EOPNOTSUPP);
 assert(channel_calls==0 && xa_calls==0 && allocations==1 && frees==1);
 selected.deny_user_channels=false;
 assert(tegra_client_open(&private,&selected,&context)==0);
 assert(pm_calls==1 && legacy_calls==1 && context.client==&selected);
 assert(tegra_drm_ioctl_channel_open(&drm,&args,&file)==0);
 assert(channel_calls==1 && xa_calls==1 && args.version==0x21);
 assert(stored && stored->client==&selected);release(stored);
 args.host1x_class=0xff;
 assert(tegra_drm_ioctl_channel_open(&drm,&args,&file)==-ENODEV);
 assert(allocations==frees);
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path/'check.c').write_text(source)
            built = subprocess.run(['cc','-std=gnu11','-Wall','-Werror',str(path/'check.c'),
                                    '-o',str(path/'check')],capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            subprocess.run([str(path/'check')],check=True,timeout=5)

    def test_new_submit_guard_precedes_fences_buffers_and_runtime_resume(self):
        path = INTEGRATION/'source/submit.c'
        if not path.exists():
            self.skipTest('Optional bootstrap integration unavailable')
        text = function(path.read_text(), 'int tegra_drm_ioctl_channel_submit(')
        guard = text.index('tegra_drm_client_uapi_check(context->client)')
        for operation in ('if (args->syncobj_in)', 'pm_runtime_resume_and_get('):
            self.assertLess(guard,text.index(operation))

    def test_bootstrap_check_is_opt_in_and_has_disjoint_dma_failure_cleanup(self):
        path = INTEGRATION/'source/nvenc.c'
        if not path.exists() or 'nvenc_verify_firmware' not in path.read_text():
            self.skipTest('Optional firmware-readiness integration unavailable')
        text = path.read_text()
        probe = function(text, 'static int nvenc_probe(')
        self.assertLess(probe.index('if (!nvenc_enable_probe)'), probe.index('pm_runtime_enable(dev)'))
        self.assertLess(probe.index('deny_user_channels = true'), probe.index('if (nvenc_verify_firmware)'))
        self.assertLess(probe.index('if (nvenc_verify_firmware)'), probe.index('pm_runtime_resume_and_get(dev)'))
        boot = function(text, 'static int nvenc_boot_falcon(')
        self.assertLess(boot.index('falcon_wait_idle('), boot.index('startup and idle observed'))
        load = function(text, 'static int nvenc_load_falcon_firmware(')
        self.assertLess(load.index('size - 1 > U32_MAX - iova'), load.index('falcon_load_firmware('))
        self.assertIn('if (dma_mapping_error(nvenc->dev, phys))', load)
        self.assertIn('nvenc->falcon.firmware.virt = NULL;', load.split('cleanup:', 1)[1])

    def test_bootstrap_detaches_iommu_after_freeing_firmware(self):
        path = INTEGRATION/'source/nvenc.c'
        if not path.exists():
            self.skipTest('Optional bootstrap integration unavailable')
        text = path.read_text()
        exit_path = function(text, 'static int nvenc_exit(')
        missing_firmware = 'if (!nvenc->falcon.firmware.virt)'
        detach = 'host1x_client_iommu_detach('
        self.assertIn(missing_firmware, exit_path,
                      f'{path} lacks the guarded teardown. Regenerate with prepare-nvenc-bootstrap.py.')
        self.assertIn(detach, exit_path)
        for release in ('dma_unmap_single(', 'tegra_drm_free(', 'dma_free_coherent('):
            self.assertIn(release, exit_path)
            self.assertLess(exit_path.index(missing_firmware), exit_path.index(release))
            self.assertLess(exit_path.index(release), exit_path.index(detach))
        init_path = function(text, 'static int nvenc_init(').split('free_channel:', 1)[1]
        self.assertIn('nvenc->channel = NULL;', init_path)

    def test_falcon_reset_preserves_exclusive_ownership_on_errors(self):
        path = INTEGRATION/'source/nvenc.c'
        if not path.exists() or 'nvenc_verify_reset' not in path.read_text():
            self.skipTest('Optional Falcon reset integration unavailable')
        text = path.read_text()
        reset = function(text, 'static int nvenc_reset_falcon(')
        probe = function(text, 'static int nvenc_probe(')
        self.assertLess(probe.index('if (!nvenc_verify_firmware || nvenc->config->has_riscv)'),
                        probe.index('devm_reset_control_get_exclusive_released('))
        self.assertLess(probe.index('pm_runtime_resume_and_get('),
                        probe.index('nvenc_reset_falcon('))
        self.assertLess(probe.index('nvenc_reset_falcon('),
                        probe.index('nvenc_boot_falcon('))
        self.assertLess(probe.index('nvenc_boot_falcon('),
                        probe.index('pm_runtime_put_sync_suspend('))
        source = r'''
#include <assert.h>
#include <errno.h>
struct reset_control { int calls, acquire_error, reset_error; };
struct nvenc { struct reset_control *reset; };

static int reset_control_acquire(struct reset_control *reset)
{
    assert(reset->calls == 0);
    reset->calls++;
    return reset->acquire_error;
}

static int reset_control_reset(struct reset_control *reset)
{
    assert(reset->calls == 1);
    reset->calls++;
    return reset->reset_error;
}

static void reset_control_release(struct reset_control *reset)
{
    assert(reset->calls == 2);
    reset->calls++;
}
''' + reset + r'''
int main(void)
{
    struct reset_control reset = { .acquire_error = -EBUSY };
    struct nvenc enc = { .reset = &reset };
    assert(nvenc_reset_falcon(&enc) == -EBUSY && reset.calls == 1);
    reset = (struct reset_control) { .reset_error = -EIO };
    assert(nvenc_reset_falcon(&enc) == -EIO && reset.calls == 3);
    reset = (struct reset_control) { 0 };
    assert(nvenc_reset_falcon(&enc) == 0 && reset.calls == 3);
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path/'check.c').write_text(source)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                            str(path/'check.c'), '-o', str(path/'check')], check=True)
            subprocess.run([str(path/'check')], check=True, timeout=5)
