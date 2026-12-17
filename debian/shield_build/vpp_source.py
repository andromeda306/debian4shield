"""Checked adaptation of the preserved userspace driver; no device operations."""
def adapt(files):
    files=dict(files)
    def replace(name,old,new):
        if files[name].count(old)!=1:raise ValueError('VPP source anchor changed: '+name+' '+old[:70])
        files[name]=files[name].replace(old,new)
    def replace_in_function(function,old,new):
        text=files['main.cpp'];start=text.index('FUNC('+function+',')
        end=text.find('\nFUNC(',start+5)
        if end<0:end=len(text)
        part=text[start:end]
        if part.count(old)!=1:raise ValueError('VPP function anchor changed: '+function)
        files['main.cpp']=text[:start]+part.replace(old,new)+text[end:]
    replace('objects.h','    uint16_t width;','    bool linear = false;\n    uint16_t width;')
    replace('context.h','        NvdecOp op;', '''        NvdecOp op;
        bool vpp = false;
        VASurfaceID vpp_output = VA_INVALID_SURFACE, vpp_source = VA_INVALID_SURFACE;
        unsigned vpp_frames = 0;''')
    replace('main.cpp','\nFUNC(Terminate)','\n#include "decoder-vpp-entrypoints.h"\n\nFUNC(Terminate)')
    replace('main.cpp','    profile_list[num++] = VAProfileMPEG2Main;', '''    if (!profile_list || !num_profiles) return VA_STATUS_ERROR_INVALID_PARAMETER;
    if (shield_vpp_enabled()) profile_list[num++] = VAProfileNone;
    profile_list[num++] = VAProfileMPEG2Main;''')
    replace_in_function('QueryConfigEntrypoints','    switch (profile) {\n    case VAProfileMPEG2Main:', '''    if (!entrypoint_list || !num_entrypoints) return VA_STATUS_ERROR_INVALID_PARAMETER;
    if (profile == VAProfileNone && shield_vpp_enabled()) {
        entrypoint_list[0] = VAEntrypointVideoProc; *num_entrypoints = 1; return VA_STATUS_SUCCESS;
    }
    switch (profile) {
    case VAProfileMPEG2Main:''')
    replace('main.cpp','    if (profile != VAProfileMPEG2Main && profile != VAProfileH264Main &&', '''    if (profile == VAProfileNone && entrypoint == VAEntrypointVideoProc) {
        if (!shield_vpp_enabled()) return VA_STATUS_ERROR_UNSUPPORTED_ENTRYPOINT;
        if (num_attribs < 0 || num_attribs > 32 || (num_attribs && !attrib_list)) return VA_STATUS_ERROR_INVALID_PARAMETER;
        for (int j=0;j<num_attribs;++j) attrib_list[j].value = attrib_list[j].type == VAConfigAttribRTFormat ? VA_RT_FORMAT_YUV420 : VA_ATTRIB_NOT_SUPPORTED;
        return VA_STATUS_SUCCESS;
    }
    if (profile != VAProfileMPEG2Main && profile != VAProfileH264Main &&''')
    replace('main.cpp','''    if (entrypoint != VAEntrypointVLD)
        return VA_STATUS_ERROR_INVALID_VALUE;

    switch (profile) {''', '''    if (profile == VAProfileNone && entrypoint == VAEntrypointVideoProc) {
        if (!shield_vpp_enabled()) return VA_STATUS_ERROR_UNSUPPORTED_ENTRYPOINT;
        if (!config_id || num_attribs < 0 || num_attribs > 32 || (num_attribs && !attrib_list)) return VA_STATUS_ERROR_INVALID_PARAMETER;
        for (int j=0;j<num_attribs;++j)
            if (attrib_list[j].type != VAConfigAttribRTFormat || attrib_list[j].value != VA_RT_FORMAT_YUV420) return VA_STATUS_ERROR_ATTR_NOT_SUPPORTED;
        *config_id = CONFIG_VPP; return VA_STATUS_SUCCESS;
    }
    if (entrypoint != VAEntrypointVLD)
        return VA_STATUS_ERROR_INVALID_VALUE;

    switch (profile) {''')
    replace('main.cpp','''    if (!context_id || (config_id != CONFIG_MPEG2 && config_id != CONFIG_H264))''', '''    if (config_id == CONFIG_VPP)
        return shield_vpp_context(DRIVER_DATA,picture_width,picture_height,flag,render_targets,num_render_targets,context_id);
    if (!context_id || (config_id != CONFIG_MPEG2 && config_id != CONFIG_H264))''')
    replace('main.cpp','''    context->picture_storage = {};
    context->picture_storage[0] = surf_buffer->gem;''', '''    if (context->vpp) return shield_vpp_begin(DRIVER_DATA,context,surface,render_target);
    if (surface->linear) return VA_STATUS_ERROR_INVALID_SURFACE;
    context->picture_storage = {};
    context->picture_storage[0] = surf_buffer->gem;''')
    replace('main.cpp','''    context->picture_ready = false;

    // Reject unsupported layouts''', '''    if (context->vpp) return shield_vpp_render(DRIVER_DATA,context,buffers,num_buffers);
    context->picture_ready = false;

    // Reject unsupported layouts''')
    replace('main.cpp','''    if (!context->picture_started || !context->picture_ready)
        return VA_STATUS_ERROR_INVALID_PARAMETER;''', '''    if (context->vpp) return shield_vpp_end(DRIVER_DATA,context);
    if (!context->picture_started || !context->picture_ready)
        return VA_STATUS_ERROR_INVALID_PARAMETER;''')
    replace('main.cpp','    if (half && std::getenv("SHIELD_CPU_DETILE"))','    if ((half || surface->linear) && std::getenv("SHIELD_CPU_DETILE"))')
    replace('main.cpp','#include "decoder-vic-scale.h"','#include "decoder-vic-scale.h"\n#include "decoder-linear-download.h"')
    replace_in_function('CreateImage','        auto gem = std::make_shared<GemBuffer>(*DRIVER_DATA->drm);\n        if (gem->allocate(layout.bytes))\n            return VA_STATUS_ERROR_ALLOCATION_FAILED;','''        const char *fast=std::getenv("SHIELD_VIC_VPP_FAST_DOWNLOAD");
        bool cpu_image=shield_vpp_enabled() && fast && !std::strcmp(fast,"1") && width==1920 && height==1080;
        std::shared_ptr<GemBuffer> gem;
        std::vector<uint8_t> cpu_data;ShieldBudgetLease cpu_budget;
        if(cpu_image) {
            if(!cpu_budget.acquire(shield_payload_budget(),layout.bytes))return VA_STATUS_ERROR_ALLOCATION_FAILED;
            cpu_data.resize(layout.bytes);
        } else {
            gem=std::make_shared<GemBuffer>(*DRIVER_DATA->drm);
            if(gem->allocate(layout.bytes))return VA_STATUS_ERROR_ALLOCATION_FAILED;
        }''')
    replace_in_function('CreateImage','        buffer->has_gem = true;\n        buffer->gem = std::move(gem);','''        buffer->has_gem = !cpu_image;
        buffer->gem = std::move(gem);
        buffer->cpu_download=cpu_image;
        buffer->data=std::move(cpu_data);buffer->payload_budget=std::move(cpu_budget);''')
    replace_in_function('GetImage','    Buffer *surface_buffer = DRIVER_DATA->objects.buffer(surface->buffer);','''    Buffer *surface_buffer = DRIVER_DATA->objects.buffer(surface->buffer);
    if(image->buffer && image->buffer->cpu_download && !image->buffer->gem) {
        const char *fast=std::getenv("SHIELD_VIC_VPP_FAST_DOWNLOAD");
        ShieldNv12Layout cpu_layout{};
        if(!surface->linear || !shield_vpp_enabled() || !fast || std::strcmp(fast,"1") ||
           width!=1920 || height!=1080 || !surface_buffer || !surface_buffer->gem ||
           image->buffer->map_count || surface_buffer->map_count ||
           !shield_nv12_layout(width,height,cpu_layout) || surface->pitch!=cpu_layout.pitch ||
           surface_buffer->gem->size()<cpu_layout.bytes || image->description.data_size!=cpu_layout.bytes ||
           image->description.pitches[0]!=cpu_layout.pitch || image->description.pitches[1]!=cpu_layout.pitch ||
           image->description.offsets[0] || image->description.offsets[1]!=cpu_layout.chroma_offset)
            return VA_STATUS_ERROR_INVALID_PARAMETER;
        const void *mapping=surface_buffer->gem->map();
        if(!mapping)return VA_STATUS_ERROR_OPERATION_FAILED;
        return shield_vpp_download(surface,surface_buffer,image,mapping,cpu_layout);
    }''')
    replace('main.cpp','    op_in.format = DRM_FORMAT_MOD_NVIDIA_16BX2_BLOCK_TWO_GOB;', '    op_in.format = surface->linear ? DRM_FORMAT_MOD_LINEAR : DRM_FORMAT_MOD_NVIDIA_16BX2_BLOCK_TWO_GOB;')
    old='''    if (attrib_list) {
        attrib_list[0].type = VASurfaceAttribPixelFormat;
        attrib_list[0].value.type = VAGenericValueTypeInteger;
        attrib_list[0].value.value.i = VA_FOURCC_NV12;
        attrib_list[0].flags = VA_SURFACE_ATTRIB_GETTABLE | VA_SURFACE_ATTRIB_SETTABLE;
    }

    *num_attribs = 1;'''
    new='''    if (!num_attribs) return VA_STATUS_ERROR_INVALID_PARAMETER;
    bool vpp = config == CONFIG_VPP;
    if (vpp && !shield_vpp_enabled()) return VA_STATUS_ERROR_INVALID_CONFIG;
    if (!vpp && config != CONFIG_MPEG2 && config != CONFIG_H264) return VA_STATUS_ERROR_INVALID_CONFIG;
    unsigned required = vpp ? 5 : 1;
    if (attrib_list && *num_attribs < required) { *num_attribs = required; return VA_STATUS_ERROR_MAX_NUM_EXCEEDED; }
    if (attrib_list) {
        for (unsigned i=0;i<required;++i) {
            attrib_list[i] = {}; attrib_list[i].value.type = VAGenericValueTypeInteger;
            attrib_list[i].flags = VA_SURFACE_ATTRIB_GETTABLE;
        }
        attrib_list[0].type = VASurfaceAttribPixelFormat;
        attrib_list[0].value.value.i = VA_FOURCC_NV12;
        attrib_list[0].flags |= VA_SURFACE_ATTRIB_SETTABLE;
        if (vpp) {
            attrib_list[1].type = VASurfaceAttribMinWidth; attrib_list[1].value.value.i = 1920;
            attrib_list[2].type = VASurfaceAttribMaxWidth; attrib_list[2].value.value.i = 1920;
            attrib_list[3].type = VASurfaceAttribMinHeight; attrib_list[3].value.value.i = 1080;
            attrib_list[4].type = VASurfaceAttribMaxHeight; attrib_list[4].value.value.i = 1080;
        }
    }
    *num_attribs = required;'''
    replace('main.cpp',old,new)
    replace_in_function('QueryConfigAttributes','    return VA_STATUS_ERROR_UNIMPLEMENTED;', """    if (config_id != CONFIG_VPP) return VA_STATUS_ERROR_UNIMPLEMENTED;
    if (!shield_vpp_enabled()) return VA_STATUS_ERROR_INVALID_CONFIG;
    if (!profile || !entrypoint || !attrib_list || !num_attribs)
        return VA_STATUS_ERROR_INVALID_PARAMETER;
    *profile = VAProfileNone;
    *entrypoint = VAEntrypointVideoProc;
    attrib_list[0].type = VAConfigAttribRTFormat;
    attrib_list[0].value = VA_RT_FORMAT_YUV420;
    *num_attribs = 1;
    return VA_STATUS_SUCCESS;""")
    replace('main.cpp','    ctx->max_profiles = 4;','    ctx->max_profiles = 5;')
    replace('main.cpp','    vtbl->vaQuerySurfaceAttributes = tegra_QuerySurfaceAttributes;', '''    vtbl->vaQuerySurfaceAttributes = tegra_QuerySurfaceAttributes;
    if (ctx->vtable_vpp) {
        ctx->vtable_vpp->version = VA_DRIVER_VTABLE_VPP_VERSION;
        ctx->vtable_vpp->vaQueryVideoProcFilters = tegra_QueryVideoProcFilters;
        ctx->vtable_vpp->vaQueryVideoProcFilterCaps = tegra_QueryVideoProcFilterCaps;
        ctx->vtable_vpp->vaQueryVideoProcPipelineCaps = tegra_QueryVideoProcPipelineCaps;
    }''')
    return files
