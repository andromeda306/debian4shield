"""Opt-in documented VIC byte-plane views; never modify the shared driver baseline."""
from pathlib import Path

def replace(text,old,new):
    if text.count(old)!=1:raise ValueError('VIC source anchor changed: '+old[:70])
    return text.replace(old,new)

def apply(directory:Path):
    h=directory/'engines/vic.h';s=h.read_text()
    s=replace(s,'bo(nullptr), x(0)','bo(nullptr), offset(0), x(0)')
    s=replace(s,'        GemBuffer *bo;','        GemBuffer *bo;\n        unsigned offset;');h.write_text(s)
    c=directory/'engines/vic.cpp';s=c.read_text();s=replace(s,'#include "vic.h"','#include "vic.h"\n#include "hevc/vic-byte-planes.h"')
    s=replace(s,'switch (op.output().fourcc) {','''switch (op.output().fourcc) {
    case DRM_FORMAT_R8: c->outputSurfaceConfig.OutPixelFormat = 1; break;
    case SHIELD_VIC_UV8: c->outputSurfaceConfig.OutPixelFormat = 7; break;
    case SHIELD_VIC_LA8:
    case SHIELD_VIC_UV_BYTES:
        // TRM table 58: preserve the source stream's alpha byte.
        c->outputConfig.AlphaFillMode = 3;
        c->outputSurfaceConfig.OutPixelFormat = op.output().fourcc == SHIELD_VIC_LA8 ? 6 : 34;
        break;''')
    s=replace(s,'switch (in0.fourcc) {','''switch (in0.fourcc) {
        case SHIELD_VIC_LA8: surf.SlotPixelFormat = 6; break;
        case SHIELD_VIC_UV_BYTES: surf.SlotPixelFormat = 34; break;
        case SHIELD_VIC_UV_HIGH: {
            surf.SlotPixelFormat = 34;
            const float swap[12] = {1,0,0,0, 0,0,1,0, 0,0,0,0};
            matrixToFixed(swap, &c->slotStruct[0].colorMatrixStruct);
            break;
        }''')
    s=replace(s,'if (shield_vic_bilinear_enabled(in0.width,in0.height,op.output().width,op.output().height)) {','if (shield_vic_bilinear_enabled(in0.width,in0.height,op.output().width,op.output().height) || ((in0.fourcc == SHIELD_VIC_UV_HIGH || in0.fourcc == SHIELD_VIC_UV_BYTES) && in0.width == 1920 && in0.height == 1080 && op.output().width == 960 && op.output().height == 540 && shield_vic_bilinear_enabled(3840,2160,1920,1080))) {')
    s=replace(s,'BO(in0.bo, 0, false);','BO(in0.bo, in0.offset, false);')
    s=replace(s,'BO(in0.bo, in0.pitch * in0.paddedHeight(), false);','BO(in0.bo, in0.offset + in0.pitch * in0.paddedHeight(), false);');c.write_text(s)
