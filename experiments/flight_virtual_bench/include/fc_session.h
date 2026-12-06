#pragma once
#include "fc_link.h"
#include "fc_safety.h"
#include "obs_service.h"
#include "obs_auth.h"
#include "obs_ingress.h"
#include "fcf_stop_link.h"
#include <array>
namespace fcl {
constexpr uint32_t admission_ms=10000, handshake_ms=2000, state_ms=450, tick_ms=10, stop_ms=50;
constexpr std::size_t queue_max=32, history_max=32;
struct Entropy { bool (*fill)(void*,uint8_t*,std::size_t); void* ctx; };
struct Stamp { uint64_t epoch=0,generation=0; };
struct Queued { Wire wire{}; Mac source{}; std::size_t length=0; uint32_t ms=0; Stamp stamp{}; };
// Lock provides lock()/unlock(); the target supplies a FreeRTOS critical section.
// All snapshot changes and enqueue timestamps are serialized by the same lock.
template<class Lock> class Inbox {
    Lock& lock_; Stamp published_{}; std::array<Queued,queue_max> data_{}; std::size_t count_=0; bool overflow_=false; IngressLedger ingress_{};
    struct Guard { Lock& l; explicit Guard(Lock& a):l(a){l.lock();} ~Guard(){l.unlock();} };
public:
    explicit Inbox(Lock& l):lock_(l){}
    void publish(Stamp s){Guard g(lock_);published_=s;}
    template<class Clock> bool push(const uint8_t* b,std::size_t n,const Mac& source,Clock clock){Guard g(lock_);ingress_.arrival(count_<queue_max);if(count_==queue_max){overflow_=true;return false;}Queued e;e.length=b?n:0;e.source=source;e.ms=clock();e.stamp=published_;if(b&&n==96)for(unsigned j=0;j<96;++j)e.wire[j]=b[j];data_[count_++]=e;return true;}
    std::size_t drain(std::array<Queued,queue_max>& out,bool& fault){Guard g(lock_);auto n=count_;for(std::size_t j=0;j<n;++j)out[j]=data_[j];count_=0;ingress_.drain(n);fault=overflow_||ingress_.saturated;return n;}
    IngressLedger ingress(std::size_t& pending){Guard g(lock_);pending=count_;return ingress_;}
    template<class Clock> bool empty_boundary(IngressLedger& ledger,uint32_t& ms,Clock clock){Guard g(lock_);if(count_)return false;ledger=ingress_;ms=clock();return true;}
};
enum class Phase { closed,hello,confirm,ready };
// Local-only deadline check for a queued handshake response.
bool phase_window(uint32_t now,uint32_t arrival,uint32_t since,uint32_t limit);
struct Response { bool present=false; Wire wire{}; };
struct Accepted { uint32_t seq=0,ms=0; uint64_t generation=0; gp::Frame frame{}; Wire wire{}; };
struct BatchReport { Response response{}; std::array<Accepted,queue_max> accepted{}; std::size_t count=0; bool stop=false; uint32_t stop_latency=0,stop_safe_ms=0; Wire stop_wire{}; };
class Rx {
    Mac tx_,rx_; Key key_; Entropy entropy_; fc::Supervisor kernel_{}; fc::Health health_{}; ServiceClock service_{}; AuthDiagnostics auth_{}; bool service(uint32_t,ServiceKind); void serviced(uint32_t);
    fc::FC_STATE_V1 service_before_{}; uint32_t service_safe_ms_=0;
    using Observer=void (*)(void*,const fc::FC_STATE_V1&,const fc::FC_STATE_V1&,uint32_t,uint32_t);
    Observer observer_=nullptr; ServiceClock::Clock ms_clock_=nullptr; void* observer_ctx_=nullptr;
    Phase phase_=Phase::closed; Nonce tn_{},rn_{}; uint32_t sid_=0,phase_since_=0,state_seq_=0,last_tick_=0,max_tick_=0;
    fcf::StopLinkProof stop_link_{};
    uint64_t epoch_=0; bool tick_set_=false,first_=false,bench_=false,operational_=false;
    std::array<Nonce,history_max> tx_history_{},rx_history_{}; std::array<uint32_t,history_max> sid_history_{}; std::size_t used_=0; std::array<Packet,queue_max> work_{}; std::array<bool,queue_max> admitted_{};
    bool current(const Packet&) const; bool reply(Kind,Response&); void expire(uint32_t); void clock(uint32_t); bool challenge(const Packet&,uint32_t,Response&); bool confirm(const Packet&,uint32_t,Response&);
public:
    Rx(const Mac& tx,const Mac& rx,const Key& k,Entropy e):tx_(tx),rx_(rx),key_(k),entropy_(e){}
    void operational(bool on){operational_=on;auth_.witness_enabled=!on;}
    bool history_exhausted() const{return used_==history_max;}
    AuthDiagnostics& diagnostics(){return auth_;}
    bool start_service_clock(ServiceClock::Clock fn,void* ctx){return service_.start(fn,ctx);}
    const ServiceClock& service_clock() const{return service_;}
    bool set_service_observer(Observer fn,ServiceClock::Clock ms,void* ctx){if(observer_||!fn||!ms)return false;observer_=fn;ms_clock_=ms;observer_ctx_=ctx;return true;}
    bool begin(uint32_t now,bool bench_only); bool end(uint32_t now); bool fault(uint32_t now); void transport_fault(uint32_t now); bool restore_mock(uint32_t now); bool clear(uint32_t now);
    void step_into(uint32_t now,const Queued*,std::size_t,bool queue_fault,BatchReport&);
    BatchReport step(uint32_t now,const Queued*,std::size_t,bool queue_fault=false);
    State snapshot() const;
    bool handshake_send_allowed(uint32_t now,Kind kind) const;
    bool telemetry(uint32_t now,Wire&);
    fc::FC_STATE_V1 state() const{return kernel_.state();} Stamp stamp() const; Phase phase() const{return phase_;} uint32_t max_tick() const{return max_tick_;}
};
class Tx {
    Mac tx_,rx_; Key key_; Entropy entropy_; Phase phase_=Phase::closed; Nonce tn_{},rn_{}; uint32_t sid_=0,phase_since_=0,seq_=0,last_state_seq_=0,last_state_ms_=0; uint64_t generation_=0;
    AuthDiagnostics auth_{}; State latest_{}; bool has_state_=false,neutral_required_=true,operational_=false,internal_fault_=false;
    std::array<Nonce,history_max> tx_history_{},rx_history_{}; std::size_t tx_used_=0,rx_used_=0;
    bool reply(Kind,Wire&); bool current(const Packet&) const; bool fresh(uint32_t) const;
public:
    Tx(const Mac& tx,const Mac& rx,const Key& k,Entropy e):tx_(tx),rx_(rx),key_(k),entropy_(e){}
    void operational(bool on){operational_=on;auth_.witness_enabled=!on;}
    bool history_exhausted() const{return tx_used_==history_max||rx_used_==history_max;}
    bool internal_fault() const{return internal_fault_;}
    AuthDiagnostics& diagnostics(){return auth_;}
    bool begin(uint32_t now,bool calibrated,Wire&); void end(); void tick(uint32_t now);
    bool receive(uint32_t now,uint32_t arrival,const uint8_t*,std::size_t,const Mac&,Response&);
    bool receive(uint32_t now,const uint8_t* b,std::size_t n,const Mac& p,Response& r){return receive(now,now,b,n,p,r);}
    bool handshake_send_allowed(uint32_t now,Kind kind) const;
    bool control(uint32_t now,const gp::Frame& actual,Wire&); bool monitor(uint32_t now,State&) const;
    Phase phase() const{return phase_;} uint32_t session() const{return sid_;} uint64_t generation() const{return generation_;} uint32_t last_sent() const{return seq_;}
};
// A fresh slot is never replayed. Missed slots remain in the denominator.
struct Slots { uint32_t next=0; uint64_t scheduled=0,skipped=0; bool started=false; void start(uint32_t now){next=now;started=true;} bool due(uint32_t now); };
struct SendGate { bool busy=false,fault=false; uint32_t since=0; bool start(uint32_t now); bool complete(bool ok); bool delivery_lost(); bool tick(uint32_t now); };
}
