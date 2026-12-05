// Appended only to the immutable Harness prefix, never runs historical main().
static void print_state(const fc::FC_STATE_V1& s){
    std::cout<<unsigned(s.mode)<<','<<unsigned(s.reason)<<','<<s.session<<','<<s.generation<<','<<s.last_seq<<','<<s.age_ms<<','<<s.requested_throttle<<','<<s.requested_steer<<','<<s.effective_throttle<<','<<s.effective_steer<<','<<s.virtual_enable<<'\n';
}
#ifdef OBS_R1_CANDIDATE
struct ClockFixture {uint32_t us=0,ms=0,gap=10001;unsigned calls=0,trigger=0,transitions=0;
    static uint32_t micro(void* p){auto& c=*static_cast<ClockFixture*>(p);++c.calls;c.us+=c.calls==c.trigger?c.gap:1;return c.us;}
    static uint32_t milli(void* p){return static_cast<ClockFixture*>(p)->ms;}
    static void observe(void* p,const fc::FC_STATE_V1&,const fc::FC_STATE_V1& after,uint32_t,uint32_t){auto& c=*static_cast<ClockFixture*>(p);++c.transitions;if(after.mode==Mode::FAULT_LATCHED)C(!after.virtual_enable&&!after.effective_throttle&&!after.effective_steer);}
    void attach(Rx& r,uint32_t t){ms=t;C(r.start_service_clock(micro,this));C(r.set_service_observer(observe,milli,this));r.step(t,nullptr,0);}
};
static void conservation(const AuthDiagnostics& a){uint64_t sum=0;for(auto row:a.counts)for(auto v:row)sum+=v;C(sum==a.auth_valid&&a.examined==a.auth_valid+a.open_failed&&!a.saturated);}
static void terminal(Harness& h,ClockFixture& c){const auto s=h.receiver.state();const auto& a=h.receiver.service_clock();C(a.terminal&&a.over==1&&a.max_us==10001&&a.calls==c.calls&&s.mode==Mode::FAULT_LATCHED&&!s.virtual_enable&&!s.effective_throttle&&!s.effective_steer);uint64_t sum=0;for(auto n:a.by_kind)sum+=n;C(sum==a.calls&&c.transitions>=1);Wire w{};C(!h.receiver.telemetry(h.t,w));C(!h.receiver.end(h.t));C(!h.receiver.begin(h.t,true));}
#endif
static void parity(){
    {Harness h;
#ifdef OBS_R1_CANDIDATE
    ClockFixture clock;clock.attach(h.receiver,h.t);
#endif
    h.bind();h.active();print_state(h.receiver.state());auto old=h.receiver.state();auto bad=h.last_control;bad[95]^=1;C(!h.deliver(bad).count);auto wrong=h.q(h.last_control);wrong.source[0]^=1;C(!h.receiver.step(h.t,&wrong,1).count);C(h.receiver.state().last_seq==old.last_seq);Wire motion{},stop{};C(h.sender.control(h.t,sample(-900),motion));C(h.sender.control(h.t,sample(0,0,8),stop));Queued q[2]={h.q(motion),h.q(stop)};auto b=h.receiver.step(h.t,q,2);C(b.stop&&!b.count&&h.receiver.state().last_seq==old.last_seq);print_state(h.receiver.state());C(h.deliver(motion).count==0);C(h.deliver(stop).stop);print_state(h.receiver.state());h.state();
#ifdef OBS_R1_CANDIDATE
    conservation(h.receiver.diagnostics());C(h.receiver.diagnostics().counts[5][static_cast<size_t>(Decision::stop)]==2);C(h.receiver.diagnostics().counts[5][static_cast<size_t>(Decision::suppressed)]>=1);C(h.receiver.diagnostics().open_failed==2);
#endif
    h.receiver.end(h.t);h.sender.end();C(h.receiver.phase()==Phase::closed);print_state(h.receiver.state());C(!h.deliver(motion).count);Response response;C(!h.sender.receive(h.t,h.last_state.data(),96,rx,response));
#ifdef OBS_R1_CANDIDATE
    C(h.receiver.diagnostics().counts[5][static_cast<size_t>(Decision::closed)]==1);C(h.sender.diagnostics().counts[6][static_cast<size_t>(Decision::closed)]==1);conservation(h.receiver.diagnostics());conservation(h.sender.diagnostics());
#endif
    }
    {Harness h(0xffffff00u);h.bind();h.active();h.advance(449,false);C(h.receiver.state().mode==Mode::ACTIVE);h.advance(1,false);C(h.receiver.state().mode==Mode::FAILSAFE_STOP);print_state(h.receiver.state());}
    {Harness h;h.bind();h.active();h.receiver.fault(h.t);print_state(h.receiver.state());h.receiver.restore_mock(h.t);C(!h.receiver.clear(h.t));h.state();h.send(Mode::FAULT_LATCHED);C(h.receiver.clear(h.t));print_state(h.receiver.state());}
    {Harness a;a.bind();a.active();Harness b;b.a.nonce=91;b.b.nonce=121;b.bind();C(a.receiver.state().session==b.receiver.state().session);C(!b.deliver(a.last_control).count);Response r;C(!b.sender.receive(b.t,a.last_state.data(),96,rx,r));print_state(b.receiver.state());
#ifdef OBS_R1_CANDIDATE
    C(b.receiver.diagnostics().counts[5][static_cast<size_t>(Decision::nonce)]==1);C(b.sender.diagnostics().counts[6][static_cast<size_t>(Decision::nonce)]==1);
#endif
    }
    {Harness h;h.bind();h.active();h.receiver.step(h.t,nullptr,0,true);C(h.receiver.state().mode==Mode::FAULT_LATCHED);print_state(h.receiver.state());}
    {Harness h;h.bind();h.active();h.receiver.step(h.t+11,nullptr,0);C(h.receiver.state().mode==Mode::FAULT_LATCHED);print_state(h.receiver.state());}
    std::cout<<"PARITY_END\n";
}
#ifdef OBS_R1_CANDIDATE
static void deadlines(){
    for(uint32_t gap:{9999u,10000u,10001u}){Harness h;h.bind();h.active();ClockFixture c;c.attach(h.receiver,h.t);c.gap=gap;c.trigger=c.calls+1;bool ended=h.receiver.end(h.t);C(ended==(gap<=10000));if(ended)C(h.receiver.phase()==Phase::closed&&!h.receiver.state().session&&!h.receiver.state().virtual_enable);else terminal(h,c);}
    for(unsigned path=0;path<8;++path){Harness h;h.bind();h.active();ClockFixture c;c.attach(h.receiver,h.t);c.trigger=c.calls+((path==1||path==2||path==6)?2:1);Wire w{};
        switch(path){case 0:h.receiver.step(h.t,nullptr,0);break;
        case 1:C(h.sender.control(h.t,sample(-500),w));C(!h.deliver(w).count);break;
        case 2:C(h.sender.control(h.t,sample(0,0,8),w));C(!h.deliver(w).stop);break;
        case 3:C(!h.receiver.telemetry(h.t,w));break;
        case 4:C(!h.receiver.restore_mock(h.t));break;
        case 5:C(!h.receiver.clear(h.t));break;
        case 6:h.receiver.step(h.t,nullptr,0,true);break;
        case 7:C(!h.receiver.fault(h.t));break;}
        terminal(h,c);conservation(h.receiver.diagnostics());
    }
    {Harness h;C(h.receiver.begin(h.t,true));C(h.sender.begin(h.t,true,h.hello));auto b=h.deliver(h.hello);C(b.response.present);Response r;C(h.sender.receive(h.t,b.response.wire.data(),96,rx,r)&&r.present);ClockFixture c;c.attach(h.receiver,h.t);c.trigger=c.calls+2;C(!h.deliver(r.wire).response.present);C(!h.receiver.state().session);terminal(h,c);}
    {Harness h;h.bind();ClockFixture c;c.us=0xfffffff0u;c.attach(h.receiver,h.t);c.us=20;h.receiver.step(h.t,nullptr,0);C(!h.receiver.service_clock().terminal&&h.receiver.service_clock().max_us<=10000);c.us=10;h.receiver.step(h.t,nullptr,0);C(h.receiver.service_clock().terminal&&h.receiver.service_clock().reversals==1&&!h.receiver.state().virtual_enable);}
    std::cout<<"OBS_R1_ACTUAL_ADAPTER_DEADLINE_FIXTURES_PASS checks="<<checks<<'\n';
}
#endif
int main(){parity();
#ifdef OBS_R1_CANDIDATE
    deadlines();
#endif
}
