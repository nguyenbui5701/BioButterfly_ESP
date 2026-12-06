// Host-only actual Inbox -> codec/HMAC -> adapters -> frozen Supervisor.
#include "fc_session.h"
#include <cstdio>
#include <cstdlib>
#include <mutex>
using namespace fcl;
static unsigned checks=0;
#define C(x) do{++checks;if(!(x)){std::fprintf(stderr,"FAIL line=%d %s\n",__LINE__,#x);std::exit(1);}}while(false)
static const Mac tx={{2,1,2,3,4,5}},rx={{2,1,2,3,4,6}};
static Key key(){Key k{};for(unsigned i=0;i<32;++i)k[i]=uint8_t(i+1);return k;}
struct Ent {uint8_t n;explicit Ent(uint8_t v):n(v){}static bool fill(void* ptr,uint8_t* b,std::size_t len){auto& self=*static_cast<Ent*>(ptr);if(len==4){put(b,0x12345678,4);return true;}for(std::size_t i=0;i<len;++i)b[i]=uint8_t(self.n+i);++self.n;return true;}Entropy get(){return {fill,this};}};
static gp::Frame sample(int16_t ly=0,uint16_t bits=0){gp::Frame f{};f.kind=gp::Kind::input;f.axis_count=4;f.button_count=6;f.flags=3;f.axes[1]=ly;f.buttons=bits;return f;}
static uint64_t count(const AuthDiagnostics& a,Kind k,Decision d){return a.counts[unsigned(k)][unsigned(d)];}
struct Bench {
    Ent a,b;Tx t;Rx r;std::mutex lm,rm;Inbox<std::mutex> ti,ri;uint32_t ms=0,us=0;bool jump=false;unsigned skip=0;
    Wire control{},state{},hello{},challenge{},confirm{},ready{};
    Bench(uint8_t n=16,uint8_t m=64):a(n),b(m),t(tx,rx,key(),a.get()),r(tx,rx,key(),b.get()),ti(lm),ri(rm){C(r.start_service_clock(clock,this));tick();}
    static uint32_t clock(void* ptr){auto& h=*static_cast<Bench*>(ptr);if(h.jump&&!h.skip){h.us+=10001u;h.jump=false;}else{++h.us;if(h.jump)--h.skip;}return h.us;}
    template<class E> static void reconcile(Inbox<std::mutex>& box,E& ep){std::size_t pending=99;const auto d=box.ingress(pending);C(pending==0);C(d.accounted(ep.diagnostics(),pending));}
    void rq(const Wire& w,const Mac& source=tx,std::size_t len=96){C(ri.push(w.data(),len,source,[&]{return ms;}));}
    void tq(const Wire& w,const Mac& source=rx,std::size_t len=96){C(ti.push(w.data(),len,source,[&]{return ms;}));}
    BatchReport drain_r(){std::array<Queued,queue_max> q{};bool over=false;auto n=ri.drain(q,over);auto out=r.step(ms,q.data(),n,over);ri.publish(r.stamp());reconcile(ri,r);return out;}
    Response drain_t(){std::array<Queued,queue_max> q{};bool over=false;auto n=ti.drain(q,over);C(!over);Response res;for(std::size_t j=0;j<n;++j)t.receive(ms,q[j].ms,q[j].wire.data(),q[j].length,q[j].source,res);reconcile(ti,t);return res;}
    BatchReport recv_r(const Wire& w){rq(w);return drain_r();}
    void recv_t(const Wire& w){tq(w);C(!drain_t().present);}
    void tick(){C(!drain_r().count);t.tick(ms);}
    void refresh(){C(r.telemetry(ms,state));recv_t(state);State s;C(t.monitor(ms,s));}
    void advance(unsigned n){while(n){unsigned d=n>10?10:n;ms+=d;us+=d*1000-4;n-=d;tick();if(ms%50==0&&r.phase()==Phase::ready)refresh();}}
    void bind(){C(r.begin(ms,true));C(t.begin(ms,true,hello));auto x=recv_r(hello);C(x.response.present);challenge=x.response.wire;tq(challenge);auto y=drain_t();C(y.present);confirm=y.wire;x=recv_r(confirm);C(x.response.present);ready=x.response.wire;recv_t(ready);C(r.phase()==Phase::ready&&t.phase()==Phase::ready);refresh();}
    void send(gp::Frame f){C(t.control(ms,f,control));auto x=recv_r(control);C(x.count==1&&!x.stop);refresh();}
    void active(){send(sample());for(int i=0;i<10;++i){advance(50);send(sample());}for(int i=0;i<21;++i){advance(50);send(sample(0,1));}advance(50);send(sample());advance(50);send(sample(-600));C(r.state().mode==fc::Mode::ACTIVE&&r.state().virtual_enable);}
};
struct Observed {
    Rx& r;uint32_t& ms;unsigned calls=0,armed=0,active=0,ended=0;
    Observed(Rx& rr,uint32_t& mm):r(rr),ms(mm){}
    static uint32_t time(void* p){return static_cast<Observed*>(p)->ms;}
    static void transition(void* p,const fc::FC_STATE_V1&,const fc::FC_STATE_V1& after,uint32_t now,uint32_t safe){
        auto& o=*static_cast<Observed*>(p);auto real=o.r.state();auto view=o.r.snapshot();++o.calls;
        C(now==safe&&safe==o.ms);C(real.session==after.session&&real.generation==after.generation&&real.last_seq==after.last_seq&&real.mode==after.mode&&real.reason==after.reason);
        C(view.session==after.session&&view.last_seq==after.last_seq&&view.enable==after.virtual_enable&&view.effective_throttle==after.effective_throttle&&view.effective_steer==after.effective_steer);
        if(after.mode!=fc::Mode::ACTIVE)C(!view.enable&&!view.effective_throttle&&!view.effective_steer);
        if(after.reason==fc::Reason::armed)++o.armed;
        if(after.mode==fc::Mode::ACTIVE)++o.active;
        if(!after.session&&after.reason==fc::Reason::invalidated)++o.ended;
    }
};
static Wire altered(const Wire& w,Role role,Decision change){const Mac& s=role==Role::TX?tx:rx;const Mac& d=role==Role::TX?rx:tx;Packet p;C(open(w.data(),w.size(),role,s,s,d,key(),p));Key k=key();if(change==Decision::nonce)p.tx[0]^=0x80;else if(change==Decision::session){const unsigned off=role==Role::TX?4:0;put(p.body.data()+off,0x12345679,4);}else if(change==Decision::generation){C(p.generation>1);--p.generation;}else if(change==Decision::kernel)k[0]^=0x80;else C(false);Wire x{};C(seal(p,role,s,d,k,x));return x;}
int main(){
    {Bench h;h.bind();h.active();auto& a=h.r.diagnostics();auto& b=h.t.diagnostics();const auto old=h.r.state();Wire w=h.control,stop{},move{};
     auto failed=a.open_failed;auto bad=w;bad[95]^=1;h.rq(bad);h.rq(w,rx);h.rq(w,tx,95);h.rq(altered(w,Role::TX,Decision::kernel));C(!h.drain_r().count);C(a.open_failed==failed+4&&h.r.state().last_seq==old.last_seq);
     h.rq(w);C(!h.drain_r().count);C(count(a,Kind::CONTROL,Decision::duplicate)==1);
     C(h.t.control(h.ms,sample(-700),move));auto stamp=h.r.stamp();auto bad_stamp=stamp;++bad_stamp.epoch;h.ri.publish(bad_stamp);h.rq(move);C(!h.drain_r().count&&count(a,Kind::CONTROL,Decision::epoch)==1);C(h.t.control(h.ms,sample(0,8),stop));h.rq(altered(stop,Role::TX,Decision::nonce));h.rq(altered(stop,Role::TX,Decision::session));C(!h.drain_r().stop);C(count(a,Kind::CONTROL,Decision::nonce)==1&&count(a,Kind::CONTROL,Decision::session)==1&&h.r.state().virtual_enable);
     h.rq(move);h.rq(stop);h.rq(w);auto report=h.drain_r();C(report.stop&&!report.count&&report.stop_wire==stop);C(count(a,Kind::CONTROL,Decision::stop)==1&&count(a,Kind::CONTROL,Decision::suppressed)==1&&a.unexamined==1);C(h.r.state().last_seq==old.last_seq&&!h.r.state().virtual_enable);
     C(h.recv_r(stop).stop);C(count(a,Kind::CONTROL,Decision::stop)==2);C(!h.recv_r(move).count);C(count(a,Kind::CONTROL,Decision::generation)==1);h.refresh();
     auto prior=b.open_failed;auto wrong=h.state;wrong[95]^=1;h.tq(wrong);h.tq(h.state,tx);h.tq(h.state,rx,95);h.tq(altered(h.state,Role::RX,Decision::kernel));C(!h.drain_t().present);C(b.open_failed==prior+4);
     h.recv_t(h.state);C(count(b,Kind::STATE,Decision::duplicate)==1);Packet lower;C(open(h.state.data(),96,Role::RX,rx,rx,tx,key(),lower));C(lower.generation>1);--lower.generation;++lower.seq;Wire lower_wire{};C(seal(lower,Role::RX,rx,tx,key(),lower_wire));h.recv_t(lower_wire);C(count(b,Kind::STATE,Decision::generation)==1);h.recv_t(altered(h.state,Role::RX,Decision::nonce));h.recv_t(altered(h.state,Role::RX,Decision::session));C(count(b,Kind::STATE,Decision::nonce)==1&&count(b,Kind::STATE,Decision::session)==1);
     C(h.r.end(h.ms));h.ri.publish(h.r.stamp());h.t.end();auto u=a.unexamined;h.rq(w);h.rq(stop);C(!h.drain_r().response.present);C(count(a,Kind::CONTROL,Decision::closed)==1&&a.unexamined==u+1);h.recv_t(h.state);C(count(b,Kind::STATE,Decision::closed)==1);C(!h.r.state().session&&!h.r.state().virtual_enable);
     std::puts("D01_D02_D04_LINKED_COUNTERS_PASS");}
    {Bench a;a.bind();a.active();Bench b(91,121);b.bind();C(a.r.state().session==b.r.state().session);C(!b.recv_r(a.control).count);b.recv_t(a.state);C(count(b.r.diagnostics(),Kind::CONTROL,Decision::nonce)==1&&count(b.t.diagnostics(),Kind::STATE,Decision::nonce)==1);C(!b.r.state().virtual_enable);
     C(b.t.control(b.ms,sample(),b.control));auto w=b.control;C(b.recv_r(w).count==1);b.refresh();C(b.t.control(b.ms,sample(),b.control));C(b.recv_r(b.control).count==1);C(!b.recv_r(w).count);C(count(b.r.diagnostics(),Kind::CONTROL,Decision::reverse)==1);
     std::puts("D03_LINKED_REPLAY_PASS");}
    {Bench old;old.bind();old.active();Bench fresh(91,121);C(fresh.r.begin(fresh.ms,true));C(fresh.t.begin(fresh.ms,true,fresh.hello));auto rep=fresh.recv_r(fresh.hello);C(rep.response.present&&fresh.r.phase()==Phase::confirm);fresh.rq(old.control);C(!fresh.drain_r().response.present);C(count(fresh.r.diagnostics(),Kind::CONTROL,Decision::nonce)==1&&!fresh.r.state().session&&!fresh.r.state().virtual_enable);std::puts("D04_LINKED_PRE_READY_PASS");}
    {Bench h;h.bind();h.active();auto old=h.r.state().last_seq;Wire move{};C(h.t.control(h.ms,sample(-900),move));h.rq(move);h.jump=true;auto rep=h.drain_r();C(!rep.count&&!rep.stop&&!rep.response.present&&h.r.service_clock().terminal);C(h.r.state().mode==fc::Mode::FAULT_LATCHED&&!h.r.state().virtual_enable&&h.r.state().last_seq==old);auto u=h.r.diagnostics().unexamined;h.rq(move);C(!h.drain_r().count&&h.r.diagnostics().unexamined==u+1);C(!h.r.end(h.ms));std::puts("D06_LINKED_TERMINAL_PASS");}
    {Bench h;h.bind();h.active();auto n=h.r.diagnostics().unexamined;for(unsigned j=0;j<queue_max;++j)h.rq(h.control);C(!h.ri.push(h.control.data(),96,tx,[&]{return h.ms;}));auto rep=h.drain_r();C(!rep.count&&!rep.stop&&h.r.diagnostics().unexamined==n+queue_max);C(h.r.state().mode==fc::Mode::FAULT_LATCHED&&!h.r.state().virtual_enable);std::size_t pending=0;C(h.ri.ingress(pending).dropped==1);std::puts("D07_LINKED_OVERFLOW_PASS");}
    {Bench h;const auto boot=h.r.state();C(boot.mode==fc::Mode::BOOTING&&!boot.session&&!boot.generation&&!boot.virtual_enable);Observed o(h.r,h.ms);C(h.r.set_service_observer(Observed::transition,Observed::time,&o));
     C(h.t.begin(h.ms,true,h.hello));h.rq(h.hello);++h.ms;h.us+=996;C(h.r.begin(h.ms,true));C(!h.drain_r().response.present);C(count(h.r.diagnostics(),Kind::HELLO,Decision::window)==1);
     auto x=h.recv_r(h.hello);C(x.response.present&&h.r.phase()==Phase::confirm);C(!h.r.state().session&&!h.r.snapshot().enable);h.tq(x.response.wire);auto y=h.drain_t();C(y.present);x=h.recv_r(y.wire);C(x.response.present);h.recv_t(x.response.wire);C(h.r.phase()==Phase::ready&&!h.r.snapshot().enable);h.refresh();h.active();C(o.armed==1&&o.active>=1);C(h.r.end(h.ms)&&o.ended==1&&o.calls>=4);C(!h.r.snapshot().session&&!h.r.snapshot().enable);std::puts("D05_LINKED_ACTUAL_OBSERVER_PASS");}
    {Bench h;h.bind();h.active();auto old=h.r.state().last_seq;Wire first{},second{};C(h.t.control(h.ms,sample(-800),first));C(h.t.control(h.ms,sample(-900),second));h.rq(first);h.rq(second);auto& a=h.r.diagnostics();auto n=count(a,Kind::CONTROL,Decision::suppressed);auto valid=a.auth_valid;h.jump=true;h.skip=1;auto rep=h.drain_r();C(!rep.count&&!rep.stop&&a.auth_valid==valid+2&&count(a,Kind::CONTROL,Decision::suppressed)==n+2);C(h.r.service_clock().terminal&&h.r.state().last_seq==old&&!h.r.state().virtual_enable);std::puts("D06_LINKED_AUTHENTICATED_SUPPRESSION_PASS");}
    std::printf("OBS_R61_ACTUAL_LINKED_PASS checks=%u\n",checks);
}
