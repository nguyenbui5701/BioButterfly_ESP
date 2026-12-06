#pragma once
#include <array>
#include <cstdint>
#include <cstddef>
#include "gp_input.h"
namespace fcf {
// CAL-IF-001: 36 bytes, magic FCAL, LE16 schema=1/map=1,
// four ordered LE16 low/center/high triples, LE32 IEEE CRC of bytes 0..31.
using CalRecord=std::array<uint8_t,36>;
inline uint32_t crc32(const uint8_t* p,std::size_t n){
    uint32_t c=0xffffffffu;
    while(n--){c^=*p++;for(unsigned i=0;i<8;++i)c=(c>>1)^((0u-(c&1u))&0xedb88320u);}
    return ~c;
}
inline void put_le(uint8_t* p,uint32_t v,unsigned n){for(unsigned i=0;i<n;++i)p[i]=uint8_t(v>>(8*i));}
inline uint32_t get_le(const uint8_t* p,unsigned n){uint32_t v=0;for(unsigned i=0;i<n;++i)v|=uint32_t(p[i])<<(8*i);return v;}
inline bool decode(const CalRecord& b,gp::Calibration (&out)[4]){
    if(b[0]!='F'||b[1]!='C'||b[2]!='A'||b[3]!='L'||get_le(b.data()+4,2)!=1||get_le(b.data()+6,2)!=1||get_le(b.data()+32,4)!=crc32(b.data(),32))return false;
    gp::Calibration candidate[4];
    for(unsigned i=0;i<4;++i){const auto* p=b.data()+8+6*i;auto lo=get_le(p,2),mid=get_le(p+2,2),hi=get_le(p+4,2);
        if(mid<200||mid>3895||lo>=mid||hi<=mid||hi>4095||!candidate[i].set_center(uint16_t(mid))||!candidate[i].observe(uint16_t(lo))||!candidate[i].observe(uint16_t(hi))||!candidate[i].finish())return false;
    }
    for(unsigned i=0;i<4;++i)out[i]=candidate[i];
    return true;
}
inline bool encode(const gp::Calibration (&a)[4],CalRecord& b){
    CalRecord c{};c[0]='F';c[1]='C';c[2]='A';c[3]='L';put_le(c.data()+4,1,2);put_le(c.data()+6,1,2);
    for(unsigned i=0;i<4;++i){if(!a[i].complete||!a[i].centered)return false;auto* p=c.data()+8+6*i;put_le(p,a[i].low,2);put_le(p+2,a[i].center,2);put_le(p+4,a[i].high,2);}
    put_le(c.data()+32,crc32(c.data(),32),4);gp::Calibration verified[4];if(!decode(c,verified))return false;b=c;return true;
}
struct Retry {
    uint32_t since=0,delay_ms=500;bool waiting=false;
    bool due(uint32_t now) const{return !waiting||uint32_t(now-since)>=delay_ms;}
    void failed(uint32_t now){since=now;if(waiting)delay_ms=delay_ms<2500?delay_ms*2:5000;else delay_ms=500;waiting=true;}
    void connected(){waiting=false;delay_ms=500;}
};
struct Neutral {
    bool tracking=false;uint32_t since=0;
    bool observe(uint32_t now,bool valid_neutral){if(!valid_neutral){tracking=false;return false;}if(!tracking){tracking=true;since=now;}return uint32_t(now-since)>=500;}
    void clear(){tracking=false;}
};
}
