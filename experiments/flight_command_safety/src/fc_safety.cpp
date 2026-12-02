#include "fc_safety.h"
#include <limits>

namespace fc {
namespace {
constexpr uint32_t half=0x80000000u;
bool released(const Input& i){return i.axes_neutral&&i.buttons==0;}
bool arm_only(const Input& i){return i.axes_neutral&&i.buttons==arm_bit;}
}
bool map_input(const gp::Frame& f,uint32_t ms,Input& out){
    out=Input{};
    if(f.kind!=gp::Kind::input||!f.session||!f.seq||f.axis_count!=4||f.button_count!=6||f.flags!=3||(f.buttons&~uint16_t(63)))return false;
    bool neutral=true;
    for(auto a:f.axes){if(a< -1000||a>1000)return false;neutral=neutral&&a==0;}
    out.cmd={f.session,f.seq,ms,uint16_t(f.axes[1]<0?-int32_t(f.axes[1]):0),int16_t(-int32_t(f.axes[2])),uint8_t((f.buttons&arm_bit)!=0),uint8_t((f.buttons&stop_bit)!=0)};
    out.axes_neutral=neutral;out.buttons=f.buttons;return true;
}
bool Health::healthy() const{return calibration&&power_valid&&power_healthy&&actuator_config&&!external_fault&&!transport_fault;}
bool Supervisor::armed() const{return mode_==Mode::ARMED_IDLE||mode_==Mode::ACTIVE;}
void Supervisor::reset_gesture(){gesture_=Gesture::none;since_=0;}
void Supervisor::safe(Mode m,Reason r){
    if(mode_!=m)++generation_;
    mode_=m;reason_=r;requested_=FC_CMD_V1{};last_neutral_=false;reset_gesture();
}
void Supervisor::reset_binding(){
    session_=0;epoch_=0;peer_={};has_last_=false;last_seq_=last_ms_=0;
    requested_=FC_CMD_V1{};last_neutral_=false;reset_gesture();++generation_;
}
void Supervisor::reboot(uint32_t now){
    reset_binding();mode_=Mode::BOOTING;reason_=Reason::boot;healthy_=false;clock_set_=true;now_=now;
    // epoch_high_ intentionally survives this simulated reboot in the harness.
}
bool Supervisor::advance(uint32_t now,const Health& h){
    if(clock_set_&&uint32_t(now-now_)>=half){healthy_=false;safe(Mode::FAULT_LATCHED,Reason::clock);return false;}
    clock_set_=true;now_=now;healthy_=h.healthy();
    if(h.external_fault||h.transport_fault){safe(Mode::FAULT_LATCHED,h.external_fault?Reason::external:Reason::transport);return false;}
    if(armed()&&!healthy_){safe(Mode::FAULT_LATCHED,Reason::health);return false;}
    if(has_last_&&uint32_t(now_-last_ms_)>=half){safe(Mode::FAULT_LATCHED,Reason::clock);return false;}
    if(armed()&&(!has_last_||uint32_t(now_-last_ms_)>=watchdog_ms))safe(Mode::FAILSAFE_STOP,Reason::timeout);
    if(!healthy_)last_neutral_=false;
    if(!healthy_||(has_last_&&uint32_t(now_-last_ms_)>gap_ms))reset_gesture();
    return true;
}
bool Supervisor::provision(uint64_t epoch,uint32_t session,const std::array<uint8_t,6>& peer,uint32_t now,const Health& h){
    bool was_armed=armed();
    if(!advance(now,h)||was_armed||armed()||mode_==Mode::FAULT_LATCHED||!epoch||epoch<=epoch_high_||!session)return false;
    reset_binding();epoch_=epoch;epoch_high_=epoch;session_=session;peer_=peer;mode_=Mode::DISARMED;reason_=Reason::provisioned;return true;
}
void Supervisor::invalidate(uint32_t now,const Health& h){
    advance(now,h);reset_binding();if(mode_!=Mode::FAULT_LATCHED){mode_=Mode::DISARMED;reason_=Reason::invalidated;}
}
bool Supervisor::clear_fault(uint32_t now,const Health& h){
    if(!advance(now,h)||mode_!=Mode::FAULT_LATCHED||!healthy_||!session_||!has_last_||!last_neutral_||uint32_t(now_-last_ms_)>=watchdog_ms)return false;
    safe(Mode::DISARMED,Reason::cleared);return true;
}
FC_STATE_V1 Supervisor::state() const{
    const uint32_t age=has_last_?uint32_t(now_-last_ms_):std::numeric_limits<uint32_t>::max();
    const bool enable=mode_==Mode::ACTIVE&&healthy_&&session_&&has_last_&&age<watchdog_ms&&requested_.throttle>0;
    return {mode_,reason_,age,last_seq_,session_,generation_,requested_.throttle,enable?requested_.throttle:uint16_t(0),requested_.steer,enable?requested_.steer:int16_t(0),enable};
}
FC_STATE_V1 Supervisor::tick(uint32_t now,const Health& h){advance(now,h);return state();}
bool Supervisor::decode(const Event& e,Input& i) const{
    gp::Frame f{};
    return session_&&e.epoch==epoch_&&gp::decode(e.bytes,e.length,gp::Kind::input,e.peer,peer_.data(),session_,{4,6},f)==gp::Result::ok&&map_input(f,e.rx_ms,i);
}
bool Supervisor::accept(const Input& i){
    const auto& c=i.cmd;
    const bool gap=has_last_&&uint32_t(c.rx_ms-last_ms_)>gap_ms;
    if(gap)reset_gesture();
    has_last_=true;last_seq_=c.seq;last_ms_=c.rx_ms;last_neutral_=healthy_&&released(i);
    requested_=c;
    if(mode_==Mode::FAULT_LATCHED){requested_=FC_CMD_V1{};return false;}
    if(!healthy_){reset_gesture();return false;}
    if(mode_==Mode::FAILSAFE_STOP){
        if(!released(i)){reset_gesture();return false;}
        if(gesture_!=Gesture::recovering){gesture_=Gesture::recovering;since_=c.rx_ms;}
        else if(uint32_t(c.rx_ms-since_)>=neutral_ms){safe(Mode::DISARMED,Reason::recovered);return true;}
        return false;
    }
    if(armed()){
        mode_=c.throttle?Mode::ACTIVE:Mode::ARMED_IDLE;reason_=Reason::control;return false;
    }
    if(mode_!=Mode::DISARMED)return false;
    if(released(i)){
        if(gesture_==Gesture::held){mode_=Mode::ARMED_IDLE;reason_=Reason::armed;reset_gesture();return true;}
        if(gesture_!=Gesture::neutral&&gesture_!=Gesture::qualified){gesture_=Gesture::neutral;since_=c.rx_ms;}
        else if(uint32_t(c.rx_ms-since_)>=neutral_ms)gesture_=Gesture::qualified;
    }else if(arm_only(i)){
        if(gesture_==Gesture::qualified){gesture_=Gesture::holding;since_=c.rx_ms;}
        else if(gesture_==Gesture::holding&&uint32_t(c.rx_ms-since_)>=arm_ms)gesture_=Gesture::held;
        else if(gesture_!=Gesture::holding&&gesture_!=Gesture::held)reset_gesture();
    }else reset_gesture();
    return false;
}
FC_STATE_V1 Supervisor::batch(uint32_t now,const Health& h,const Event* events,std::size_t count,bool queue_fault){
    const bool clock_ok=advance(now,h);
    if(queue_fault||count>batch_max||(count&&!events)){safe(Mode::FAULT_LATCHED,Reason::queue);return state();}
    // STOP pre-scan independent of sequence and local control generation.
    for(std::size_t j=0;j<count;++j){Input i{};if(decode(events[j],i)&&i.cmd.stop_level){if(mode_==Mode::FAULT_LATCHED){++generation_;safe(mode_,reason_);}
        else {if(mode_==Mode::FAILSAFE_STOP)++generation_;safe(Mode::FAILSAFE_STOP,Reason::stop);}return state();}}
    if(!clock_ok)return state();
    for(std::size_t j=0;j<count;++j){
        const auto& e=events[j];Input i{};
        if(!decode(e,i)||e.generation!=generation_||i.cmd.seq<=last_seq_)continue;
        if(uint32_t(now_-e.rx_ms)>=half||(has_last_&&uint32_t(e.rx_ms-last_ms_)>=half)){safe(Mode::FAULT_LATCHED,Reason::clock);break;}
        if(uint32_t(now_-e.rx_ms)>=watchdog_ms)continue;
        // A queued sample cannot revive a link whose accepted stream already expired.
        if(armed()&&has_last_&&uint32_t(e.rx_ms-last_ms_)>=watchdog_ms){safe(Mode::FAILSAFE_STOP,Reason::timeout);break;}
        if(accept(i))break; // ARM/recovery transition ends this batch, zero output.
    }
    return state();
}
}
