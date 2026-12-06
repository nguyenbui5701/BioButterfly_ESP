#include "fc_session.h"
#include <algorithm>
#include <cstring>
namespace fcl {
namespace {
constexpr uint32_t half=0x80000000u;
bool elapsed(uint32_t now,uint32_t then,uint32_t limit){return uint32_t(now-then)>=limit;}
bool nonzero(const Nonce& n){return std::any_of(n.begin(),n.end(),[](uint8_t b){return b!=0;});}
template<class T,std::size_t N> bool seen(const std::array<T,N>& a,std::size_t count,const T& v){return std::find(a.begin(),a.begin()+count,v)!=a.begin()+count;}
bool draw(Entropy e,Nonce& n){return e.fill&&e.fill(e.ctx,n.data(),n.size())&&nonzero(n);}
uint32_t session_of(const Packet& p){return uint32_t(get(p.body.data()+(p.kind==Kind::CONTROL?4:0),4));}
Packet make(Kind kind,const Nonce& tn,const Nonce& rn,uint32_t sid,uint64_t gen=0){Packet p;p.kind=kind;p.tx=tn;if(kind!=Kind::HELLO){p.rx=rn;put(p.body.data(),sid,4);p.generation=gen;}return p;}
bool neutral(const gp::Frame& f){return !f.buttons&&std::all_of(f.axes,f.axes+4,[](int16_t a){return a==0;});}
uint8_t mode(fc::Mode m){switch(m){case fc::Mode::BOOTING:return 0;case fc::Mode::DISARMED:return 1;case fc::Mode::ARMED_IDLE:return 2;case fc::Mode::ACTIVE:return 3;case fc::Mode::FAILSAFE_STOP:return 4;case fc::Mode::FAULT_LATCHED:return 5;}return 255;}
uint8_t reason(fc::Reason r){switch(r){case fc::Reason::boot:return 0;case fc::Reason::provisioned:return 1;case fc::Reason::invalidated:return 2;case fc::Reason::waiting:return 3;case fc::Reason::armed:return 4;case fc::Reason::control:return 5;case fc::Reason::stop:return 6;case fc::Reason::timeout:return 7;case fc::Reason::health:return 8;case fc::Reason::external:return 9;case fc::Reason::transport:return 10;case fc::Reason::queue:return 11;case fc::Reason::clock:return 12;case fc::Reason::cleared:return 13;case fc::Reason::recovered:return 14;}return 255;}
}
bool phase_window(uint32_t now,uint32_t arrival,uint32_t since,uint32_t limit){
    return uint32_t(now-since)<limit&&uint32_t(arrival-since)<limit&&uint32_t(now-arrival)<half;
}
bool Rx::handshake_send_allowed(uint32_t now,Kind k) const{
    return ((k==Kind::CHALLENGE&&phase_==Phase::confirm)||(k==Kind::READY&&phase_==Phase::ready&&!first_))&&uint32_t(now-phase_since_)<handshake_ms&&kernel_.state().mode!=fc::Mode::FAULT_LATCHED;
}
Stamp Rx::stamp() const{Stamp s;s.epoch=phase_==Phase::ready?epoch_:0;s.generation=kernel_.state().generation;return s;}
bool Rx::current(const Packet& p) const{return p.tx==tn_&&p.rx==rn_&&session_of(p)==sid_;}
bool Rx::service(uint32_t now,ServiceKind kind){
    service_before_=kernel_.state();
    if(service_.enter(kind))return true;
    // One actual safe tick replaces the attempted operation, with no recursion.
    health_.transport_fault=true;kernel_.tick(now,health_);serviced(now);return false;
}
void Rx::serviced(uint32_t now){
    service_safe_ms_=ms_clock_?ms_clock_(observer_ctx_):now;
    const auto after=kernel_.state();
    if(observer_&&(service_before_.mode!=after.mode||service_before_.reason!=after.reason||service_before_.generation!=after.generation||service_before_.session!=after.session))observer_(observer_ctx_,service_before_,after,now,service_safe_ms_);
}
bool Rx::begin(uint32_t now,bool bench_only){
    if(service_.terminal)return false;
    if(!bench_only||!key_valid(key_)||phase_!=Phase::closed||kernel_.state().session||kernel_.state().mode==fc::Mode::FAULT_LATCHED||used_==history_max)return false;
    bench_=true;health_=fc::Health{};health_.power_valid=health_.power_healthy=health_.actuator_config=true;phase_=Phase::hello;phase_since_=now;return true;
}
bool Rx::end(uint32_t now){if(!service(now,ServiceKind::invalidate))return false;kernel_.invalidate(now,health_);phase_=Phase::closed;tn_={};rn_={};sid_=state_seq_=0;first_=false;stop_link_.reset();bench_=false;health_=fc::Health{};serviced(now);const auto f=kernel_.state();return f.session==0&&!f.virtual_enable&&!f.effective_throttle&&!f.effective_steer;}
bool Rx::fault(uint32_t now){if(!service(now,ServiceKind::fault))return false;health_.external_fault=true;kernel_.tick(now,health_);serviced(now);return kernel_.state().mode==fc::Mode::FAULT_LATCHED;}
void Rx::transport_fault(uint32_t now){if(!service(now,ServiceKind::fault))return;health_.transport_fault=true;kernel_.tick(now,health_);serviced(now);}
bool Rx::restore_mock(uint32_t now){if(!service(now,ServiceKind::restore))return false;health_.external_fault=false;kernel_.tick(now,health_);serviced(now);return true;}
bool Rx::clear(uint32_t now){if(!service(now,ServiceKind::clear))return false;const bool ok=kernel_.clear_fault(now,health_);serviced(now);return ok;}
void Rx::expire(uint32_t now){
    const auto f=kernel_.state();
    // Ordinary operational loss is retired only AFTER actual kernel service
    // has produced safe output. Never automatically retire a fault latch.
    if(operational_&&f.mode==fc::Mode::FAULT_LATCHED)return;
    // STOP does not refresh the frozen kernel's accepted-CONTROL clock.
    // Only verified fresh STOP traffic can retain an already safe binding.
    const bool held_stop=f.mode==fc::Mode::FAILSAFE_STOP&&f.reason==fc::Reason::stop&&stop_link_.recent(now,state_ms);
    const bool stale_safe=operational_&&phase_==Phase::ready&&first_&&f.age_ms>=state_ms&&!held_stop&&
        f.mode!=fc::Mode::ACTIVE&&f.mode!=fc::Mode::ARMED_IDLE&&!f.virtual_enable&&!f.effective_throttle&&!f.effective_steer;
    if(stale_safe||(phase_==Phase::hello&&elapsed(now,phase_since_,admission_ms))||(phase_==Phase::confirm&&elapsed(now,phase_since_,handshake_ms))||(phase_==Phase::ready&&!first_&&elapsed(now,phase_since_,handshake_ms)))end(now);
}
void Rx::clock(uint32_t now){if(tick_set_){uint32_t d=now-last_tick_;max_tick_=std::max(max_tick_,d);if(d>tick_ms)health_.transport_fault=true;}tick_set_=true;last_tick_=now;if(!service(now,ServiceKind::tick))return;kernel_.tick(now,health_);serviced(now);}
bool Rx::reply(Kind k,Response& response){auto p=make(k,tn_,rn_,sid_,k==Kind::READY?kernel_.state().generation:0);response.present=seal(p,Role::RX,rx_,tx_,key_,response.wire);return response.present;}
bool Rx::challenge(const Packet& p,uint32_t now,Response& response){
    if(used_==history_max||seen(tx_history_,used_,p.tx))return false;
    Nonce n{};uint8_t raw[4]{};if(!draw(entropy_,n)||seen(rx_history_,used_,n)||!entropy_.fill(entropy_.ctx,raw,4)){if(operational_)fault(now);else end(now);return false;}
    const auto sid=uint32_t(get(raw,4));if(!sid||seen(sid_history_,used_,sid)){if(operational_)fault(now);else end(now);return false;}
    tn_=p.tx;rn_=n;sid_=sid;tx_history_[used_]=tn_;rx_history_[used_]=rn_;sid_history_[used_++]=sid_;phase_=Phase::confirm;phase_since_=now;if(!reply(Kind::CHALLENGE,response)){if(operational_)fault(now);else end(now);return false;}return true;
}
bool Rx::confirm(const Packet& p,uint32_t now,Response& response){
    if(!current(p))return false;
    if(epoch_==UINT64_MAX){end(now);return false;}
    if(!service(now,ServiceKind::provision))return false;
    if(!kernel_.provision(++epoch_,sid_,tx_,now,health_)){serviced(now);end(now);return false;}
    phase_=Phase::ready;phase_since_=now;first_=false;stop_link_.reset();state_seq_=0;serviced(now);if(!reply(Kind::READY,response)){if(operational_)fault(now);else end(now);return false;}return true;
}
void Rx::step_into(uint32_t now,const Queued* events,std::size_t n,bool overflow,BatchReport& result){
    result.response=Response{};result.count=0;result.stop=false;result.stop_latency=0;result.stop_safe_ms=0;result.stop_wire=Wire{};clock(now);
    if(service_.terminal){auth_.add_unexamined(n);return;}
    expire(now);if(service_.terminal){auth_.add_unexamined(n);return;}
    if(overflow||n>queue_max||(n&&!events)){auth_.add_unexamined(n);if(service(now,ServiceKind::batch)){kernel_.batch(now,health_,nullptr,0,true);serviced(now);}return;}
    auto record=[&](std::size_t j,const Packet& p,Decision d){auth_.authenticated(uint8_t(p.kind),d,events[j].wire.data(),events[j].ms,now,uint8_t(phase_));};
    auto identity=[&](const Packet& p){return p.tx!=tn_||p.rx!=rn_?Decision::nonce:Decision::session;};
    if(!bench_||phase_==Phase::closed){
        // At most one diagnostic-only authentication per drained batch, AFTER safe service.
        // No reply, admission, freshness or nonce-history changes.
        if(n){Packet p;if(open(events[0].wire.data(),events[0].length,Role::TX,events[0].source,tx_,rx_,key_,p))record(0,p,Decision::closed);else auth_.failed();auth_.add_unexamined(n-1);}
        return;
    }
    if(phase_!=Phase::ready){
        if(kernel_.state().mode==fc::Mode::FAULT_LATCHED){auth_.add_unexamined(n);end(now);return;}
        for(std::size_t j=0;j<n;++j){
            Packet p;
            if(!open(events[j].wire.data(),events[j].length,Role::TX,events[j].source,tx_,rx_,key_,p)){auth_.failed();continue;}
            if(!phase_window(now,events[j].ms,phase_since_,phase_==Phase::hello?admission_ms:handshake_ms)||uint32_t(now-events[j].ms)>=handshake_ms){record(j,p,Decision::window);continue;}
            if(phase_==Phase::hello&&p.kind==Kind::HELLO){
                bool ok=challenge(p,now,result.response);record(j,p,ok?Decision::accepted:Decision::kernel);
                if(ok||phase_==Phase::closed||service_.terminal){auth_.add_unexamined(n-j-1);break;}
                continue;
            }
            if(phase_==Phase::confirm&&p.kind==Kind::CONFIRM&&current(p)){
                bool ok=confirm(p,now,result.response);record(j,p,ok?Decision::accepted:Decision::kernel);auth_.add_unexamined(n-j-1);break;
            }
            record(j,p,(p.kind==Kind::CONTROL||p.kind==Kind::CONFIRM)&&!current(p)?identity(p):Decision::kind);
        }
        return;
    }
    // Authenticate each examined candidate ONCE; preserve the original STOP prescan.
    auto& packets=work_;auto& admitted=admitted_;
    for(std::size_t j=0;j<n;++j){
        auto& p=packets[j];admitted[j]=false;
        if(!open(events[j].wire.data(),events[j].length,Role::TX,events[j].source,tx_,rx_,key_,p)){auth_.failed();continue;}
        if(p.kind!=Kind::CONTROL){record(j,p,Decision::kind);continue;}
        if(!current(p)){record(j,p,identity(p));continue;}
        admitted[j]=true;
        if(get(p.body.data()+24,2)&8u){
            // Do not run ordinary controls before a current-pair STOP, even with stale gen/seq.
            fc::Event e{p.body.data(),28,tx_.data(),events[j].ms,epoch_,events[j].stamp.generation};
            const uint32_t latency=now-events[j].ms;
            const auto before_stop=kernel_.state();
            const bool fresh_candidate=operational_&&first_&&events[j].stamp.epoch==epoch_&&
                events[j].stamp.generation==before_stop.generation&&p.generation==before_stop.generation;
            if(latency>stop_ms)health_.transport_fault=true;
            bool ok=service(now,ServiceKind::batch);
            if(ok){
                kernel_.batch(now,health_,&e,1);serviced(now);
                const auto safe=kernel_.state();
                const bool safe_stop=safe.mode==fc::Mode::FAILSAFE_STOP&&safe.reason==fc::Reason::stop&&
                    !safe.virtual_enable&&!safe.effective_throttle&&!safe.effective_steer;
                // Stale-generation/replayed STOP still dominates, as before,
                // but never renews the separate session-retention proof.
                // Use actual safe-completion time, not the pre-service decision time.
                stop_link_.observe(service_safe_ms_,events[j].ms,p.seq,before_stop.last_seq,fresh_candidate&&safe_stop,stop_ms);
                result.stop_safe_ms=service_safe_ms_;result.stop=true;result.stop_wire=events[j].wire;result.stop_latency=latency;
            }
            for(std::size_t k=0;k<j;++k)if(admitted[k])record(k,packets[k],Decision::suppressed);
            record(j,p,ok?Decision::stop:Decision::suppressed);auth_.add_unexamined(n-j-1);return;
        }
    }
    for(std::size_t j=0;j<n;++j){
        if(!admitted[j])continue;
        auto& p=packets[j];const auto& q=events[j];auto before=kernel_.state();
        if(q.stamp.epoch!=epoch_){record(j,p,Decision::epoch);continue;}
        if(q.stamp.generation!=p.generation||p.generation!=before.generation){record(j,p,Decision::generation);continue;}
        if(p.seq<=before.last_seq){record(j,p,p.seq==before.last_seq?Decision::duplicate:Decision::reverse);continue;}
        if(uint32_t(now-q.ms)<450)health_.calibration=true;
        fc::Event e{p.body.data(),28,tx_.data(),q.ms,q.stamp.epoch,q.stamp.generation};
        if(!service(now,ServiceKind::batch)){
            for(std::size_t k=j;k<n;++k)if(admitted[k])record(k,packets[k],Decision::suppressed);
            return;
        }
        auto after=kernel_.batch(now,health_,&e,1);serviced(now);
        bool accepted=after.last_seq==p.seq&&after.last_seq!=before.last_seq;
        if(accepted){auto& a=result.accepted[result.count++];a.seq=p.seq;a.ms=q.ms;a.generation=p.generation;a.wire=q.wire;gp::decode(p.body.data(),28,gp::Kind::input,tx_.data(),tx_.data(),sid_,{4,6},a.frame);first_=true;}
        record(j,p,accepted?Decision::accepted:Decision::kernel);
        if(after.generation!=before.generation||(before.mode==fc::Mode::DISARMED&&after.mode==fc::Mode::ARMED_IDLE)){
            for(std::size_t k=j+1;k<n;++k)if(admitted[k])record(k,packets[k],Decision::suppressed);
            break;
        }
    }
}
BatchReport Rx::step(uint32_t now,const Queued* events,std::size_t n,bool overflow){BatchReport result;step_into(now,events,n,overflow,result);return result;}
State Rx::snapshot() const{
    auto f=kernel_.state();State s;s.session=f.session;s.last_seq=f.last_seq;s.age=f.age_ms;s.mode=mode(f.mode);s.reason=reason(f.reason);s.enable=f.virtual_enable?1:0;s.flags=uint8_t(1|(health_.healthy()?2:0)|(health_.calibration?4:0));s.requested_throttle=f.requested_throttle;s.requested_steer=f.requested_steer;s.effective_throttle=f.effective_throttle;s.effective_steer=f.effective_steer;return s;
}
bool Rx::telemetry(uint32_t now,Wire& w){
    clock(now);if(service_.terminal)return false;expire(now);if(service_.terminal)return false;
    if(phase_!=Phase::ready)return false;
    if(state_seq_==UINT32_MAX){end(now);return false;}
    auto f=kernel_.state();State s=snapshot();
    Packet p=make(Kind::STATE,tn_,rn_,sid_,f.generation);p.seq=state_seq_+1;if(!set_state(p,s)||!seal(p,Role::RX,rx_,tx_,key_,w)){fault(now);return false;}++state_seq_;return true;
}
bool Tx::current(const Packet& p) const{return p.tx==tn_&&p.rx==rn_&&session_of(p)==sid_;}
bool Tx::reply(Kind k,Wire& w){return seal(make(k,tn_,rn_,sid_),Role::TX,tx_,rx_,key_,w);}
bool Tx::begin(uint32_t now,bool calibrated,Wire& w){
    if(!calibrated||!key_valid(key_)||phase_!=Phase::closed||tx_used_==history_max)return false;
    Nonce n{};if(!draw(entropy_,n)||seen(tx_history_,tx_used_,n))return false;
    tn_=n;tx_history_[tx_used_++]=n;phase_=Phase::hello;phase_since_=now;if(!reply(Kind::HELLO,w)){end();return false;}return true;
}
void Tx::end(){phase_=Phase::closed;tn_={};rn_={};sid_=seq_=last_state_seq_=last_state_ms_=0;generation_=0;has_state_=false;neutral_required_=true;latest_=State{};}
bool Tx::handshake_send_allowed(uint32_t now,Kind k) const{
    return ((k==Kind::HELLO&&phase_==Phase::hello)||(k==Kind::CONFIRM&&phase_==Phase::confirm))&&uint32_t(now-phase_since_)<handshake_ms;
}
bool Tx::fresh(uint32_t now) const{
    const auto age=uint32_t(now-last_state_ms_);
    return phase_==Phase::ready&&has_state_&&age<state_ms&&((latest_.mode!=2&&latest_.mode!=3)||(latest_.age<450&&age<450-latest_.age));
}
void Tx::tick(uint32_t now){
    if((phase_==Phase::hello||phase_==Phase::confirm)&&elapsed(now,phase_since_,handshake_ms))end();
    if(!fresh(now)){
        neutral_required_=true;
        // Allow the initial STATE window after READY; no ordinary CONTROL
        // until authenticated fresh STATE. No history or epoch is cleared.
        if(operational_&&phase_==Phase::ready&&
           (has_state_||elapsed(now,phase_since_,state_ms)))end();
    }
}
bool Tx::receive(uint32_t now,uint32_t arrival,const uint8_t* b,std::size_t n,const Mac& source,Response& response){
    response=Response{};tick(now);Packet p;
    if(!open(b,n,Role::RX,source,rx_,tx_,key_,p)){auth_.failed();return false;}
    const uint8_t phase=uint8_t(phase_);
    auto record=[&](Decision d){auth_.authenticated(uint8_t(p.kind),d,b,arrival,now,phase);};
    auto reject=[&](Decision d){record(d);return false;};
    auto identity=[&](){return p.tx!=tn_||p.rx!=rn_?Decision::nonce:Decision::session;};
    if(phase_==Phase::closed)return reject(Decision::closed);
    if((phase_==Phase::hello||phase_==Phase::confirm)&&!phase_window(now,arrival,phase_since_,handshake_ms))return reject(Decision::window);
    if(phase_==Phase::hello&&p.kind==Kind::CHALLENGE&&p.tx==tn_&&rx_used_<history_max&&!seen(rx_history_,rx_used_,p.rx)){
        rn_=p.rx;rx_history_[rx_used_++]=rn_;sid_=session_of(p);phase_=Phase::confirm;phase_since_=now;response.present=reply(Kind::CONFIRM,response.wire);if(!response.present){if(operational_)internal_fault_=true;end();}
        record(response.present?Decision::accepted:Decision::kernel);return response.present;
    }
    if(phase_==Phase::confirm&&p.kind==Kind::READY&&current(p)){phase_=Phase::ready;generation_=p.generation;phase_since_=now;record(Decision::accepted);return true;}
    if(phase_!=Phase::ready||p.kind!=Kind::STATE)return reject((p.kind==Kind::STATE||p.kind==Kind::READY)&&!current(p)?identity():Decision::kind);
    if(!current(p))return reject(identity());
    if(p.seq<=last_state_seq_)return reject(p.seq==last_state_seq_?Decision::duplicate:Decision::reverse);
    if(p.generation<generation_)return reject(Decision::generation);
    State s;if(!state_body(p,s)||s.last_seq>seq_||(has_state_&&s.last_seq<latest_.last_seq))return reject(Decision::kernel);
    const auto queued_age=uint32_t(now-arrival);
    if(queued_age>=state_ms||(has_state_&&uint32_t(arrival-last_state_ms_)>=half)||uint32_t(arrival-phase_since_)>=half)return reject(Decision::window);
    if((s.mode==2||s.mode==3)&&queued_age>=450-s.age)return reject(Decision::window);
    if(!fresh(now)||p.generation!=generation_)neutral_required_=true;
    latest_=s;last_state_seq_=p.seq;last_state_ms_=arrival;generation_=p.generation;has_state_=true;record(Decision::accepted);return true;
}
bool Tx::control(uint32_t now,const gp::Frame& actual,Wire& w){
    tick(now);if(phase_!=Phase::ready)return false;
    const bool stop=(actual.buttons&8u)!=0;
    // A fresh authenticated STOP state has zero authority to move.
    // Forward actual physical samples during STOP recovery even if nonneutral;
    // the frozen RX kernel still requires continuous released-neutral, then B1.
    // Never grant this exception for stale STATE, timeout or a fault.
    const bool recovering_stop=operational_&&latest_.mode==4&&latest_.reason==6&&
        !latest_.enable&&!latest_.effective_throttle&&!latest_.effective_steer;
    if(!stop&&(!fresh(now)||(neutral_required_&&!neutral(actual)&&!recovering_stop)))return false;
    if(seq_==UINT32_MAX){end();return false;}
    gp::Frame f=actual;f.session=sid_;f.seq=seq_+1;fc::Input checked;if(!fc::map_input(f,now,checked))return false;
    Packet p=make(Kind::CONTROL,tn_,rn_,sid_,generation_);p.seq=f.seq;gp::Wire bytes{};gp::encode(f,bytes);std::copy(bytes,bytes+28,p.body.begin());if(!seal(p,Role::TX,tx_,rx_,key_,w)){if(operational_)internal_fault_=true;return false;}
    seq_=f.seq;if(!stop&&neutral(actual))neutral_required_=false;return true;
}
bool Tx::monitor(uint32_t now,State& s) const{s=State{};if(!fresh(now))return false;s=latest_;if(s.last_seq){const uint64_t age=uint64_t(s.age)+uint32_t(now-last_state_ms_);s.age=uint32_t(std::min<uint64_t>(age,UINT32_MAX));}return true;}
bool Slots::due(uint32_t now){if(!started||uint32_t(now-next)>=half)return false;uint32_t count=uint32_t(now-next)/50+1;scheduled+=count;skipped+=count-1;next+=count*50;return true;}
bool SendGate::start(uint32_t now){if(busy||fault)return false;busy=true;since=now;return true;}
bool SendGate::complete(bool ok){if(!busy||!ok){fault=true;busy=false;return false;}busy=false;return true;}
bool SendGate::delivery_lost(){if(!busy||fault){fault=true;return false;}busy=false;return true;}
bool SendGate::tick(uint32_t now){if(busy&&elapsed(now,since,500))fault=true;return !fault;}
}
