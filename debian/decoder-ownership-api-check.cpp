// Exercise actual driver VA image entrypoints under an allocation-only shim.
// No physical device, mapped GEM memory or engine command is used.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <fcntl.h>
#include <initializer_list>
#include <unistd.h>
#include <thread>
#include <atomic>
#include <vector>
#include <future>
#include <chrono>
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




    VAConfigID config;
    assert(table.vaCreateConfig(&context,VAProfileMPEG2Main,VAEntrypointVLD,nullptr,0,&config)==VA_STATUS_SUCCESS);
    auto decoder=[&](VAConfigID cfg) {
        VAContextID id;
        assert(table.vaCreateContext(&context,cfg,128,80,VA_PROGRESSIVE,nullptr,0,&id)==VA_STATUS_SUCCESS);
        return id;
    };
    auto surfaces=[&](unsigned count) {
        std::vector<VASurfaceID> ids(count);
        assert(table.vaCreateSurfaces2(&context,VA_RT_FORMAT_YUV420,128,80,ids.data(),count,nullptr,0)==VA_STATUS_SUCCESS);
        return ids;
    };
    auto picture=[&](VAContextID id,VASurfaceID forward,VASurfaceID backward) {
        VAPictureParameterBufferMPEG2 data{};
        data.horizontal_size=128;data.vertical_size=80;data.picture_coding_type=1;
        data.picture_coding_extension.bits.picture_structure=3;
        data.forward_reference_picture=forward;data.backward_reference_picture=backward;
        VABufferID buffer;
        assert(table.vaCreateBuffer(&context,id,VAPictureParameterBufferType,sizeof(data),1,&data,&buffer)==VA_STATUS_SUCCESS);
        VAStatus result=table.vaRenderPicture(&context,id,&buffer,1);
        assert(table.vaDestroyBuffer(&context,buffer)==VA_STATUS_SUCCESS);
        return result;
    };
    // Regression: old driver closes this GEM while op.output().bo still points
    // at it. Stop at the counter assertion; never dereference the stale pointer.
    auto first=surfaces(1);auto id=decoder(config);auto before=closes();
    assert(table.vaBeginPicture(&context,id,first[0])==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,first.data(),1)==VA_STATUS_SUCCESS);
    assert(closes()==before);
    auto next=surfaces(1);
    assert(table.vaBeginPicture(&context,id,next[0])==VA_STATUS_SUCCESS);
    assert(closes()==before+1);
    assert(table.vaDestroyContext(&context,id)==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,next.data(),1)==VA_STATUS_SUCCESS);
    assert(allocations()==closes());

    // Suspend allocation while CreateSurfaces2 owns the public API lock. A
    // simultaneous query must wait even though it never accesses the table.
    auto arm=reinterpret_cast<void (*)()>(dlsym(RTLD_DEFAULT,"shield_test_arm_allocation_pause"));
    auto paused=reinterpret_cast<bool (*)()>(dlsym(RTLD_DEFAULT,"shield_test_wait_allocation_pause"));
    auto release=reinterpret_cast<void (*)()>(dlsym(RTLD_DEFAULT,"shield_test_release_allocation_pause"));
    assert(arm&&paused&&release);
    arm();
    auto allocation=std::async(std::launch::async,[&] {return surfaces(1);});
    assert(paused());
    std::promise<void> query_started;
    auto query=std::async(std::launch::async,[&] {
        VAImageFormat format{};int count=0;query_started.set_value();
        return table.vaQueryImageFormats(&context,&format,&count);
    });
    query_started.get_future().wait();
    assert(query.wait_for(std::chrono::milliseconds(100))==std::future_status::timeout);
    release();
    auto allocation_ids=allocation.get();
    assert(query.get()==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,allocation_ids.data(),1)==VA_STATUS_SUCCESS);
    assert(allocations()==closes());

    // Copied picture metadata must keep both references alive even after the
    // application releases parameter buffers and surface handles.
    auto group=surfaces(3);id=decoder(config);before=closes();
    assert(table.vaBeginPicture(&context,id,group[0])==VA_STATUS_SUCCESS);
    assert(picture(id,group[1],group[2])==VA_STATUS_SUCCESS);
    // Mapped application metadata cannot be safely consumed by the driver.
    VAPictureParameterBufferMPEG2 mapped_picture{};
    VABufferID mapped_id;void *mapped=nullptr;
    assert(table.vaCreateBuffer(&context,id,VAPictureParameterBufferType,sizeof(mapped_picture),1,&mapped_picture,&mapped_id)==VA_STATUS_SUCCESS);
    assert(table.vaMapBuffer(&context,mapped_id,&mapped)==VA_STATUS_SUCCESS);
    assert(table.vaRenderPicture(&context,id,&mapped_id,1)==VA_STATUS_ERROR_OPERATION_FAILED);
    assert(table.vaUnmapBuffer(&context,mapped_id)==VA_STATUS_SUCCESS);
    assert(table.vaDestroyBuffer(&context,mapped_id)==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,&group[1],2)==VA_STATUS_SUCCESS);
    assert(closes()==before);
    assert(picture(id,group[1],VA_INVALID_SURFACE)==VA_STATUS_ERROR_INVALID_SURFACE);
    assert(closes()==before); // rejected metadata must not drop retained storage
    assert(picture(id,VA_INVALID_SURFACE,VA_INVALID_SURFACE)==VA_STATUS_SUCCESS);
    assert(closes()==before+2);
    assert(picture(id,group[0],group[0])==VA_STATUS_SUCCESS); // alias output twice
    assert(table.vaDestroySurfaces(&context,group.data(),1)==VA_STATUS_SUCCESS);
    assert(closes()==before+2);
    assert(table.vaDestroyContext(&context,id)==VA_STATUS_SUCCESS);
    assert(closes()==before+3&&allocations()==closes());

    // H264 preflight only, no engine: all16 reference slots are retained, then
    // replaced by an empty list without leaving hidden storage references.
    VAConfigID hconfig;
    assert(table.vaCreateConfig(&context,VAProfileH264Main,VAEntrypointVLD,nullptr,0,&hconfig)==VA_STATUS_SUCCESS);
    group=surfaces(17);id=decoder(hconfig);before=closes();
    assert(table.vaBeginPicture(&context,id,group[0])==VA_STATUS_SUCCESS);
    auto h264=[&](unsigned count) {
        VAPictureParameterBufferH264 data{};data.num_ref_frames=count;
        for(unsigned i=0;i<16;++i)data.ReferenceFrames[i].picture_id=group[i+1];
        VABufferID buffer;
        assert(table.vaCreateBuffer(&context,id,VAPictureParameterBufferType,sizeof(data),1,&data,&buffer)==VA_STATUS_SUCCESS);
        auto result=table.vaRenderPicture(&context,id,&buffer,1);
        assert(table.vaDestroyBuffer(&context,buffer)==VA_STATUS_SUCCESS);
        return result;
    };
    assert(h264(16)==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,group.data(),17)==VA_STATUS_SUCCESS);
    assert(closes()==before);
    assert(h264(0)==VA_STATUS_SUCCESS);
    assert(closes()==before+16);
    assert(table.vaDestroyContext(&context,id)==VA_STATUS_SUCCESS);
    assert(allocations()==closes());

    // Independent contexts/threads contend on the public table, without any
    // hardware access. Returned application mappings remain valid until unmap.
    std::vector<std::thread> threads;
    for(unsigned worker=0;worker<8;++worker)threads.emplace_back([&] {
        for(unsigned iteration=0;iteration<250;++iteration) {
            VABufferID buffer;void *mapping=nullptr;
            assert(table.vaCreateBuffer(&context,0,VASliceDataBufferType,16,1,nullptr,&buffer)==VA_STATUS_SUCCESS);
            assert(table.vaMapBuffer(&context,buffer,&mapping)==VA_STATUS_SUCCESS);
            static_cast<unsigned char*>(mapping)[0]=0x5a;
            assert(table.vaDestroyBuffer(&context,buffer)==VA_STATUS_ERROR_OPERATION_FAILED);
            assert(table.vaUnmapBuffer(&context,buffer)==VA_STATUS_SUCCESS);
            assert(table.vaDestroyBuffer(&context,buffer)==VA_STATUS_SUCCESS);
            assert(table.vaMapBuffer(&context,buffer,&mapping)==VA_STATUS_ERROR_INVALID_BUFFER);
        }
    });
    for(auto &thread:threads)thread.join();threads.clear();
    for(unsigned iteration=0;iteration<128;++iteration) {
        group=surfaces(2);id=decoder(config);
        assert(table.vaBeginPicture(&context,id,group[0])==VA_STATUS_SUCCESS);
        std::atomic<bool> start{false};VAStatus submitted=VA_STATUS_ERROR_UNKNOWN;
        threads.emplace_back([&] {while(!start.load())std::this_thread::yield();submitted=picture(id,group[1],VA_INVALID_SURFACE);});
        threads.emplace_back([&] {while(!start.load())std::this_thread::yield();assert(table.vaDestroySurfaces(&context,&group[1],1)==VA_STATUS_SUCCESS);});
        start=true;
        for(auto &thread:threads)thread.join();threads.clear();
        assert(submitted==VA_STATUS_SUCCESS||submitted==VA_STATUS_ERROR_INVALID_SURFACE);
        assert(table.vaDestroySurfaces(&context,group.data(),1)==VA_STATUS_SUCCESS);
        assert(table.vaDestroyContext(&context,id)==VA_STATUS_SUCCESS);
        assert(allocations()==closes());
    }
    // Termination can retire contexts after surface handles were removed.
    group=surfaces(1);id=decoder(config);
    assert(table.vaBeginPicture(&context,id,group[0])==VA_STATUS_SUCCESS);
    assert(table.vaDestroySurfaces(&context,group.data(),1)==VA_STATUS_SUCCESS);
    assert(allocations()==closes()+1);
    assert(init(&context)==VA_STATUS_ERROR_OPERATION_FAILED); // no double init leak
    assert(table.vaTerminate(&context)==VA_STATUS_SUCCESS);
    VAImageFormat format{};int count=0;
    assert(table.vaQueryImageFormats(&context,&format,&count)==VA_STATUS_ERROR_INVALID_DISPLAY);
    assert(allocations()==closes()&&unexpected()==0);
    close(fd);dlclose(handle);
    puts("PASS: picture storage ownership, replacement, teardown and threaded API retirement; no engine opened");
}
