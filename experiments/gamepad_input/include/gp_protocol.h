#pragma once
#include <cstddef>
#include <cstdint>

namespace gp {
constexpr std::size_t wire_size=28;
constexpr uint32_t period_ms=50, stale_ms=450, ack_ms=150;
enum class Kind:uint8_t { input=1, ack=2 };
enum class Result { ok,length,peer,magic,version,kind,session,sequence,counts,flags,axis,bitmap,reserved,duplicate,reverse,unsent,mismatch,late };
enum class State { waiting,ok,stale };
struct Map { uint8_t axes,buttons; };
struct Frame {
    Kind kind;
    uint32_t session,seq;
    uint8_t axis_count,button_count;
    uint16_t flags;
    int16_t axes[4];
    uint16_t buttons;
};
using Wire=uint8_t[wire_size];
bool valid_map(Map m);
void encode(const Frame& f, Wire& w);
Result decode(const uint8_t* b,std::size_t n,Kind kind,const uint8_t* source,const uint8_t* peer,uint32_t session,Map map,Frame& out);
class Receiver {
public:
    State state=State::waiting;
    Frame display{};
    uint32_t last_seq=0,last_ms=0,accepted=0,rejected=0,losses=0;
    bool tick(uint32_t now);
    Result accept(const uint8_t* b,std::size_t n,const uint8_t* source,const uint8_t* peer,uint32_t session,Map map,uint32_t now,Frame& ack);
};
class Pending {
public:
    bool active() const { return active_; }
    bool arm(const Frame& f,uint32_t now);
    bool expire(uint32_t now);
    Result accept(const uint8_t* b,std::size_t n,const uint8_t* source,const uint8_t* peer,uint32_t now,uint32_t& rtt);
private:
    Frame sent_{};
    uint32_t sent_ms_=0;
    bool active_=false;
};
}
