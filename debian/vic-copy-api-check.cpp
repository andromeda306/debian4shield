// No GPU access: verify the exact padded NV12 layout and disjoint parallel copies.
#include <cassert>
#include <thread>
#include <vector>
#include "vic-copy-rows.h"
#include "decoder-linear-download.h"
int main() {
    const unsigned pitches[2]={2048,2048},offsets[2]={0,2048*1088};
    constexpr size_t bytes=1920*1620;
    const size_t source_bytes=offsets[1]+size_t(539)*2048+1920;
    std::vector<unsigned char> source(source_bytes),reference(bytes),parallel(bytes+64,0xa5);
    for(size_t i=0;i<source.size();++i)source[i]=static_cast<unsigned char>((i*37+i/113)%251);
    const auto original=source;
    for(unsigned row=0;row<1620;++row) {
        unsigned plane=row>=1080,y=plane?row-1080:row;
        std::memcpy(reference.data()+size_t(row)*1920,source.data()+offsets[plane]+size_t(y)*pitches[plane],1920);
    }
    bool second=false;
    std::thread worker([&]{second=shield_copy_nv12_rows(parallel.data()+32,bytes,source.data(),source.size(),pitches,offsets,810,1620);});
    assert(shield_copy_nv12_rows(parallel.data()+32,bytes,source.data(),source.size(),pitches,offsets,0,810));
    worker.join();assert(second);
    assert(!std::memcmp(reference.data(),parallel.data()+32,bytes));
    for(unsigned i=0;i<32;++i)assert(parallel[i]==0xa5&&parallel[bytes+32+i]==0xa5);
    assert(source==original);
    assert(!shield_copy_nv12_rows(parallel.data()+32,bytes-1,source.data(),source.size(),pitches,offsets,0,1620));
    assert(!shield_copy_nv12_rows(parallel.data()+32,bytes,source.data(),source.size()-1,pitches,offsets,0,1620));
    assert(!shield_copy_nv12_rows(parallel.data()+32,bytes,source.data(),source.size(),pitches,offsets,811,810));
    assert(!shield_copy_nv12_rows(parallel.data()+32,bytes,source.data(),source.size(),pitches,offsets,0,1621));
    const unsigned short_pitch[2]={1919,2048};
    assert(!shield_copy_nv12_rows(parallel.data()+32,bytes,source.data(),source.size(),short_pitch,offsets,0,1620));
    std::vector<unsigned char> padded(source_bytes+64,0),expected(source_bytes,0);
    bool result=false;
    std::thread download([&]{result=shield_copy_linear_nv12(padded.data()+32,source_bytes,source.data(),source.size(),2048,pitches,offsets,1,2);});
    assert(shield_copy_linear_nv12(padded.data()+32,source_bytes,source.data(),source.size(),2048,pitches,offsets,0,2));
    download.join();assert(result);
    for(unsigned p=0;p<2;++p)for(unsigned y=0;y<(p?540:1080);++y)
        std::memcpy(expected.data()+offsets[p]+size_t(y)*2048,source.data()+offsets[p]+size_t(y)*2048,1920);
    assert(!std::memcmp(expected.data(),padded.data()+32,source_bytes));
    for(unsigned i=0;i<32;++i)assert(!padded[i]&&!padded[source_bytes+32+i]);
    assert(!shield_copy_linear_nv12(padded.data()+32,source_bytes,source.data(),source.size()-1,2048,pitches,offsets,0,2));
    assert(!shield_copy_linear_nv12(padded.data()+32,source_bytes,source.data(),source.size(),2048,pitches,offsets,2,2));
    assert(!shield_copy_linear_nv12(padded.data()+32,source_bytes,source.data(),source.size(),2048,pitches,offsets,0,3));

}
