#include "fc_safety.h"
#include <array>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <vector>
#include <string>
#include <sstream>
#include <iomanip>
using fc::Mode;
using fc::Reason;
using fc::FC_STATE_V1;
using Ax=std::array<int16_t,4>;
using Peer=std::array<uint8_t,6>;
const Peer peer={{2,1,2,3,4,5}}, other={{2,1,2,3,4,6}};
const Ax zero={{0,0,0,0}}, motion={{123,-650,-500,77}}, steer={{0,0,-500,0}};
const uint32_t sid=0x12345678u;
const uint64_t seed=0x5A17C003u;
static unsigned long checks=0,events=0;
static std::array<unsigned long,6> modes{};
static std::string context,detail;
static unsigned episode=0,kind=0;
static void require(bool ok,const char* expr,int line){
    ++checks;if(!ok){std::cerr<<"FAIL line="<<line<<" expr="<<expr<<" context="<<context<<" episode="<<episode<<" kind="<<kind<<" events="<<events<<" detail="<<detail<<"\n";std::exit(1);}
}
#define CHECK(x) require(bool(x),#x,__LINE__)
static fc::Health healthy(){fc::Health h;h.calibration=h.power_valid=h.power_healthy=h.actuator_config=true;return h;}
static gp::Frame frame(uint32_t seq,Ax a=zero,uint16_t buttons=0,uint32_t session=sid){
    gp::Frame f{};f.kind=gp::Kind::input;f.session=session;f.seq=seq;f.axis_count=4;f.button_count=6;f.flags=3;f.buttons=buttons;
    for(unsigned i=0;i<4;++i)f.axes[i]=a[i];
    return f;
}
static void encode(uint32_t seq,gp::Wire& w,Ax a=zero,uint16_t b=0,uint32_t session=sid){gp::encode(frame(seq,a,b,session),w);}
struct Driver {
    fc::Supervisor k;fc::Health h=healthy();uint32_t t=0,seq=0,session=sid;uint64_t epoch=1;
    explicit Driver(uint32_t start=0,bool bind=true):t(start){observe(k.state(),Mode::BOOTING);if(bind){CHECK(k.provision(epoch,session,peer,t,h));observe(k.state(),Mode::DISARMED);}}
    FC_STATE_V1 observe(FC_STATE_V1 s,Mode expected){
        ++events;++modes[static_cast<unsigned>(s.mode)];
        if(s.mode!=expected)std::cerr<<"expected="<<int(expected)<<" actual="<<int(s.mode)<<" reason="<<int(s.reason)<<" t="<<t<<" last_seq="<<s.last_seq<<" age="<<s.age_ms<<" gen="<<s.generation<<"\n";
        CHECK(s.mode==expected);CHECK(s.requested_throttle<=1000);CHECK(s.requested_steer>=-1000&&s.requested_steer<=1000);
        if(expected==Mode::ACTIVE){CHECK(h.healthy());CHECK(s.virtual_enable&&s.effective_throttle>0&&s.effective_throttle<=1000);CHECK(s.age_ms<450&&s.session==session&&s.last_seq>0);CHECK(s.effective_throttle==s.requested_throttle&&s.effective_steer==s.requested_steer);}
        else CHECK(!s.virtual_enable&&s.effective_throttle==0&&s.effective_steer==0);
        return s;
    }
    FC_STATE_V1 raw(const gp::Wire& w,Mode expected,uint32_t dt=0,const Peer& p=peer,std::size_t n=gp::wire_size,uint64_t e=0,uint64_t g=0){
        t+=dt;fc::Event ev{w,n,p.data(),t,e?e:epoch,g?g:k.state().generation};
        std::ostringstream os;os<<"rx_ms="<<t<<" epoch="<<ev.epoch<<" generation="<<ev.generation<<" len="<<n<<" peer_ok="<<(p==peer)<<" prior_mode="<<int(k.state().mode)<<" prior_seq="<<k.state().last_seq<<" wire=";
        for(auto b:w)os<<std::hex<<std::setw(2)<<std::setfill('0')<<unsigned(b);
        detail=os.str();return observe(k.batch(t,h,&ev,1),expected);
    }
    FC_STATE_V1 send(Mode expected,uint32_t dt=50,Ax a=zero,uint16_t b=0){
        gp::Wire w{};encode(++seq,w,a,b,session);auto s=raw(w,expected,dt);
        if(b&8){CHECK(s.last_seq!=seq);CHECK(s.reason==Reason::stop||s.mode==Mode::FAULT_LATCHED);}
        else {CHECK(s.last_seq==seq&&s.age_ms==0);if(expected==Mode::ACTIVE){CHECK(s.effective_throttle==uint16_t(a[1]<0?-int(a[1]):0));CHECK(s.effective_steer==-a[2]);}}
        return s;
    }
    FC_STATE_V1 tick(uint32_t dt,Mode expected){t+=dt;detail="tick now="+std::to_string(t)+" dt="+std::to_string(dt);return observe(k.tick(t,h),expected);}
    void neutral(uint32_t end=500){send(Mode::DISARMED,0);for(uint32_t x=0;x<end;){auto d=(end-x<100?end-x:100);x+=d;send(Mode::DISARMED,d);}}
    void hold(uint32_t end=1000){send(Mode::DISARMED,50,zero,1);for(uint32_t x=0;x<end;){auto d=(end-x<100?end-x:100);x+=d;send(Mode::DISARMED,d,zero,1);}}
    void arm(){neutral();hold();send(Mode::ARMED_IDLE,50);}
    void active(){arm();send(Mode::ACTIVE,50,motion);}
    void recover(){send(Mode::FAILSAFE_STOP,50);for(int i=0;i<4;++i)send(Mode::FAILSAFE_STOP,100);send(Mode::DISARMED,100);}
    void bad(const gp::Wire& w,Mode m,uint32_t dt=1,const Peer& p=peer,std::size_t n=28,uint64_t e=0,uint64_t g=0){
        auto old=k.state();auto s=raw(w,m,dt,p,n,e,g);CHECK(s.last_seq==old.last_seq);CHECK(s.age_ms==(old.last_seq?old.age_ms+dt:std::numeric_limits<uint32_t>::max()));if(m==Mode::ACTIVE){CHECK(s.requested_throttle==old.requested_throttle&&s.requested_steer==old.requested_steer);CHECK(s.effective_throttle==old.effective_throttle&&s.effective_steer==old.effective_steer);}
    }
};
static void c0(){
    context="C0 mapping and golden bytes";
    const gp::Wire golden={0x7e,0xb2,1,1,0x78,0x56,0x34,0x12,4,3,2,1,4,6,3,0,0xe8,3,0x18,0xfc,0x18,0xfc,0,0,9,0,0,0};
    gp::Wire actual{};encode(0x01020304u,actual,{{1000,-1000,-1000,0}},9);
    for(unsigned i=0;i<28;++i)CHECK(actual[i]==golden[i]);
    gp::Frame f{};CHECK(gp::decode(golden,28,gp::Kind::input,peer.data(),peer.data(),sid,{4,6},f)==gp::Result::ok);
    fc::Input in{};CHECK(fc::map_input(f,42,in));CHECK(in.cmd.session==sid&&in.cmd.seq==0x01020304u&&in.cmd.rx_ms==42);CHECK(in.cmd.throttle==1000&&in.cmd.steer==1000&&in.cmd.arm_level==1&&in.cmd.stop_level==1&&!in.axes_neutral&&in.buttons==9);
    for(unsigned axis=0;axis<4;++axis)for(int x=-1000;x<=1000;++x){Ax a=zero;a[axis]=int16_t(x);CHECK(fc::map_input(frame(1,a),0,in));CHECK(in.axes_neutral==(x==0));CHECK(in.cmd.throttle==(axis==1&&x<0?-x:0));CHECK(in.cmd.steer==(axis==2?-x:0));}
    for(uint16_t b=0;b<64;++b){CHECK(fc::map_input(frame(1,zero,b),0,in));CHECK(in.buttons==b&&in.axes_neutral&&in.cmd.arm_level==bool(b&1)&&in.cmd.stop_level==bool(b&8));}
    auto badmap=frame(1);badmap.axes[0]=1001;CHECK(!fc::map_input(badmap,0,in));badmap=frame(1);badmap.buttons=64;CHECK(!fc::map_input(badmap,0,in));badmap=frame(1);badmap.kind=gp::Kind::ack;CHECK(!fc::map_input(badmap,0,in));badmap=frame(0);CHECK(!fc::map_input(badmap,0,in));badmap=frame(1);badmap.session=0;CHECK(!fc::map_input(badmap,0,in));badmap=frame(1);badmap.axis_count=3;CHECK(!fc::map_input(badmap,0,in));badmap=frame(1);badmap.button_count=5;CHECK(!fc::map_input(badmap,0,in));badmap=frame(1);badmap.flags=0;CHECK(!fc::map_input(badmap,0,in));
    context="C0 decoder rejection matrix";Driver d;d.active();
    struct Mutation{unsigned pos;uint8_t val;gp::Result expected;};
    const Mutation muts[]={{0,0,gp::Result::magic},{2,2,gp::Result::version},{3,2,gp::Result::kind},{4,0,gp::Result::session},{12,3,gp::Result::counts},{13,5,gp::Result::counts},{14,0,gp::Result::flags},{17,0x7f,gp::Result::axis},{24,0x40,gp::Result::bitmap},{26,1,gp::Result::reserved}};
    for(auto m:muts){gp::Wire w{};encode(d.seq+1,w);w[m.pos]=m.val;CHECK(gp::decode(w,28,gp::Kind::input,peer.data(),peer.data(),sid,{4,6},f)==m.expected);d.bad(w,Mode::ACTIVE);}
    gp::Wire w{};encode(0,w);CHECK(gp::decode(w,28,gp::Kind::input,peer.data(),peer.data(),sid,{4,6},f)==gp::Result::sequence);d.bad(w,Mode::ACTIVE);
    encode(d.seq+1,w,zero,8);CHECK(gp::decode(w,27,gp::Kind::input,peer.data(),peer.data(),sid,{4,6},f)==gp::Result::length);d.bad(w,Mode::ACTIVE,1,peer,27);CHECK(gp::decode(w,28,gp::Kind::input,other.data(),peer.data(),sid,{4,6},f)==gp::Result::peer);d.bad(w,Mode::ACTIVE,1,other);d.bad(w,Mode::ACTIVE,1,peer,28,d.epoch+1);
    encode(d.seq,w,motion);d.bad(w,Mode::ACTIVE);encode(d.seq-1,w,motion);d.bad(w,Mode::ACTIVE);encode(d.seq+1,w,zero,0,sid+1);d.bad(w,Mode::ACTIVE);
    std::cout<<"C0 PASS: 28 golden bytes, 8004 single-axis values, 64 bitmaps, mapper/decoder rejection and sequence\n";
}
static void c1(){
    context="C1 boot and release boundaries";
    {Driver d;for(int i=0;i<25;++i)d.send(Mode::DISARMED,50,zero,1);d.send(Mode::DISARMED);d.send(Mode::DISARMED,50,motion);}
    {Driver d;d.neutral(499);d.hold();d.send(Mode::DISARMED);}
    {Driver d;d.neutral();d.hold(999);d.send(Mode::DISARMED);}
    {Driver d;d.neutral();d.hold();d.send(Mode::DISARMED,50,motion);d.send(Mode::DISARMED);}
    {Driver d;d.arm();d.send(Mode::ARMED_IDLE,50,steer);d.send(Mode::ACTIVE,50,motion);d.send(Mode::ARMED_IDLE,50,steer);d.send(Mode::ARMED_IDLE,50,{{0,1000,0,0}});}
    context="C1 all-axis and reserved-button inhibition";
    for(unsigned i=0;i<4;++i){Driver d;d.neutral();Ax a=zero;a[i]=1;d.send(Mode::DISARMED,50,a,1);d.hold();d.send(Mode::DISARMED);}
    for(uint16_t b:{2,4,16,32}){Driver d;d.neutral();d.send(Mode::DISARMED,50,zero,uint16_t(1|b));d.hold();d.send(Mode::DISARMED);}
    {Driver d;d.neutral();d.send(Mode::DISARMED,101,zero,1);d.hold();d.send(Mode::DISARMED);}
    {Driver d;d.neutral();d.send(Mode::DISARMED,50,zero,1);d.send(Mode::DISARMED,101,zero,1);d.hold();d.send(Mode::DISARMED);}
    context="C1 STOP pre-scan / replay / old generation";
    for(bool reverse:{false,true}){Driver d;d.active();auto prev=d.k.state();gp::Wire a{},b{};encode(d.seq+1,a,motion,1);encode(d.seq-1,b,zero,9);d.t+=50;fc::Event x{a,28,peer.data(),d.t,d.epoch,prev.generation},y{b,28,peer.data(),d.t,d.epoch,prev.generation};fc::Event ev[2]={reverse?y:x,reverse?x:y};auto s=d.observe(d.k.batch(d.t,d.h,ev,2),Mode::FAILSAFE_STOP);CHECK(s.last_seq==prev.last_seq&&s.age_ms==50&&s.generation!=prev.generation);d.bad(a,Mode::FAILSAFE_STOP,50,peer,28,d.epoch,prev.generation);auto before=d.k.state();encode(d.seq,b,zero,8);d.bad(b,Mode::FAILSAFE_STOP);CHECK(d.k.state().generation!=before.generation);d.recover();d.send(Mode::DISARMED,50,motion);d.arm();d.send(Mode::ACTIVE,50,motion);}
    {Driver d;d.send(Mode::FAILSAFE_STOP,0,zero,9);d.recover();d.send(Mode::DISARMED,50,motion);}
    context="C1 watchdog 449/450 and tick scheduler";
    {Driver d;d.active();for(int i=0;i<44;++i)d.tick(10,Mode::ACTIVE);d.tick(9,Mode::ACTIVE);auto s=d.tick(1,Mode::FAILSAFE_STOP);CHECK(s.age_ms==450&&s.reason==Reason::timeout);d.send(Mode::FAILSAFE_STOP,50,motion);d.recover();d.send(Mode::DISARMED,50,motion);}
    {Driver d;d.active();gp::Wire w{};encode(d.seq+1,w,motion);w[2]=2;d.bad(w,Mode::ACTIVE,449);d.bad(w,Mode::FAILSAFE_STOP,1);}
    {Driver d;d.arm();d.tick(449,Mode::ARMED_IDLE);gp::Wire w{};encode(d.seq+1,w,motion);auto old=d.k.state();d.bad(w,Mode::FAILSAFE_STOP,1,peer,28,d.epoch,old.generation);}
    context="C1 health and explicit clear";
    for(unsigned f=0;f<6;++f){Driver d;d.active();if(f==0)d.h.calibration=false;if(f==1)d.h.power_valid=false;if(f==2)d.h.power_healthy=false;if(f==3)d.h.actuator_config=false;if(f==4)d.h.external_fault=true;if(f==5)d.h.transport_fault=true;d.tick(1,Mode::FAULT_LATCHED);CHECK(!d.k.clear_fault(d.t,d.h));d.h=healthy();CHECK(!d.k.clear_fault(d.t,d.h));d.send(Mode::FAULT_LATCHED,50,motion);CHECK(!d.k.clear_fault(d.t,d.h));d.send(Mode::FAULT_LATCHED);CHECK(d.k.clear_fault(d.t,d.h));d.observe(d.k.state(),Mode::DISARMED);d.send(Mode::DISARMED,50,motion);}
    {Driver d(0,false);d.h=fc::Health{};CHECK(d.k.provision(1,sid,peer,0,d.h));d.neutral();d.hold();d.send(Mode::DISARMED);d.h=healthy();d.hold();d.send(Mode::DISARMED);}
    {Driver d(0,false);d.h.external_fault=true;d.tick(0,Mode::FAULT_LATCHED);CHECK(!d.k.provision(1,sid,peer,0,d.h));}
    context="C1 session invalidation, reboot, epoch, clock wrap and exhaustion";
    {Driver d;d.active();CHECK(!d.k.provision(2,sid+1,peer,d.t,d.h));d.k.invalidate(d.t,d.h);d.observe(d.k.state(),Mode::DISARMED);gp::Wire w{};encode(d.seq+1,w,motion);d.bad(w,Mode::DISARMED);CHECK(!d.k.provision(1,sid,peer,d.t,d.h));++d.epoch;++d.session;CHECK(d.k.provision(d.epoch,d.session,peer,d.t,d.h));d.seq=0;d.bad(w,Mode::DISARMED);d.send(Mode::DISARMED,50,motion);d.k.reboot(d.t);d.observe(d.k.state(),Mode::BOOTING);CHECK(!d.k.provision(d.epoch,d.session,peer,d.t,d.h));++d.epoch;++d.session;CHECK(d.k.provision(d.epoch,d.session,peer,d.t,d.h));d.seq=0;d.send(Mode::DISARMED,50,zero,1);}
    {Driver d(0xffffff00u);d.active();d.tick(449,Mode::ACTIVE);d.tick(1,Mode::FAILSAFE_STOP);}
    {Driver d;d.active();d.observe(d.k.tick(d.t-1,d.h),Mode::FAULT_LATCHED);CHECK(d.k.state().reason==Reason::clock);}
    {Driver d;d.active();d.observe(d.k.tick(d.t+0x80000000u,d.h),Mode::FAULT_LATCHED);}
    {Driver d;d.active();gp::Wire w{};encode(d.seq+1,w,motion);fc::Event e{w,28,peer.data(),d.t+1,d.epoch,d.k.state().generation};d.observe(d.k.batch(d.t,d.h,&e,1),Mode::FAULT_LATCHED);}
    {Driver d;d.active();gp::Wire w{};encode(d.seq+1,w,motion);fc::Event e{w,28,peer.data(),d.t-1,d.epoch,d.k.state().generation};d.observe(d.k.batch(d.t,d.h,&e,1),Mode::FAULT_LATCHED);}
    {Driver d;d.active();d.seq=0xfffffffeu;d.send(Mode::ACTIVE,50,motion);gp::Wire w{};encode(1,w,motion);d.bad(w,Mode::ACTIVE);encode(0,w,motion);d.bad(w,Mode::ACTIVE);d.tick(448,Mode::FAILSAFE_STOP);}
    context="C1 queue bound and generation boundary";
    {Driver d;d.active();d.observe(d.k.batch(d.t,d.h,nullptr,33),Mode::FAULT_LATCHED);CHECK(d.k.state().reason==Reason::queue);}
    {Driver d;d.observe(d.k.batch(d.t,d.h,nullptr,0,true),Mode::FAULT_LATCHED);}
    {Driver d;d.observe(d.k.batch(d.t,d.h,nullptr,1),Mode::FAULT_LATCHED);}
    {Driver d;d.neutral();d.hold();gp::Wire a{},b{};encode(++d.seq,a);encode(d.seq+1,b,motion);auto g=d.k.state().generation;d.t+=50;fc::Event ev[2]={{a,28,peer.data(),d.t,d.epoch,g},{b,28,peer.data(),d.t,d.epoch,g}};auto s=d.observe(d.k.batch(d.t,d.h,ev,2),Mode::ARMED_IDLE);CHECK(s.last_seq==d.seq);d.send(Mode::ACTIVE,50,motion);}
    {Driver d;d.active();gp::Wire w{};encode(d.seq+1,w,zero,8,sid+1);d.bad(w,Mode::ACTIVE);encode(d.seq+1,w,zero,8);w[26]=1;d.bad(w,Mode::ACTIVE);}
    {Driver d;d.active();d.h.external_fault=true;d.tick(1,Mode::FAULT_LATCHED);d.h=healthy();d.send(Mode::FAULT_LATCHED);d.send(Mode::FAULT_LATCHED,50,zero,8);CHECK(!d.k.clear_fault(d.t,d.h));d.send(Mode::FAULT_LATCHED);CHECK(d.k.clear_fault(d.t,d.h));}
    {Driver d;d.active();d.h.power_valid=false;d.tick(1,Mode::FAULT_LATCHED);d.h=healthy();d.send(Mode::FAULT_LATCHED);d.tick(450,Mode::FAULT_LATCHED);CHECK(!d.k.clear_fault(d.t,d.h));}
    {Driver d;d.active();d.send(Mode::FAILSAFE_STOP,50,zero,8);d.send(Mode::FAILSAFE_STOP,50);d.send(Mode::FAILSAFE_STOP,101);for(int i=0;i<4;++i)d.send(Mode::FAILSAFE_STOP,100);d.send(Mode::DISARMED,100);}
    {Driver d;d.neutral();d.tick(101,Mode::DISARMED);d.hold();d.send(Mode::DISARMED);}
    {Driver d;gp::Wire w{};encode(1,w,motion);d.t=450;fc::Event ev{w,28,peer.data(),0,d.epoch,d.k.state().generation};auto q=d.observe(d.k.batch(d.t,d.h,&ev,1),Mode::DISARMED);CHECK(q.last_seq==0);}
    {Driver d;d.active();gp::Wire w[32]{};fc::Event ev[32]{};d.t+=50;for(unsigned j=0;j<32;++j){encode(d.seq+j+1,w[j],motion);ev[j]={w[j],28,peer.data(),d.t,d.epoch,d.k.state().generation};}auto q=d.observe(d.k.batch(d.t,d.h,ev,32),Mode::ACTIVE);CHECK(q.last_seq==d.seq+32);}
    {Driver d;d.h.transport_fault=true;d.tick(0,Mode::FAULT_LATCHED);}
    std::cout<<"C1 PASS: all six modes, neutral499/500 hold999/1000 gap100/101 watchdog449/450, STOP/health/reboot/session/clock/queue\n";
}
static uint32_t rng=uint32_t(seed);
static uint32_t next(){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
static void c2(){
    context="C2 deterministic adversarial episodes";const auto before=events;std::array<unsigned long,12> categories{};std::array<unsigned long,6> mode_before=modes;
    for(episode=0;episode<1000;++episode){Driver d((episode%3==0)?0xffffff00u:next()%100000u);d.arm();
        Ax a={{int16_t(int(next()%2001)-1000),int16_t(-1-int(next()%1000)),int16_t(int(next()%2001)-1000),int16_t(int(next()%2001)-1000)}};
        d.send(Mode::ACTIVE,50,a,uint16_t(next()&55));
        for(int j=0;j<12;++j){kind=next()%12;++categories[kind];gp::Wire w{};encode(d.seq+1,w,a);auto old=d.k.state();
            switch(kind){
            case 0:d.send(Mode::ACTIVE,1+next()%50,a);break;
            case 1:w[2]=2;d.bad(w,Mode::ACTIVE);break;
            case 2:d.bad(w,Mode::ACTIVE,1,other);break;
            case 3:encode(d.seq,w,a);d.bad(w,Mode::ACTIVE);break;
            case 4:encode(d.seq-1,w,a);d.bad(w,Mode::ACTIVE);break;
            case 5:encode(d.seq+1,w,a,0,sid+1);d.bad(w,Mode::ACTIVE);break;
            case 6:d.bad(w,Mode::ACTIVE,1,peer,28,d.epoch+1);break;
            case 7:d.send(Mode::ARMED_IDLE,50,steer);d.send(Mode::ACTIVE,50,a);break;
            case 8:encode(d.seq,w,zero,8);d.bad(w,Mode::FAILSAFE_STOP);CHECK(d.k.state().generation!=old.generation);d.recover();d.arm();d.send(Mode::ACTIVE,50,a);break;
            case 9:d.tick(450-old.age_ms,Mode::FAILSAFE_STOP);d.send(Mode::FAILSAFE_STOP,50,a);d.recover();d.arm();d.send(Mode::ACTIVE,50,a);break;
            case 10:d.h.power_valid=false;d.tick(1,Mode::FAULT_LATCHED);d.h=healthy();d.send(Mode::FAULT_LATCHED);CHECK(d.k.clear_fault(d.t,d.h));d.observe(d.k.state(),Mode::DISARMED);d.arm();d.send(Mode::ACTIVE,50,a);break;
            case 11:d.observe(d.k.batch(d.t,d.h,nullptr,0,true),Mode::FAULT_LATCHED);d.k.reboot(d.t);d.observe(d.k.state(),Mode::BOOTING);++d.epoch;CHECK(d.k.provision(d.epoch,d.session,peer,d.t,d.h));d.observe(d.k.state(),Mode::DISARMED);d.seq=0;d.arm();d.send(Mode::ACTIVE,50,a);break;
            }
        }
    }
    unsigned long total=0;for(auto n:categories)total+=n;CHECK(total==12000);CHECK(events-before>=10000);std::cout<<"C2 PASS seed="<<seed<<" episodes=1000 injections=12000 injected_categories=";for(auto n:categories){CHECK(n>0);std::cout<<n<<",";}std::cout<<" events="<<events-before<<" modes=";for(unsigned i=0;i<6;++i){CHECK(modes[i]>mode_before[i]);std::cout<<modes[i]-mode_before[i]<<",";}std::cout<<"\n";
}
int main(){c0();c1();c2();std::cout<<"ALL PASS checks="<<checks<<" state_observations="<<events<<" modes=";for(auto n:modes)std::cout<<n<<",";std::cout<<"\n";}
