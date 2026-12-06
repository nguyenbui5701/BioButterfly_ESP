#include "fc_session.h"
#include <atomic>
#include <cstdlib>
#include <iostream>
#include <mutex>
#include <thread>
using namespace fcl;
using fc::Mode;
static unsigned checks=0;
#define C(x) do{++checks;if(!(x)){std::cerr<<"FAIL line="<<__LINE__<<" "<<#x<<"\n";std::exit(1);}}while(false)
const Mac tx={{2,1,2,3,4,5}},rx={{2,1,2,3,4,6}};
Key fixture_key(){Key k{};for(unsigned i=0;i<32;++i)k[i]=uint8_t(i+1);return k;}
struct Fake {uint8_t nonce;uint32_t sid;bool fail;Fake(uint8_t n,uint32_t s,bool f):nonce(n),sid(s),fail(f){}static bool fill(void* v,uint8_t* b,std::size_t n){auto& f=*static_cast<Fake*>(v);if(f.fail)return false;if(n==4){put(b,f.sid,4);return true;}for(std::size_t i=0;i<n;++i)b[i]=uint8_t(f.nonce+i);++f.nonce;return true;}Entropy get(){return {fill,this};}};
gp::Frame sample(int16_t ly=0,int16_t rx_axis=0,uint16_t buttons=0){gp::Frame f{};f.kind=gp::Kind::input;f.axis_count=4;f.button_count=6;f.flags=3;f.axes[1]=ly;f.axes[2]=rx_axis;f.buttons=buttons;return f;}
struct Harness {
    Fake a{16,0x12345678,false},b{64,0x12345678,false};Tx sender{tx,rx,fixture_key(),a.get()};Rx receiver{tx,rx,fixture_key(),b.get()};uint32_t t=0;Wire hello{},challenge{},confirm{},ready{},last_state{},last_control{};
    explicit Harness(uint32_t start=0):t(start){receiver.step(t,nullptr,0);}
    Queued q(const Wire& w){Queued e;e.wire=w;e.length=96;e.source=tx;e.ms=t;e.stamp=receiver.stamp();return e;}
    BatchReport deliver(const Wire& w){auto e=q(w);return receiver.step(t,&e,1);}
    void state(){C(receiver.telemetry(t,last_state));Response out;C(sender.receive(t,last_state.data(),96,rx,out));C(!out.present);}
    void bind(){C(!receiver.begin(t,false));C(receiver.begin(t,true));C(!sender.begin(t,false,hello));C(sender.begin(t,true,hello));auto c=deliver(hello);C(c.response.present);challenge=c.response.wire;Response out;C(sender.receive(t,challenge.data(),96,rx,out)&&out.present);confirm=out.wire;c=deliver(confirm);C(c.response.present);ready=c.response.wire;C(sender.receive(t,ready.data(),96,rx,out)&&!out.present);C(receiver.state().mode==Mode::DISARMED&&!receiver.state().virtual_enable);C(!sender.control(t,sample(-500),last_control));state();}
    void advance(uint32_t ms,bool states=true){for(uint32_t x=0;x<ms;){uint32_t d=std::min(10u,ms-x);x+=d;t+=d;receiver.step(t,nullptr,0);sender.tick(t);if(states&&x%50==0&&receiver.phase()==Phase::ready)state();}}
    void send(Mode expected,gp::Frame f=sample(),uint32_t dt=50){advance(dt);C(sender.control(t,f,last_control));auto report=deliver(last_control);C(receiver.state().mode==expected);if(f.buttons&8){C(report.stop&&report.count==0&&!receiver.state().virtual_enable);}else{C(report.count==1);C(report.accepted[0].seq==receiver.state().last_seq);C(report.accepted[0].frame.buttons==f.buttons);C(report.accepted[0].frame.axes[1]==f.axes[1]);C(report.accepted[0].wire==last_control);}state();}
    void arm(){send(Mode::DISARMED,sample(),0);for(int j=0;j<10;++j)send(Mode::DISARMED);for(int j=0;j<21;++j)send(Mode::DISARMED,sample(0,0,1));send(Mode::ARMED_IDLE);}
    void active(){arm();send(Mode::ACTIVE,sample(-650,-500));C(receiver.state().virtual_enable&&receiver.state().effective_throttle==650&&receiver.state().effective_steer==500);}
};
int main(){
    {Harness old;old.bind();old.active();Harness fresh;fresh.a.nonce=93;fresh.b.nonce=127;fresh.bind();C(fresh.receiver.state().session==old.receiver.state().session);auto seq=fresh.receiver.state().last_seq;C(fresh.deliver(old.last_control).count==0&&fresh.receiver.state().last_seq==seq);Response r;C(!fresh.sender.receive(fresh.t,old.last_state.data(),96,rx,r));C(!fresh.sender.receive(fresh.t,old.ready.data(),96,rx,r));}
    {Harness h;h.bind();h.active();Wire late{};C(h.sender.control(h.t,sample(-999),late));auto seq=h.receiver.state().last_seq;auto gen=h.receiver.state().generation;h.advance(450);C(h.receiver.state().mode==Mode::FAILSAFE_STOP&&h.receiver.state().generation!=gen);C(h.deliver(late).count==0&&h.receiver.state().last_seq==seq);auto q=h.q(late);q.stamp.generation=gen;C(h.receiver.step(h.t,&q,1).count==0&&!h.receiver.state().virtual_enable);}
    {Harness h;h.bind();h.active();Wire late{};C(h.sender.control(h.t,sample(-999),late));auto old=h.receiver.stamp();h.receiver.fault(h.t);h.state();C(h.deliver(late).count==0);Wire fresh{};h.receiver.restore_mock(h.t);h.state();C(h.sender.control(h.t,sample(),fresh));auto q=h.q(fresh);q.stamp=old;C(h.receiver.step(h.t,&q,1).count==0);C(h.receiver.state().mode==Mode::FAULT_LATCHED&&!h.receiver.state().virtual_enable);}
    {Harness h;h.bind();h.active();Wire stop{};C(h.sender.control(h.t,sample(0,0,8),stop));auto old=h.receiver.state();auto bad=stop;bad[95]^=1;C(!h.deliver(bad).stop);C(h.receiver.state().last_seq==old.last_seq&&h.receiver.state().mode==Mode::ACTIVE);Packet p;C(open(stop.data(),96,Role::TX,tx,tx,rx,fixture_key(),p));put(p.body.data()+4,old.session+1,4);C(seal(p,Role::TX,tx,rx,fixture_key(),bad));C(!h.deliver(bad).stop);C(h.receiver.state().last_seq==old.last_seq&&h.receiver.state().mode==Mode::ACTIVE);C(h.deliver(stop).stop);}
    {Harness h;h.bind();h.active();Packet p;C(open(h.last_state.data(),96,Role::RX,rx,rx,tx,fixture_key(),p));++p.seq;auto g=p.generation;State s;C(state_body(p,s));s.session++;C(set_state(p,s));Wire bad{};C(seal(p,Role::RX,rx,tx,fixture_key(),bad));Response r;C(!h.sender.receive(h.t,bad.data(),96,rx,r));s.session--;C(set_state(p,s));p.generation=g-1;C(seal(p,Role::RX,rx,tx,fixture_key(),bad));C(!h.sender.receive(h.t,bad.data(),96,rx,r));h.receiver.step(h.t-1,nullptr,0);C(h.receiver.state().mode==Mode::FAULT_LATCHED&&!h.receiver.state().virtual_enable);}
    std::cout<<"EXTRA DELTA PASS assertions="<<checks<<"\n";return 0;
}
