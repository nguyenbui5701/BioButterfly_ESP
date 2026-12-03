#include "fc_link.h"
#include <algorithm>
#include <cstring>
namespace fcl {
uint64_t get(const uint8_t* p,unsigned n){uint64_t v=0;for(unsigned i=0;i<n;++i)v|=uint64_t(p[i])<<(8*i);return v;}
void put(uint8_t* p,uint64_t v,unsigned n){for(unsigned i=0;i<n;++i)p[i]=uint8_t(v>>(8*i));}
static bool zero(const uint8_t* p,std::size_t n){for(std::size_t i=0;i<n;++i)if(p[i])return false;return true;}
bool key_valid(const Key& k){return !zero(k.data(),k.size());}
static int16_t s16(const uint8_t* p){auto u=get(p,2);return int16_t(u>=32768?int32_t(u)-65536:int32_t(u));}
bool state_valid(const State& s){
    if(!s.session||s.mode>5||s.reason>14||s.enable>1||(s.flags&~7u)||!(s.flags&1)||s.requested_throttle>1000||s.effective_throttle>1000||s.requested_steer< -1000||s.requested_steer>1000||s.effective_steer< -1000||s.effective_steer>1000)return false;
    if((s.last_seq==0)!=(s.age==UINT32_MAX))return false;
    if(s.mode==3)return s.last_seq&&s.age<450&&(s.flags&6)==6&&s.enable&&s.effective_throttle>0&&s.effective_throttle==s.requested_throttle&&s.effective_steer==s.requested_steer;
    if(s.mode==2&&(!s.last_seq||s.age>=450||(s.flags&6)!=6))return false;
    return !s.enable&&!s.effective_throttle&&!s.effective_steer;
}
bool state_body(const Packet& p,State& out){
    if(p.kind!=Kind::STATE||!zero(p.body.data()+24,8))return false;
    const auto* b=p.body.data();State s;s.session=uint32_t(get(b,4));s.last_seq=uint32_t(get(b+4,4));s.age=uint32_t(get(b+8,4));s.mode=b[12];s.reason=b[13];s.enable=b[14];s.flags=b[15];s.requested_throttle=uint16_t(get(b+16,2));s.requested_steer=s16(b+18);s.effective_throttle=uint16_t(get(b+20,2));s.effective_steer=s16(b+22);
    if(!state_valid(s))return false;
    out=s;return true;
}
bool set_state(Packet& p,const State& s){
    if(!state_valid(s))return false;
    p.kind=Kind::STATE;p.body={};auto* b=p.body.data();put(b,s.session,4);put(b+4,s.last_seq,4);put(b+8,s.age,4);b[12]=s.mode;b[13]=s.reason;b[14]=s.enable;b[15]=s.flags;put(b+16,s.requested_throttle,2);put(b+18,uint16_t(s.requested_steer),2);put(b+20,s.effective_throttle,2);put(b+22,uint16_t(s.effective_steer),2);return true;
}
bool valid(const Packet& p,Role role,const Mac& sender){
    const auto k=p.kind;const auto v=uint8_t(k);
    if(v<1||v>6||zero(p.tx.data(),16))return false;
    if((role==Role::TX)!=(k==Kind::HELLO||k==Kind::CONFIRM||k==Kind::CONTROL))return false;
    if(k==Kind::HELLO)return zero(p.rx.data(),16)&&!p.generation&&!p.seq&&zero(p.body.data(),32);
    if(zero(p.rx.data(),16))return false;
    if(k==Kind::CHALLENGE||k==Kind::CONFIRM||k==Kind::READY)return (k==Kind::READY?bool(p.generation):!p.generation)&&!p.seq&&get(p.body.data(),4)&&zero(p.body.data()+4,28);
    if(!p.generation||!p.seq)return false;
    if(k==Kind::STATE){State s;return state_body(p,s);}
    gp::Frame f{};
    return zero(p.body.data()+28,4)&&gp::decode(p.body.data(),28,gp::Kind::input,sender.data(),sender.data(),uint32_t(get(p.body.data()+4,4)),{4,6},f)==gp::Result::ok&&f.seq==p.seq;
}
bool seal(const Packet& p,Role role,const Mac& sender,const Mac& receiver,const Key& k,Wire& out){
    if(!key_valid(k)||!valid(p,role,sender))return false;
    Wire w{};w[0]=0x7e;w[1]=0xb3;w[2]=1;w[3]=uint8_t(p.kind);std::copy(p.tx.begin(),p.tx.end(),w.begin()+4);std::copy(p.rx.begin(),p.rx.end(),w.begin()+20);put(w.data()+36,p.generation,8);put(w.data()+44,p.seq,4);std::copy(p.body.begin(),p.body.end(),w.begin()+48);
    std::array<uint8_t,16> tag{};if(!hmac_tag(k,sender,receiver,w.data(),tag))return false;std::copy(tag.begin(),tag.end(),w.begin()+80);out=w;return true;
}
bool open(const uint8_t* b,std::size_t n,Role role,const Mac& actual,const Mac& bound,const Mac& receiver,const Key& k,Packet& out){
    if(!b||n!=96||actual!=bound||!key_valid(k)||b[0]!=0x7e||b[1]!=0xb3||b[2]!=1||b[3]<1||b[3]>6)return false;
    std::array<uint8_t,16> tag{};if(!hmac_tag(k,bound,receiver,b,tag)||!tag_equal(tag.data(),b+80))return false;
    Packet p;p.kind=Kind(b[3]);std::copy(b+4,b+20,p.tx.begin());std::copy(b+20,b+36,p.rx.begin());p.generation=get(b+36,8);p.seq=uint32_t(get(b+44,4));std::copy(b+48,b+80,p.body.begin());if(!valid(p,role,bound))return false;out=p;return true;
}
}
