/*
 * Experimental Shield VIC scale/download filter.
 * SPDX-License-Identifier: LGPL-2.1-or-later
 * Uses FFmpeg's filter APIs; no general VAAPI VPP capability is advertised.
 */
#include <stdlib.h>
#include <string.h>
#include <va/va.h>
#include "libavutil/hwcontext.h"
#include "libavutil/hwcontext_vaapi.h"
#include "libavutil/frame.h"
#include "libavutil/opt.h"
#include "avfilter.h"
#include "filters.h"
#include "formats.h"
#include "video.h"

typedef struct ShieldScaleContext {
    const AVClass *class;
    AVBufferRef *frames_ref;
    VADisplay display;
    VAImage image;
    int image_created;
    unsigned frames;
} ShieldScaleContext;

typedef struct ShieldCopy {
    VAImage *image;
    const uint8_t *mapping;
    AVFrame *output;
} ShieldCopy;

static int enabled(const char *name)
{
    const char *value = getenv(name);
    return value && !strcmp(value, "1");
}

static av_cold int shield_init(AVFilterContext *ctx)
{
    if (!enabled("SHIELD_VIC_FFMPEG_TEST") ||
        !enabled("SHIELD_VIC_HALF_TEST") || !enabled("SHIELD_VIC_BILINEAR_TEST")) {
        av_log(ctx, AV_LOG_ERROR, "Explicit Shield FFmpeg/half/bilinear test flags required.\n");
        return AVERROR(EPERM);
    }
    ctx->nb_threads = 2;
    return 0;
}

static int shield_formats(const AVFilterContext *ctx,
                          AVFilterFormatsConfig **in, AVFilterFormatsConfig **out)
{
    static const enum AVPixelFormat input[] = { AV_PIX_FMT_VAAPI, AV_PIX_FMT_NONE };
    static const enum AVPixelFormat output[] = { AV_PIX_FMT_NV12, AV_PIX_FMT_NONE };
    int err = ff_formats_ref(ff_make_format_list(input), &in[0]->formats);
    if (err < 0)
        return err;
    return ff_formats_ref(ff_make_format_list(output), &out[0]->formats);
}

static int shield_input(AVFilterLink *link)
{
    ShieldScaleContext *s = link->dst->priv;
    AVHWFramesContext *frames;
    AVHWDeviceContext *device;
    const char *vendor;
    AVBufferRef *ref = ff_filter_link(link)->hw_frames_ctx;
    if (link->w != 3840 || link->h != 2160 || !ref || s->frames_ref)
        return AVERROR(EINVAL);
    frames = (AVHWFramesContext *)ref->data;
    device = (AVHWDeviceContext *)frames->device_ref->data;
    if (frames->format != AV_PIX_FMT_VAAPI || frames->sw_format != AV_PIX_FMT_NV12 ||
        device->type != AV_HWDEVICE_TYPE_VAAPI)
        return AVERROR(EINVAL);
    s->display = ((AVVAAPIDeviceContext *)device->hwctx)->display;
    vendor = vaQueryVendorString(s->display);
    if (!vendor || strcmp(vendor, "Tegra VIC/NVDEC driver"))
        return AVERROR(ENOSYS);
    s->frames_ref = av_buffer_ref(ref);
    return s->frames_ref ? 0 : AVERROR(ENOMEM);
}

static int shield_output(AVFilterLink *link)
{
    link->w = 1920;
    link->h = 1080;
    link->sample_aspect_ratio = link->src->inputs[0]->sample_aspect_ratio;
    return 0;
}

static int copy_rows(AVFilterContext *ctx, void *arg, int job, int jobs)
{
    ShieldCopy *copy = arg;
    unsigned begin = 1620 * job / jobs, end = 1620 * (job + 1) / jobs;
    for (unsigned row = begin; row < end; ++row) {
        unsigned plane = row >= 1080, y = plane ? row - 1080 : row;
        memcpy(copy->output->data[plane] + (size_t)y * copy->output->linesize[plane],
               copy->mapping + copy->image->offsets[plane] + (size_t)y * copy->image->pitches[plane], 1920);
    }
    return 0;
}

