#include "fc_session.h"
#include "fcf_output.h"
#include "obs_logger.h"
#include "obs_trace.h"
#include "obs_capture.h"
#include <cassert>
#include <algorithm>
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
    // Hold B4 for five seconds, release with sticks deflected, then recover
    // and explicitly ARM again. No new session and no enabled output until B1.
    {Bench h;h.bind();h.active();auto sid=h.receiver.state().session;auto normal=h.receiver.state().last_seq;
        for(unsigned j=0;j<100;++j){h.control(sample(-650,-500,8));assert(h.receiver.phase()==Phase::ready&&h.receiver.state().session==sid&&h.receiver.state().mode==Mode::FAILSAFE_STOP&&!h.receiver.state().virtual_enable&&h.receiver.state().last_seq==normal);}
        assert(h.receiver.state().age_ms>=5000);
        for(unsigned j=0;j<30;++j){h.control(sample(-600,-300));assert(h.receiver.state().session==sid&&h.receiver.state().mode==Mode::FAILSAFE_STOP&&!h.receiver.state().virtual_enable);}
        for(unsigned j=0;j<12;++j){h.control();assert(h.receiver.state().session==sid&&!h.receiver.state().virtual_enable);}
        assert(h.receiver.state().mode==Mode::DISARMED);
        h.control(sample(-600));assert(!h.receiver.state().virtual_enable);
        h.active();assert(h.receiver.state().session==sid);
        for(unsigned round=0;round<40;++round){
            for(unsigned j=0;j<12;++j)h.control(sample(0,0,8));
            for(unsigned j=0;j<12;++j)h.control();
            assert(h.receiver.state().session==sid&&h.receiver.state().mode==Mode::DISARMED&&!h.receiver.state().virtual_enable);
            h.active();
        }
        assert(!h.sender.history_exhausted()&&!h.receiver.history_exhausted());
    }
    // A genuine loss while STOP is held must close the safe binding at 450ms.
    {Bench h;h.bind();h.active();for(unsigned j=0;j<20;++j)h.control(sample(0,0,8));
        h.advance(449);assert(h.receiver.phase()==Phase::ready&&!h.receiver.state().virtual_enable);
        h.advance(1);assert(h.receiver.phase()==Phase::closed&&!h.receiver.state().virtual_enable);
    }
    // Replayed old-generation STOP continues to stop but cannot renew retention.
    {Bench h;h.bind();h.active();h.control(sample(0,0,8));const auto old=h.last;
        for(unsigned j=0;j<8;++j){h.advance(50,true);assert(h.receiver.phase()==Phase::ready);assert(h.deliver(old).stop);h.state();assert(!h.receiver.state().virtual_enable);}
        h.advance(50,true);assert(h.receiver.phase()==Phase::closed);
        h.advance(450);assert(h.sender.phase()==Phase::closed);h.bind();assert(!h.deliver(old).stop&&!h.receiver.state().virtual_enable);
    }
    // First-CONTROL admission timeout and true active watchdog are unchanged.
    {Bench h;h.bind();for(unsigned j=0;j<39;++j)h.control(sample(0,0,8));
        h.advance(50,true);assert(h.receiver.phase()==Phase::closed&&!h.receiver.state().virtual_enable);}
    {Bench h;h.bind();h.active();h.advance(449);assert(h.receiver.state().virtual_enable);h.advance(1);assert(h.receiver.phase()==Phase::closed&&!h.receiver.state().virtual_enable);}
    // Fault latch must never be retained as STOP or cleared automatically.
    {Bench h;h.bind();h.active();h.control(sample(0,0,8));h.receiver.fault(h.t);h.advance(600);assert(h.receiver.state().mode==Mode::FAULT_LATCHED&&!h.receiver.state().virtual_enable&&!h.receiver.begin(h.t,true));}
    std::puts("FCF R1 linked STOP/recovery cases PASS");return 0;
}
