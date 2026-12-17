// Exercise actual driver VA image entrypoints under an allocation-only shim.
// No physical device, mapped GEM memory or engine command is used.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <fcntl.h>
#include <initializer_list>
#include <unistd.h>
#include <functional>
#include <va/va_backend.h>
#include <va/va_drmcommon.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 64;
    auto allocations = reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT, "shield_test_allocations"));
    auto closes = reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT, "shield_test_closes"));
    auto unexpected = reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT, "shield_test_unexpected"));
    auto fail = reinterpret_cast<void (*)(bool)>(dlsym(RTLD_DEFAULT, "shield_test_fail_allocate"));
    assert(allocations && closes && unexpected && fail);
    void *handle = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    auto init = reinterpret_cast<VAStatus (*)(VADriverContextP)>(dlsym(handle, "__vaDriverInit_1_0"));
    assert(init);
    int fd = open("/dev/null", O_RDWR | O_CLOEXEC);
    assert(fd >= 0);
    VADriverContext context = {};
    VADriverVTable table = {};
    drm_state state = {};
    context.vtable = &table;
    context.drm_state = &state;
    state.fd = fd;
    assert(init(&context) == VA_STATUS_SUCCESS);




    auto opens=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_engine_opens"));
    auto maps=reinterpret_cast<unsigned (*)()>(dlsym(RTLD_DEFAULT,"shield_test_contract_maps"));
    assert(opens&&maps);
    VASurfaceID surfaces[3];
    assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,80,surfaces,3,nullptr,0)==VA_STATUS_SUCCESS);
    VAConfigID config;VAContextID decoder;
    assert(table.vaCreateConfig(&context,VAProfileMPEG2Main,VAEntrypointVLD,nullptr,0,&config)==VA_STATUS_SUCCESS);
    assert(table.vaCreateContext(&context,config,128,80,VA_PROGRESSIVE,nullptr,0,&decoder)==VA_STATUS_SUCCESS);
    auto check=[&](const std::function<void(VAPictureParameterBufferMPEG2&,VAIQMatrixBufferMPEG2&,VASliceParameterBufferMPEG2&,unsigned char*)>& mutate,
                   VAStatus expected,bool engine=false) {
        VAPictureParameterBufferMPEG2 p{};VAIQMatrixBufferMPEG2 iq{};VASliceParameterBufferMPEG2 slice{};
        unsigned char data[8]={0,0,1,1,8,0,0,0};
        p.horizontal_size=128;p.vertical_size=80;p.picture_coding_type=1;p.f_code=0xffff;
        p.forward_reference_picture=VA_INVALID_SURFACE;p.backward_reference_picture=VA_INVALID_SURFACE;
        p.picture_coding_extension.bits.picture_structure=3;
        p.picture_coding_extension.bits.progressive_frame=1;
        p.picture_coding_extension.bits.frame_pred_frame_dct=1;
        p.picture_coding_extension.bits.is_first_field=1;
        slice.slice_data_size=8;slice.slice_data_flag=VA_SLICE_DATA_FLAG_ALL;
        slice.macroblock_offset=38;slice.quantiser_scale_code=1;
        mutate(p,iq,slice,data);
        assert(table.vaBeginPicture(&context,decoder,surfaces[0])==VA_STATUS_SUCCESS);
        VABufferID ids[4];
        auto make=[&](unsigned i,VABufferType type,unsigned size,void *payload) {
            assert(table.vaCreateBuffer(&context,decoder,type,size,1,payload,&ids[i])==VA_STATUS_SUCCESS);
        };
        make(0,VAPictureParameterBufferType,sizeof(p),&p);make(1,VAIQMatrixBufferType,sizeof(iq),&iq);
        make(2,VASliceParameterBufferType,sizeof(slice),&slice);make(3,VASliceDataBufferType,sizeof(data),data);
        assert(table.vaRenderPicture(&context,decoder,ids,4)==VA_STATUS_SUCCESS);
        for(auto id:ids)assert(table.vaDestroyBuffer(&context,id)==VA_STATUS_SUCCESS);
        auto before=opens();
        assert(table.vaEndPicture(&context,decoder)==expected);
        assert(opens()==before+unsigned(engine));
        assert(table.vaEndPicture(&context,decoder)==VA_STATUS_ERROR_INVALID_PARAMETER);
    };
    check([](auto&,auto&,auto&,auto*){},VA_STATUS_ERROR_OPERATION_FAILED,true); // valid reaches stub
    check([](auto&p,auto&,auto&,auto*){p.horizontal_size=144;},VA_STATUS_ERROR_INVALID_PARAMETER);
    check([](auto&p,auto&,auto&,auto*){p.vertical_size=0;},VA_STATUS_ERROR_INVALID_PARAMETER);
    check([](auto&p,auto&,auto&,auto*){p.picture_coding_type=0;},VA_STATUS_ERROR_INVALID_PARAMETER);
    check([](auto&p,auto&,auto&,auto*){p.picture_coding_extension.bits.picture_structure=1;},VA_STATUS_ERROR_UNIMPLEMENTED);
    check([](auto&p,auto&,auto&,auto*){p.picture_coding_extension.bits.progressive_frame=0;},VA_STATUS_ERROR_UNIMPLEMENTED);
    check([](auto&p,auto&,auto&,auto*){p.picture_coding_extension.bits.repeat_first_field=1;},VA_STATUS_ERROR_UNIMPLEMENTED);
    check([&](auto&p,auto&,auto&,auto*){p.picture_coding_type=2;p.f_code=0x11ff;p.forward_reference_picture=surfaces[0];},VA_STATUS_ERROR_INVALID_SURFACE);
    check([&](auto&p,auto&,auto&,auto*){p.picture_coding_type=2;p.f_code=0x11ff;p.forward_reference_picture=surfaces[1];},VA_STATUS_ERROR_OPERATION_FAILED,true);
    check([&](auto&p,auto&,auto&,auto*){p.picture_coding_type=3;p.f_code=0x1111;p.forward_reference_picture=surfaces[1];p.backward_reference_picture=surfaces[2];},VA_STATUS_ERROR_OPERATION_FAILED,true);
    check([](auto&,auto&iq,auto&,auto*){iq.load_intra_quantiser_matrix=1;},VA_STATUS_ERROR_INVALID_PARAMETER);
    check([](auto&,auto&iq,auto&,auto*){iq.load_intra_quantiser_matrix=1;iq.load_chroma_intra_quantiser_matrix=1;memset(iq.intra_quantiser_matrix,8,64);memset(iq.chroma_intra_quantiser_matrix,9,64);},VA_STATUS_ERROR_UNIMPLEMENTED);
    check([](auto&,auto&,auto&s,auto*){s.slice_vertical_position=1;},VA_STATUS_ERROR_INVALID_PARAMETER);
    check([](auto&,auto&,auto&s,auto*){s.quantiser_scale_code=2;},VA_STATUS_ERROR_INVALID_PARAMETER);
    check([](auto&,auto&,auto&s,auto*){s.macroblock_offset=64;},VA_STATUS_ERROR_INVALID_PARAMETER);
    check([](auto&,auto&,auto&,auto*d){d[2]=0;},VA_STATUS_ERROR_INVALID_PARAMETER);
    check([](auto&,auto&,auto&s,auto*d){s.intra_slice_flag=1;s.macroblock_offset=47;d[4]=12;},VA_STATUS_ERROR_UNIMPLEMENTED);
    VAConfigID hconfig;VAContextID hdecoder;
    assert(table.vaCreateConfig(&context,VAProfileH264Main,VAEntrypointVLD,nullptr,0,&hconfig)==VA_STATUS_SUCCESS);
    assert(table.vaCreateContext(&context,hconfig,128,80,VA_PROGRESSIVE,nullptr,0,&hdecoder)==VA_STATUS_SUCCESS);
    assert(table.vaBeginPicture(&context,hdecoder,surfaces[0])==VA_STATUS_SUCCESS);
    VAPictureParameterBufferH264 hp{};VASliceParameterBufferH264 hs{};
    hp.CurrPic.picture_id=surfaces[0];
    for(auto &ref:hp.ReferenceFrames){ref.picture_id=VA_INVALID_SURFACE;ref.flags=VA_PICTURE_H264_INVALID;}
    unsigned char hd[5]={0x65,1,2,3,4};
    hs.slice_data_size=5;hs.slice_data_flag=VA_SLICE_DATA_FLAG_ALL;
    VABufferID hids[3];
    assert(table.vaCreateBuffer(&context,hdecoder,VAPictureParameterBufferType,sizeof(hp),1,&hp,&hids[0])==VA_STATUS_SUCCESS);
    assert(table.vaCreateBuffer(&context,hdecoder,VASliceParameterBufferType,sizeof(hs),1,&hs,&hids[1])==VA_STATUS_SUCCESS);
    assert(table.vaCreateBuffer(&context,hdecoder,VASliceDataBufferType,sizeof(hd),1,hd,&hids[2])==VA_STATUS_SUCCESS);
    assert(table.vaRenderPicture(&context,hdecoder,hids,3)==VA_STATUS_SUCCESS);
    auto hbefore=opens();
    assert(table.vaEndPicture(&context,hdecoder)==VA_STATUS_ERROR_UNSUPPORTED_PROFILE);
    assert(opens()==hbefore);
    for(auto id:hids)assert(table.vaDestroyBuffer(&context,id)==VA_STATUS_SUCCESS);
    assert(table.vaDestroyContext(&context,hdecoder)==VA_STATUS_SUCCESS);
    assert(unexpected()==0);
    assert(table.vaDestroyContext(&context,decoder)==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,surfaces,3)==VA_STATUS_SUCCESS);
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    assert(allocations()==closes()&&maps()==0&&unexpected()==0);
    close(fd);dlclose(handle);
    puts("PASS: complete MPEG2 submissions checked before stub engine open; malformed layouts stay host-only");
}
