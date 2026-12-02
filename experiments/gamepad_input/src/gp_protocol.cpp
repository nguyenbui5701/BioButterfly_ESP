#include "gp_protocol.h"
#include <cstring>
namespace gp {
static void put(uint8_t* p,uint32_t v,unsigned n) { for(unsigned i=0;i<n;++i) p[i]=uint8_t(v>>(8*i)); }
static uint32_t get(const uint8_t* p,unsigned n) { uint32_t v=0;for(unsigned i=0;i<n;++i)v|=uint32_t(p[i])<<(8*i);return v; }
bool valid_map(Map m) { return m.axes>=1&&m.axes<=4&&m.buttons<=16; }
void encode(const Frame& f,Wire& w) {
    w[0]=0x7e;w[1]=0xb2;w[2]=1;w[3]=uint8_t(f.kind);
    put(w+4,f.session,4);put(w+8,f.seq,4);w[12]=f.axis_count;w[13]=f.button_count;put(w+14,f.flags,2);
    for(unsigned i=0;i<4;++i)put(w+16+2*i,uint16_t(f.axes[i]),2);
    put(w+24,f.buttons,2);put(w+26,0,2);
}
Result decode(const uint8_t* b,std::size_t n,Kind kind,const uint8_t* source,const uint8_t* peer,uint32_t session,Map map,Frame& out) {
    if(!b||n!=wire_size)return Result::length;
    if(!source||!peer||std::memcmp(source,peer,6))return Result::peer;
    if(b[0]!=0x7e||b[1]!=0xb2)return Result::magic;
    if(b[2]!=1)return Result::version;
    if((kind!=Kind::input&&kind!=Kind::ack)||b[3]!=uint8_t(kind))return Result::kind;
    if(!session||get(b+4,4)!=session)return Result::session;
    if(!get(b+8,4))return Result::sequence;
    if(!valid_map(map)||b[12]!=map.axes||b[13]!=map.buttons)return Result::counts;
    if(get(b+14,2)!=3)return Result::flags;
    Frame f{};f.kind=kind;f.session=session;f.seq=get(b+8,4);f.axis_count=b[12];f.button_count=b[13];f.flags=3;
    for(unsigned i=0;i<4;++i) {
        const uint32_t u=get(b+16+2*i,2);
        const int32_t v=u>=32768?int32_t(u)-65536:int32_t(u);
        if(v < -1000||v>1000||(i>=map.axes&&v))return Result::axis;
        f.axes[i]=int16_t(v);
    }
    f.buttons=uint16_t(get(b+24,2));
    const uint32_t mask=(uint32_t(1)<<map.buttons)-1;
    if(uint32_t(f.buttons)&~mask)return Result::bitmap;
    if(get(b+26,2))return Result::reserved;
    out=f;return Result::ok;
}
bool Receiver::tick(uint32_t now) {
    if(state!=State::ok||uint32_t(now-last_ms)<stale_ms)return false;
    state=State::stale;++losses;
    display.flags=0;display.buttons=0;for(auto& v:display.axes)v=0;
    return true;
}
Result Receiver::accept(const uint8_t* b,std::size_t n,const uint8_t* source,const uint8_t* peer,uint32_t session,Map map,uint32_t now,Frame& ack) {
    Frame f{};Result r=decode(b,n,Kind::input,source,peer,session,map,f);
    if(r==Result::ok&&f.seq<=last_seq)r=f.seq==last_seq?Result::duplicate:Result::reverse;
    if(r!=Result::ok){++rejected;return r;}
    last_seq=f.seq;last_ms=now;++accepted;display=f;state=State::ok;
    ack=f;ack.kind=Kind::ack;return Result::ok;
}
bool Pending::arm(const Frame& f,uint32_t now) {
    if(active_||f.kind!=Kind::input||!f.session||!f.seq)return false;
    sent_=f;sent_ms_=now;active_=true;return true;
}
bool Pending::expire(uint32_t now) {
    if(!active_||uint32_t(now-sent_ms_)<ack_ms)return false;
    active_=false;return true;
}
Result Pending::accept(const uint8_t* b,std::size_t n,const uint8_t* source,const uint8_t* peer,uint32_t now,uint32_t& rtt) {
    if(!active_)return Result::unsent;
    Frame a{};Result r=decode(b,n,Kind::ack,source,peer,sent_.session,{sent_.axis_count,sent_.button_count},a);
    if(r!=Result::ok)return r;
    if(a.seq!=sent_.seq)return Result::mismatch;
    Wire expected{};Frame echo=sent_;echo.kind=Kind::ack;encode(echo,expected);
    if(std::memcmp(expected,b,wire_size))return Result::mismatch;
    const uint32_t age=now-sent_ms_;
    if(age>=ack_ms){active_=false;return Result::late;}
    rtt=age;active_=false;return Result::ok;
}
}
