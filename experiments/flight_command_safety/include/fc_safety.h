#pragma once
#include "gp_protocol.h"
#include <array>
#include <cstdint>
#include <cstddef>

namespace fc {
constexpr uint32_t neutral_ms=500, arm_ms=1000, gap_ms=100, watchdog_ms=450;
constexpr std::size_t batch_max=32; // host bound, not a new wire field
constexpr uint16_t arm_bit=1, stop_bit=8;
struct FC_CMD_V1 {
    uint32_t session,seq,rx_ms;
    uint16_t throttle;
    int16_t steer;
    uint8_t arm_level,stop_level;
};
struct Input { FC_CMD_V1 cmd{}; bool axes_neutral=false; uint16_t buttons=0; };
bool map_input(const gp::Frame&,uint32_t rx_ms,Input&);
enum class Mode { BOOTING,DISARMED,ARMED_IDLE,ACTIVE,FAILSAFE_STOP,FAULT_LATCHED };
enum class Reason { boot,provisioned,invalidated,waiting,armed,control,stop,timeout,health,external,transport,queue,clock,cleared,recovered };
struct Health { bool calibration=false,power_valid=false,power_healthy=false,actuator_config=false,external_fault=false,transport_fault=false; bool healthy() const; };
struct FC_STATE_V1 {
    Mode mode; Reason reason;
    uint32_t age_ms,last_seq,session;
    uint64_t generation;
    uint16_t requested_throttle,effective_throttle;
    int16_t requested_steer,effective_steer;
    bool virtual_enable;
};
// Local mock metadata only, never derived from untrusted radio bytes.
struct Event {
    const uint8_t* bytes; std::size_t length; const uint8_t* peer;
    uint32_t rx_ms; uint64_t epoch,generation;
};
class Supervisor {
public:
    Supervisor()=default;
    Supervisor(const Supervisor&)=delete;
    Supervisor& operator=(const Supervisor&)=delete;
    bool provision(uint64_t epoch,uint32_t session,const std::array<uint8_t,6>& peer,uint32_t now,const Health&);
    void reboot(uint32_t now); // host-local receiver reboot, no persistent replay claim
    void invalidate(uint32_t now,const Health&);
    bool clear_fault(uint32_t now,const Health&);
    FC_STATE_V1 tick(uint32_t now,const Health&);
    FC_STATE_V1 batch(uint32_t now,const Health&,const Event*,std::size_t count,bool queue_fault=false);
    FC_STATE_V1 state() const;
private:
    Mode mode_=Mode::BOOTING; Reason reason_=Reason::boot;
    std::array<uint8_t,6> peer_{};
    uint64_t epoch_=0,epoch_high_=0,generation_=0;
    uint32_t session_=0,now_=0,last_ms_=0,last_seq_=0,since_=0;
    bool clock_set_=false,has_last_=false,healthy_=false,last_neutral_=false;
    enum class Gesture { none,neutral,qualified,holding,held,recovering } gesture_=Gesture::none;
    FC_CMD_V1 requested_{};
    bool armed() const;
    void reset_gesture();
    void safe(Mode,Reason);
    void reset_binding();
    bool advance(uint32_t,const Health&);
    bool decode(const Event&,Input&) const;
    bool accept(const Input&);
};
}
