#pragma once
#include "gp_protocol.h"
#include <array>
#include <cstddef>
#include <cstdint>
namespace fcl {
using Mac=std::array<uint8_t,6>;
using Key=std::array<uint8_t,32>;
using Nonce=std::array<uint8_t,16>;
using Wire=std::array<uint8_t,96>;
enum class Kind:uint8_t { HELLO=1,CHALLENGE=2,CONFIRM=3,READY=4,CONTROL=5,STATE=6 };
enum class Role:uint8_t { TX,RX };
struct Packet { Kind kind=Kind::HELLO; Nonce tx{},rx{}; uint64_t generation=0; uint32_t seq=0; std::array<uint8_t,32> body{}; };
struct State { uint32_t session=0,last_seq=0,age=UINT32_MAX; uint8_t mode=0,reason=0,enable=0,flags=1; uint16_t requested_throttle=0,effective_throttle=0; int16_t requested_steer=0,effective_steer=0; };
uint64_t get(const uint8_t*,unsigned);
void put(uint8_t*,uint64_t,unsigned);
bool key_valid(const Key&);
bool state_valid(const State&);
bool state_body(const Packet&,State&);
bool set_state(Packet&,const State&);
bool valid(const Packet&,Role,const Mac&);
// Explicit key and actual bound addresses required. No default key.
bool seal(const Packet&,Role,const Mac& sender,const Mac& receiver,const Key&,Wire&);
bool open(const uint8_t*,std::size_t,Role sender_role,const Mac& actual_source,const Mac& bound_sender,const Mac& receiver,const Key&,Packet&);
// Only the host fixture backend and the pinned SDK backend implement this primitive.
bool hmac_tag(const Key&,const Mac&,const Mac&,const uint8_t* prefix,std::array<uint8_t,16>&);
bool tag_equal(const uint8_t*,const uint8_t*);
}
