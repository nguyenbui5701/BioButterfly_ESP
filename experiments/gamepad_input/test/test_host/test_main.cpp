#include "gp_protocol.h"
#include "gp_input.h"
#include <cstring>
#include <cstdio>
#include <cstdlib>
using namespace gp;
#ifdef GP_USE_UNITY
#include <unity.h>
void setUp(){}
void tearDown(){}
#define CHECK(x) TEST_ASSERT_TRUE(x)
#else
#define CHECK(x) do {if(!(x)){std::fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#x);std::exit(1);}}while(0)
#endif
static const uint8_t peer[6]={2,0,0,0,0,1},other[6]={2,0,0,0,0,2};
static const uint32_t session=0x11223344;
static const Map map{2,3};
static Frame sample(){return Frame{Kind::input,session,1,2,3,3,{-1000,1000,0,0},5};}
static void codec(){
    const uint8_t golden[]={0x7e,0xb2,1,1,0x44,0x33,0x22,0x11,1,0,0,0,2,3,3,0,0x18,0xfc,0xe8,3,0,0,0,0,5,0,0,0};
    Wire w{};Frame f{};encode(sample(),w);
    CHECK(!std::memcmp(w,golden,28));
    CHECK(decode(w,28,Kind::input,peer,peer,session,map,f)==Result::ok&&f.axes[0]==-1000&&f.axes[1]==1000&&f.buttons==5);
    CHECK(decode(w,27,Kind::input,peer,peer,session,map,f)==Result::length);
    CHECK(decode(w,29,Kind::input,peer,peer,session,map,f)==Result::length);
    CHECK(decode(nullptr,28,Kind::input,peer,peer,session,map,f)==Result::length);
    CHECK(decode(w,28,Kind::input,other,peer,session,map,f)==Result::peer);
    CHECK(decode(w,28,Kind::input,peer,peer,0,map,f)==Result::session);
    CHECK(decode(w,28,Kind::input,peer,peer,session+1,map,f)==Result::session);
    CHECK(decode(w,28,Kind::input,peer,peer,session,{1,3},f)==Result::counts);
    CHECK(decode(w,28,Kind::ack,peer,peer,session,map,f)==Result::kind);
    struct Bad{unsigned at;uint8_t value;Result r;};
    const Bad bad[]={{1,0xb1,Result::magic},{2,2,Result::version},{3,3,Result::kind},{8,0,Result::sequence},{12,0,Result::counts},{13,17,Result::counts},{14,1,Result::flags},{15,1,Result::flags},{16,0x17,Result::axis},{18,0xe9,Result::axis},{20,1,Result::axis},{24,8,Result::bitmap},{26,1,Result::reserved}};
    for(const auto& x:bad){encode(sample(),w);w[x.at]=x.value;CHECK(decode(w,28,Kind::input,peer,peer,session,map,f)==x.r);}
    Frame full{Kind::input,session,1,4,16,3,{-1,0,1,999},65535};encode(full,w);
    CHECK(decode(w,28,Kind::input,peer,peer,session,{4,16},f)==Result::ok&&f.axes[0]==-1&&f.buttons==65535);
    Frame no=sample();no.button_count=0;no.buttons=0;encode(no,w);
    CHECK(decode(w,28,Kind::input,peer,peer,session,{2,0},f)==Result::ok);
    CHECK(!valid_map({0,0})&&!valid_map({5,0})&&!valid_map({1,17}));
    std::puts("PASS wire golden, endian, signed range, counts, flags, reserved, invalid peer/session/kind/length");
}
static void session_ack(){
    Receiver rx;Frame f=sample(),a{};Wire w{},aw{};encode(f,w);
    CHECK(!rx.tick(999)&&rx.state==State::waiting);
    CHECK(rx.accept(w,28,peer,peer,session,map,1000,a)==Result::ok&&a.kind==Kind::ack);
    encode(a,aw);w[3]=2;CHECK(!std::memcmp(w,aw,28));w[3]=1;
    CHECK(rx.accept(w,28,peer,peer,session,map,1200,a)==Result::duplicate&&rx.last_ms==1000);
    CHECK(!rx.tick(1449)&&rx.tick(1450)&&rx.display.flags==0&&rx.display.axes[0]==0&&rx.display.buttons==0);
    CHECK(!rx.tick(2000)&&rx.losses==1);
    f.seq=3;encode(f,w);CHECK(rx.accept(w,28,peer,peer,session,map,2100,a)==Result::ok&&rx.state==State::ok);
    f.seq=2;encode(f,w);CHECK(rx.accept(w,28,peer,peer,session,map,2200,a)==Result::reverse&&rx.last_ms==2100);
    w[2]=2;CHECK(rx.accept(w,28,peer,peer,session,map,2300,a)==Result::version&&rx.last_ms==2100);
    Receiver wrap;f=sample();encode(f,w);CHECK(wrap.accept(w,28,peer,peer,session,map,0xffffff00u,a)==Result::ok);
    CHECK(!wrap.tick(193)&&wrap.tick(194));
    f.seq=0xffffffffu;encode(f,w);CHECK(rx.accept(w,28,peer,peer,session,map,2400,a)==Result::ok);
    f.seq=1;encode(f,w);CHECK(rx.accept(w,28,peer,peer,session,map,2450,a)==Result::reverse);
    Pending tx;uint32_t rtt=0;f=sample();a=f;a.kind=Kind::ack;encode(a,aw);
    CHECK(tx.accept(aw,28,peer,peer,100,rtt)==Result::unsent);
    CHECK(tx.arm(f,100)&&!tx.arm(f,101));
    a.axes[0]=-999;encode(a,aw);CHECK(tx.accept(aw,28,peer,peer,105,rtt)==Result::mismatch&&tx.active());
    a=f;a.kind=Kind::ack;a.seq=2;encode(a,aw);CHECK(tx.accept(aw,28,peer,peer,106,rtt)==Result::mismatch);
    a.seq=1;encode(a,aw);CHECK(tx.accept(aw,28,other,peer,107,rtt)==Result::peer);
    CHECK(tx.accept(aw,28,peer,peer,110,rtt)==Result::ok&&rtt==10&&!tx.active());
    CHECK(tx.accept(aw,28,peer,peer,111,rtt)==Result::unsent);
    CHECK(tx.arm(f,200)&&!tx.expire(349)&&tx.expire(350));
    CHECK(tx.arm(f,400)&&tx.accept(aw,28,peer,peer,550,rtt)==Result::late&&!tx.active());
    CHECK(tx.arm(f,0xfffffff0u)&&tx.accept(aw,28,peer,peer,4,rtt)==Result::ok&&rtt==20);
    std::puts("PASS valid-only freshness, stale zeros, sequence, ACK matching, timeout, clock wrap");
}
static void inputs(){
    uint16_t raw=0;const uint16_t s[5]={4095,100,200,300,0},bad[5]={0,1,2,3,4096};
    CHECK(median5(s,raw)&&raw==200);CHECK(!median5(bad,raw));
    Calibration c;int16_t v=99;CHECK(!c.normalize(2000,false,v)&&v==0);
    CHECK(!c.set_center(4096)&&!c.finish());
    CHECK(c.set_center(2000)&&c.observe(1850)&&c.observe(2200)&&!c.finish());
    CHECK(c.observe(1000)&&c.observe(3500)&&c.finish());
    CHECK(c.normalize(2000,false,v)&&v==0);
    CHECK(c.normalize(2050,false,v)&&v==0);
    CHECK(c.normalize(1950,false,v)&&v==0);
    CHECK(c.normalize(2075,false,v)&&v==0);
    CHECK(c.normalize(1000,false,v)&&v==-1000);
    CHECK(c.normalize(3500,false,v)&&v==1000);
    CHECK(c.normalize(1500,false,v)&&v==-473);
    CHECK(c.normalize(2750,true,v)&&v==-473);
    CHECK(c.normalize(0,false,v)&&v==-1000&&c.normalize(4095,false,v)&&v==1000);
    CHECK(!c.normalize(4096,false,v)&&v==0&&!c.observe(0));
    CHECK(c.set_center(2000)&&!c.complete&&!c.normalize(2000,false,v));
    Debounce d;d.sample(false,0);CHECK(!d.valid());d.sample(false,20);CHECK(d.valid()&&!d.pressed());
    d.sample(true,21);d.sample(false,25);d.sample(true,30);d.sample(true,49);CHECK(!d.pressed());
    d.sample(true,50);CHECK(d.pressed());d.sample(false,51);d.sample(false,70);CHECK(d.pressed());
    d.sample(false,71);CHECK(!d.pressed());
    Debounce z;z.sample(true,0xfffffff0u);z.sample(true,3);CHECK(!z.valid());z.sample(true,4);CHECK(z.valid()&&z.pressed());
    std::puts("PASS median5, explicit calibration, asymmetric scaling, deadzone, clamp, inversion, debounce");
}
int main(){
#ifdef GP_USE_UNITY
    UNITY_BEGIN();RUN_TEST(codec);RUN_TEST(session_ack);RUN_TEST(inputs);return UNITY_END();
#else
    codec();session_ack();inputs();std::puts("GP HOST TESTS PASS");return 0;
#endif
}
