#include "fc_session.h"
#include "fcf_output.h"
#include "obs_logger.h"
#include "obs_trace.h"
#include "obs_capture.h"
#include <cassert>
#include <cstdio>
#include <vector>
using namespace fcl;
using fc::Mode;
const Mac tx={{2,1,2,3,4,5}},rx={{2,1,2,3,4,6}};
Key key(){Key k{};for(unsigned i=0;i<32;++i)k[i]=uint8_t(i+1);return k;}
struct Ent {uint32_t n;bool fail=false;explicit Ent(uint32_t v):n(v){}static bool fill(void* p,uint8_t* b,std::size_t size){auto& e=*static_cast<Ent*>(p);if(e.fail)return false;++e.n;for(std::size_t i=0;i<size;++i)b[i]=uint8_t((e.n>>(8*(i%4)))+(i*7));return true;}Entropy get(){return {fill,this};}};
gp::Frame sample(int16_t ly=0,int16_t steer=0,uint16_t buttons=0){gp::Frame f{};f.kind=gp::Kind::input;f.axis_count=4;f.button_count=6;f.flags=3;f.axes[1]=ly;f.axes[2]=steer;f.buttons=buttons;return f;}
struct Bench {
    Ent a{100},b{2000};Tx sender{tx,rx,key(),a.get()};Rx receiver{tx,rx,key(),b.get()};uint32_t t=0;Wire hello{},last{},state_wire{};std::vector<Mode> transitions;
    static uint32_t ms(void* p){return static_cast<Bench*>(p)->t;}
    static void observe(void* p,const fc::FC_STATE_V1&,const fc::FC_STATE_V1& after,uint32_t,uint32_t){static_cast<Bench*>(p)->transitions.push_back(after.mode);}
    Bench(){sender.operational(true);receiver.operational(true);assert(receiver.set_service_observer(observe,ms,this));receiver.step(t,nullptr,0);}
    Queued q(const Wire& w){Queued e;e.wire=w;e.length=w.size();e.source=tx;e.ms=t;e.stamp=receiver.stamp();return e;}
    BatchReport deliver(const Wire& w){auto e=q(w);return receiver.step(t,&e,1);}
    void state(){Response r;assert(receiver.telemetry(t,state_wire));assert(sender.receive(t,state_wire.data(),state_wire.size(),rx,r)&&!r.present);}
    void advance(uint32_t ms,bool states=false){for(uint32_t i=0;i<ms;){auto d=std::min(10u,ms-i);i+=d;t+=d;receiver.step(t,nullptr,0);sender.tick(t);if(states&&i%50==0&&receiver.phase()==Phase::ready)state();}}
    void bind(bool lose_ready=false){assert(receiver.begin(t,true));assert(sender.begin(t,true,hello));auto b=deliver(hello);assert(b.response.present);Response r;assert(sender.receive(t,b.response.wire.data(),96,rx,r)&&r.present);b=deliver(r.wire);assert(b.response.present);if(lose_ready)return;assert(sender.receive(t,b.response.wire.data(),96,rx,r)&&!r.present);assert(receiver.state().mode==Mode::DISARMED&&!receiver.state().virtual_enable);state();}
    void control(gp::Frame f=sample(),uint32_t dt=50){advance(dt,true);assert(sender.control(t,f,last));auto report=deliver(last);if(f.buttons&8){assert(report.stop&&!receiver.state().virtual_enable);}else assert(report.count==1);state();}
    void active(){control(sample(),0);for(unsigned j=0;j<10;++j)control();for(unsigned j=0;j<21;++j)control(sample(0,0,1));control();assert(receiver.state().mode==Mode::ARMED_IDLE);control(sample(-650,-500));assert(receiver.state().mode==Mode::ACTIVE&&receiver.state().effective_throttle==650&&receiver.state().effective_steer==500);}
};
int main(){
    {Bench h;assert(h.receiver.begin(0,true));h.advance(admission_ms);assert(h.receiver.phase()==Phase::closed&&!h.receiver.history_exhausted());h.bind();h.active();auto old=h.last;const auto sid=h.receiver.state().session;h.advance(449);assert(h.receiver.state().virtual_enable);h.advance(1);assert(h.receiver.phase()==Phase::closed&&h.sender.phase()==Phase::closed&&!h.receiver.state().virtual_enable);bool stale=false;for(auto m:h.transitions)if(m==Mode::FAILSAFE_STOP)stale=true;assert(stale);assert(h.deliver(old).count==0);h.bind();assert(h.receiver.state().session!=sid);Wire w{};assert(!h.sender.control(h.t,sample(0,0,1),w));assert(!h.sender.control(h.t,sample(-500),w));h.active();auto g=h.receiver.state().generation;h.control(sample(-500,0,8));assert(h.receiver.state().mode==Mode::FAILSAFE_STOP&&h.receiver.state().generation!=g&&!h.receiver.state().virtual_enable);}
    {Bench h;h.bind(true);h.advance(handshake_ms);assert(h.sender.phase()==Phase::closed&&h.receiver.phase()==Phase::closed);h.bind();assert(h.receiver.state().mode==Mode::DISARMED);}
    {Bench h;h.bind();h.active();h.receiver.fault(h.t);h.advance(500);assert(h.receiver.state().mode==Mode::FAULT_LATCHED&&!h.receiver.state().virtual_enable&&!h.receiver.begin(h.t,true));assert(!h.receiver.clear(h.t));}
    {Bench h;h.a.fail=true;Wire w{};assert(!h.sender.begin(h.t,true,w));h.a.fail=false;h.b.fail=true;assert(h.receiver.begin(h.t,true));assert(h.sender.begin(h.t,true,w));assert(!h.deliver(w).response.present);assert(h.receiver.state().mode==Mode::FAULT_LATCHED);}
    {Bench h;std::vector<Wire> nonces;for(unsigned j=0;j<history_max;++j){Wire w{};assert(h.sender.begin(h.t,true,w));for(auto& v:nonces)assert(v!=w);nonces.push_back(w);h.sender.end();}Wire w{};assert(h.sender.history_exhausted()&&!h.sender.begin(h.t,true,w));}
    {Bench h;for(unsigned j=0;j<history_max;++j){h.bind();h.sender.end();assert(h.receiver.end(h.t));}assert(h.sender.history_exhausted()&&h.receiver.history_exhausted()&&!h.receiver.begin(h.t,true));}
    {SendGate g;assert(g.start(0)&&g.delivery_lost()&&!g.busy&&!g.fault);assert(g.start(10)&&!g.complete(false)&&g.fault);SendGate x;assert(!x.delivery_lost()&&x.fault);SendGate y;assert(y.start(0)&&!y.tick(500)&&!y.delivery_lost());}
    {LogQueue l;l.strict=false;l.enabled=false;for(unsigned j=0;j<100000;++j)assert(l.add("row %u\n",j));assert(!l.fault&&!l.count&&!l.lost&&l.observer_dropped==100000);l.enabled=true;for(unsigned j=0;j<1000;++j)assert(l.add("row\n"));assert(!l.fault&&l.count==l.capacity&&!l.lost);LogQueue strict;for(unsigned j=0;j<strict.capacity;++j)assert(strict.add("row\n"));assert(!strict.add("overflow\n")&&strict.fault);Trace tr(strict,"RX");for(unsigned j=0;j<20000;++j)tr.add(j,1,j,'R');assert(!tr.size&&!tr.overflow);tr.start();Wire w{};for(unsigned j=0;j<Trace::capacity;++j)tr.add(j,1,j,'R',&w);tr.add(999,1,999,'R',&w);assert(tr.overflow);}
    {AuthDiagnostics d;d.witness_enabled=false;uint8_t prefix[80]{};for(unsigned j=0;j<100000;++j)d.authenticated(5,Decision::nonce,prefix,j,j,3);assert(d.auth_valid==100000&&d.examined==100000&&d.counts[5][unsigned(Decision::nonce)]==100000&&!d.drop&&!d.pending());}
    {State st{};st.session=1;st.last_seq=7;st.age=10;st.mode=3;st.flags=7;st.enable=1;st.requested_throttle=st.effective_throttle=500;auto f=sample(-500);f.session=1;f.seq=7;auto o=fcf::output(1,2,10,Phase::ready,st,3,f,3,true,false,false,true);assert(o.input_valid&&o.state.effective_throttle==500);assert(!fcf::output(1,3,20,Phase::ready,st,4,f,3,true,false,false,true).input_valid);st.age=450;st.mode=4;st.enable=0;st.effective_throttle=0;assert(!fcf::output(1,4,30,Phase::ready,st,3,f,3,true,false,false,true).input_valid);}
    std::puts("FCF lifecycle focused host cases PASS");
}