static int shield_frame(AVFilterLink *link, AVFrame *input)
{
    AVFilterContext *ctx = link->dst;
    ShieldScaleContext *s = ctx->priv;
    AVFrame *output = NULL;
    void *mapping = NULL;
    int err = AVERROR(EINVAL), mapped = 0, results[2] = {0, 0};
    VAImageFormat format = { .fourcc = VA_FOURCC_NV12, .byte_order = VA_LSB_FIRST, .bits_per_pixel = 12 };
    if (!s->frames_ref || !input->hw_frames_ctx ||
        input->hw_frames_ctx->data != s->frames_ref->data ||
        input->format != AV_PIX_FMT_VAAPI || input->width != 3840 || input->height != 2160 ||
        (input->flags & AV_FRAME_FLAG_INTERLACED) || input->crop_top || input->crop_bottom ||
        input->crop_left || input->crop_right || s->frames >= 2304)
        goto done;
    if (!s->image_created) {
        if (vaCreateImage(s->display, &format, 1920, 1080, &s->image) != VA_STATUS_SUCCESS)
            goto done;
        s->image_created = 1;
    }
    if (vaSyncSurface(s->display, (VASurfaceID)(uintptr_t)input->data[3]) != VA_STATUS_SUCCESS ||
        vaGetImage(s->display, (VASurfaceID)(uintptr_t)input->data[3], 0, 0, 3840, 2160,
                   s->image.image_id) != VA_STATUS_SUCCESS)
        goto done;
    if (s->image.format.fourcc != VA_FOURCC_NV12 || s->image.num_planes != 2 ||
        s->image.width != 1920 || s->image.height != 1080)
        goto done;
    for (unsigned p = 0; p < 2; ++p) {
        unsigned rows = p ? 540 : 1080;
        if (s->image.pitches[p] < 1920 ||
            (uint64_t)s->image.offsets[p] + (uint64_t)(rows - 1) * s->image.pitches[p] + 1920 > s->image.data_size)
            goto done;
    }
    output = ff_get_video_buffer(ctx->outputs[0], 1920, 1080);
    if (!output) { err = AVERROR(ENOMEM); goto done; }
    if (!output->data[0] || !output->data[1] || output->linesize[0] < 1920 || output->linesize[1] < 1920)
        goto done;
    if (vaMapBuffer(s->display, s->image.buf, &mapping) != VA_STATUS_SUCCESS)
        goto done;
    mapped = 1;
    if (!mapping)
        goto done;
    ShieldCopy copy = { &s->image, mapping, output };
    err = ff_filter_execute(ctx, copy_rows, &copy, results, FFMIN(2, ff_filter_get_nb_threads(ctx)));
    if (err < 0 || results[0] < 0 || results[1] < 0) { err = AVERROR(EIO); goto done; }
    mapped = 0;
    if (vaUnmapBuffer(s->display, s->image.buf) != VA_STATUS_SUCCESS) { err = AVERROR(EIO); goto done; }
    err = av_frame_copy_props(output, input);
    if (err < 0)
        goto done;
    av_frame_side_data_remove_by_props(&output->side_data, &output->nb_side_data, AV_SIDE_DATA_PROP_SIZE_DEPENDENT);
    ++s->frames;
    av_frame_free(&input);
    return ff_filter_frame(ctx->outputs[0], output);
done:
    if (mapped)
        vaUnmapBuffer(s->display, s->image.buf);
    av_frame_free(&input);
    av_frame_free(&output);
    return err < 0 ? err : AVERROR(EIO);
}

static av_cold void shield_uninit(AVFilterContext *ctx)
{
    ShieldScaleContext *s = ctx->priv;
    if (s->image_created)
        vaDestroyImage(s->display, s->image.image_id);
    av_buffer_unref(&s->frames_ref);
}
static const AVClass scale_shield_class = {
    .class_name = "scale_shield", .item_name = av_default_item_name, .version = LIBAVUTIL_VERSION_INT,
};
static const AVFilterPad shield_inputs[] = {{ .name = "default", .type = AVMEDIA_TYPE_VIDEO,
    .config_props = shield_input, .filter_frame = shield_frame }};
static const AVFilterPad shield_outputs[] = {{ .name = "default", .type = AVMEDIA_TYPE_VIDEO,
    .config_props = shield_output }};
const FFFilter ff_vf_scale_shield = {
    .p.name = "scale_shield",
    .p.description = NULL_IF_CONFIG_SMALL("Diagnostic Shield 4K VAAPI to 1080p NV12 via VIC."),
    .p.priv_class = &scale_shield_class,
    .p.flags = AVFILTER_FLAG_SLICE_THREADS,
    .priv_size = sizeof(ShieldScaleContext), .init = shield_init, .uninit = shield_uninit,
    FILTER_INPUTS(shield_inputs), FILTER_OUTPUTS(shield_outputs), FILTER_QUERY_FUNC2(shield_formats),
    .flags_internal = FF_FILTER_FLAG_HWFRAME_AWARE,
};
