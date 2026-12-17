"""Construct an isolated bootstrap-only NVENC integration for host compilation."""
from pathlib import Path


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Kernel integration anchor changed: '+old[:80])
    return text.replace(old, new, 1)


def sources(directory: Path, draft: str):
    result = {name: (directory/name).read_text()
              for name in ('drm.h', 'drm.c', 'uapi.c', 'submit.c', 'Kconfig', 'Makefile')}
    marker = '\tconst struct tegra_drm_client_ops *ops;\n};'
    result['drm.h'] = replace_once(result['drm.h'], marker, marker[:-3]+'''
    /* Bootstrap-only clients must deny both userspace channel APIs. */
    bool deny_user_channels;
};

static inline int tegra_drm_client_uapi_check(const struct tegra_drm_client *client)
{
    return client->deny_user_channels ? -EOPNOTSUPP : 0;
}''')
    result['drm.c'] = replace_once(result['drm.c'],
        '\terr = pm_runtime_resume_and_get(client->base.dev);',
        '\terr = tegra_drm_client_uapi_check(client);\n'
        '\tif (err)\n\t\treturn err;\n\n'
        '\terr = pm_runtime_resume_and_get(client->base.dev);')
    result['uapi.c'] = replace_once(result['uapi.c'], '\tif (client->shared_channel) {',
        '\terr = tegra_drm_client_uapi_check(client);\n'
        '\tif (err)\n\t\tgoto free;\n\n\tif (client->shared_channel) {')
    result['submit.c'] = replace_once(result['submit.c'], '\tif (args->syncobj_in) {',
        '\terr = tegra_drm_client_uapi_check(context->client);\n'
        '\tif (err)\n\t\tgoto unlock;\n\n\tif (args->syncobj_in) {')
    result['drm.c'] = replace_once(result['drm.c'],
        '\t{ .compatible = "nvidia,tegra210-nvdec", },',
        '\t{ .compatible = "nvidia,tegra210-nvdec", },\n'
        '#if IS_ENABLED(CONFIG_DRM_TEGRA_NVENC_EXPERIMENTAL)\n'
        '\t{ .compatible = "nvidia,tegra210-nvenc", },\n#endif')
    result['drm.c'] = replace_once(result['drm.c'], '\t&tegra_nvdec_driver,',
        '\t&tegra_nvdec_driver,\n#if IS_ENABLED(CONFIG_DRM_TEGRA_NVENC_EXPERIMENTAL)\n'
        '\t&tegra_nvenc_driver,\n#endif')
    result['drm.h'] = replace_once(result['drm.h'],
        'extern struct platform_driver tegra_nvdec_driver;',
        'extern struct platform_driver tegra_nvdec_driver;\n'
        'extern struct platform_driver tegra_nvenc_driver;')
    result['drm.h'] = replace_once(result['drm.h'], 'extern struct platform_driver tegra_nvenc_driver;',
        '''extern struct platform_driver tegra_nvenc_driver;
#if IS_ENABLED(CONFIG_DRM_TEGRA_NVENC_EXPERIMENTAL)
struct host1x_bo *tegra_drm_nvenc_gather(struct device *dev, const __le32 *words,
				      unsigned int count);
#endif''')
    result['submit.c'] += '''
#if IS_ENABLED(CONFIG_DRM_TEGRA_NVENC_EXPERIMENTAL)
/* Private coherent gather for the fixed diagnostic, using the normal BO ops. */
struct host1x_bo *tegra_drm_nvenc_gather(struct device *dev, const __le32 *words,
				      unsigned int count)
{
	size_t size = count * sizeof(*words);
	struct gather_bo *bo;

	/* Transport, class control, and IDR (44) or P (53) frames plus OP_DONE. */
	if (count != 2 && count != 4 && count != 46 && count != 55)
		return ERR_PTR(-EINVAL);

	bo = kzalloc_obj(*bo);
	if (!bo)
		return ERR_PTR(-ENOMEM);

	bo->gather_data = dma_alloc_attrs(dev, size, &bo->gather_data_dma,
					  GFP_KERNEL | __GFP_NOWARN, 0);
	if (!bo->gather_data) {
		kfree(bo);
		return ERR_PTR(-ENOMEM);
	}

	host1x_bo_init(&bo->base, &gather_bo_ops);
	kref_init(&bo->ref);
	bo->dev = dev;
	bo->gather_data_words = count;
	memcpy(bo->gather_data, words, size);
	return &bo->base;
}
#endif
'''
    result['Makefile'] += '\n# Experimental bootstrap-only client, disabled by default.\n'
    result['Makefile'] += 'tegra-drm-$(CONFIG_DRM_TEGRA_NVENC_EXPERIMENTAL) += nvenc.o\n'
    result['Kconfig'] = replace_once(result['Kconfig'], '\nendif\n', '''
config DRM_TEGRA_NVENC_EXPERIMENTAL
    bool "Experimental Tegra210 NVENC bootstrap-only client"
    depends on DRM_TEGRA_STAGING && ARCH_TEGRA_210_SOC
    default n
    help
      Host research prototype. Probe remains opt-in and both userspace
      channel APIs refuse access. No hardware encoder implementation is
      provided by this option. Do not enable on production hardware.

endif
''')
    draft = replace_once(draft, '#include <linux/host1x.h>',
        '#include <linux/crc32.h>\n#include <linux/firmware.h>\n#include <linux/host1x.h>\n'
        '#include <linux/io.h>\n#include <linux/sizes.h>')
    draft = replace_once(draft, '\tnvenc->client.ops = &nvenc_ops;',
        '\tnvenc->client.ops = &nvenc_ops;\n'
        '\tnvenc->client.deny_user_channels = true;')
    # Keep the inherited maximum-clock request out of the bootstrap draft.
    draft = replace_once(draft, '''	err = clk_set_rate(nvenc->clks[0].clk, ULONG_MAX);
	if (err < 0) {
		dev_err(&pdev->dev, "failed to set clock rate\\n");
		return err;
	}
''', '\t/* Clock policy remains unmodified until T210-specific review. */\n')
    draft = replace_once(draft,
        'static bool nvenc_enable_probe;',
        '''static bool nvenc_enable_probe;
static bool nvenc_verify_firmware;
static bool nvenc_verify_reset;
static bool nvenc_verify_dma;
static bool nvenc_prepare_frame;
static bool nvenc_submit_frame;
module_param(nvenc_verify_firmware, bool, 0400);
MODULE_PARM_DESC(nvenc_verify_firmware, "Opt-in one-shot Falcon boot and idle observation");
module_param(nvenc_verify_reset, bool, 0400);
MODULE_PARM_DESC(nvenc_verify_reset, "Opt-in Falcon reset and reinitialization, no jobs");
module_param(nvenc_verify_dma, bool, 0400);
MODULE_PARM_DESC(nvenc_verify_dma, "Opt-in guarded first-frame IOMMU preflight, no jobs");
module_param(nvenc_prepare_frame, bool, 0400);
MODULE_PARM_DESC(nvenc_prepare_frame, "Opt-in fixed IDR input and gather preparation");
module_param(nvenc_submit_frame, bool, 0400);
MODULE_PARM_DESC(nvenc_submit_frame, "Opt-in one fixed in-kernel IDR job");''')
    draft = replace_once(draft, '\tconst struct nvenc_config *config;',
                         '\tconst struct nvenc_config *config;\n\tbool diagnostic_quarantined;')
    driver_dir = Path(__file__).resolve().parents[1]
    dma = (driver_dir / 'nvenc-idr-dma.c').read_text()
    dma = replace_once(dma, '/* Fixed job submission is embedded here by the diagnostic generator. */',
                       (driver_dir / 'nvenc-idr-submit.c').read_text().rstrip())
    draft = replace_once(draft, 'static int nvenc_probe(',
                         dma + '\nstatic int nvenc_probe(')
    draft = replace_once(draft, 'static int nvenc_wait_debuginfo(',
        '''/*
 * Caller holds runtime PM and has stopped Host1x before resetting an engine
 * that has seen work. The reset probe below never submits work.
 */
static int nvenc_reset_falcon(struct nvenc *nvenc)
{
	int err;

	err = reset_control_acquire(nvenc->reset);
	if (err)
		return err;

	err = reset_control_reset(nvenc->reset);
	reset_control_release(nvenc->reset);
	return err;
}

static int nvenc_wait_debuginfo(''')
    draft = replace_once(draft,
        '\thost1x_channel_stop(nvenc->channel);\n\n\tclk_bulk_disable_unprepare',
        '\tif (nvenc->channel)\n\t\thost1x_channel_stop(nvenc->channel);\n\n\tclk_bulk_disable_unprepare')
    draft = replace_once(draft,
        '\t\tdev_err(nvenc->dev, "falcon boot timed out\\n");\n\t\treturn err;\n\t}',
        '''		dev_err(nvenc->dev, "falcon boot timed out\\n");
		return err;
	}
	if (nvenc_verify_firmware)
		dev_info(nvenc->dev, "NVENC Falcon startup and idle observed\\n");''')
    draft = replace_once(draft, '''free_channel:
	host1x_channel_put(nvenc->channel);
detach:''', '''free_channel:
	host1x_channel_put(nvenc->channel);
	nvenc->channel = NULL;
detach:''')
    draft = replace_once(draft, '''	host1x_client_iommu_detach(client);

	nvenc->channel = NULL;

	if (client->group) {''', '''	nvenc->channel = NULL;

	if (!nvenc->falcon.firmware.virt)
		goto detach;

	if (client->group) {''')
    draft = replace_once(draft, '''				  nvenc->falcon.firmware.iova);
	}

	return 0;
}

static const struct host1x_client_ops''', '''				  nvenc->falcon.firmware.iova);
	}
	nvenc->falcon.firmware.virt = NULL;

detach:
	host1x_client_iommu_detach(client);
	return 0;
}

static const struct host1x_client_ops''')
    draft = replace_once(draft, '''		if (!virt)
			return -ENOMEM;
	} else {
		virt = tegra_drm_alloc(tegra, size, &iova);
		if (IS_ERR(virt))
			return PTR_ERR(virt);
	}''', '''		if (!virt) {
			err = -ENOMEM;
			goto release;
		}
	} else {
		virt = tegra_drm_alloc(tegra, size, &iova);
		if (IS_ERR(virt)) {
			err = PTR_ERR(virt);
			goto release;
		}
	}''')
    draft = replace_once(draft, '\tnvenc->falcon.firmware.virt = virt;',
        '''	if (!size || !IS_ALIGNED(iova, 256) || iova > U32_MAX || size - 1 > U32_MAX - iova) {
		err = -ERANGE;
		goto cleanup;
	}

	nvenc->falcon.firmware.virt = virt;''')
    draft = replace_once(draft,
        '\t\terr = dma_mapping_error(nvenc->dev, phys);\n\t\tif (err < 0)\n\t\t\tgoto cleanup;',
        '''		if (dma_mapping_error(nvenc->dev, phys)) {
			err = -EIO;
			goto cleanup;
		}''')
    draft = replace_once(draft,
        '\t\ttegra_drm_free(tegra, size, virt, iova);\n\n\treturn err;',
        '''		tegra_drm_free(tegra, size, virt, iova);

	nvenc->falcon.firmware.virt = NULL;
	nvenc->falcon.firmware.iova = 0;
release:
	release_firmware(nvenc->falcon.firmware.firmware);
	nvenc->falcon.firmware.firmware = NULL;
	return err;''')
    draft = replace_once(draft,
        '\tpm_runtime_set_autosuspend_delay(dev, 500);\n\n\treturn 0;',
        '''\tpm_runtime_set_autosuspend_delay(dev, 500);

	/* Both channel APIs remain fenced. This test exercises PM and Falcon
	 * startup only and submits no encoder methods or user mappings.
	 */
	if (nvenc_verify_firmware) {
		if (!nvenc->channel) {
			dev_warn(dev, "NVENC firmware check deferred: Host1x unavailable\\n");
		} else {
			err = pm_runtime_resume_and_get(dev);
			if (err < 0) {
				dev_warn(dev, "NVENC Falcon check failed: %d\\n", err);
			} else {
				int suspend_err;

				if (nvenc_verify_reset) {
					err = nvenc_reset_falcon(nvenc);
					if (err) {
						dev_err(dev, "NVENC engine reset failed: %d\\n", err);
					} else {
						dev_info(dev, "NVENC engine reset completed\\n");
						err = nvenc_boot_falcon(nvenc);
						if (err)
							dev_err(dev, "NVENC restart failed: %d\\n", err);
						else
							dev_info(dev, "NVENC Falcon idle after reset observed\\n");
					}
				}

				if (!err && nvenc_verify_dma) {
					err = nvenc_verify_idr_dma(nvenc, nvenc_prepare_frame);
					if (err)
						dev_err(dev, "NVENC guarded DMA or fixed job failed: %d\\n", err);
					else
						dev_info(dev, "NVENC guarded DMA preflight passed\\n");
				}

				if (nvenc->diagnostic_quarantined) {
					dev_err(dev, "NVENC diagnostic quarantined until reboot\\n");
				} else {
					suspend_err = pm_runtime_put_sync_suspend(dev);
					dev_info(dev, "NVENC runtime PM suspend after check: %d\\n",
						 suspend_err);
				}
			}
		}
	}

	return 0;''')
    draft = replace_once(draft,
        '\tnvenc->config = of_device_get_match_data(dev);',
        '''	nvenc->config = of_device_get_match_data(dev);

	if (nvenc_submit_frame && !nvenc_prepare_frame)
		return -EINVAL;

	if (nvenc_prepare_frame && !nvenc_verify_dma)
		return -EINVAL;

	if (nvenc_verify_dma && !nvenc_verify_reset)
		return -EINVAL;

	if (nvenc_verify_reset) {
		if (!nvenc_verify_firmware || nvenc->config->has_riscv)
			return -EINVAL;

		nvenc->reset = devm_reset_control_get_exclusive_released(dev, "nvenc");
		if (IS_ERR(nvenc->reset))
			return dev_err_probe(dev, PTR_ERR(nvenc->reset), "failed to get Falcon reset\\n");
	}''')
    result['nvenc.c'] = draft
    return result
