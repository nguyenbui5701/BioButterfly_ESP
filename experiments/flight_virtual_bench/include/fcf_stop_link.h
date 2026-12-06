#pragma once
#include <cstdint>
namespace fcf {
// Session retention only. Never supplies the kernel's CONTROL freshness.
struct StopLinkProof {
    uint32_t seq=0,arrival=0;
    void reset(){seq=arrival=0;}
    bool observe(uint32_t now,uint32_t at,uint32_t incoming,uint32_t last_control,bool eligible,uint32_t max_age){
        if(!eligible||!incoming||incoming<=seq||incoming<=last_control||uint32_t(now-at)>max_age)return false;
        seq=incoming;arrival=at;return true;
    }
    bool recent(uint32_t now,uint32_t limit) const{return seq&&uint32_t(now-arrival)<limit;}
};
}
