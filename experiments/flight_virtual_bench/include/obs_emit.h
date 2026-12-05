#pragma once
#include <array>
#include <cstdint>
#include <cstddef>
namespace fcl {
// Explicit diagnostic-only witness window. Capture successful callback evidence
// for one in-flight send, no radio calls or retries. Tag bytes never copied.
struct EmissionWitness {uint64_t id=0;uint32_t sent_ms=0,mac_ms=0;std::array<uint8_t,80> prefix{};};
struct EmissionTrace {
    static constexpr std::size_t capacity=64;
    bool active=false,overflow=false,pending=false;
    uint64_t total=0;
    bool start(){if(active||pending||size_||overflow)return false;active=true;return true;}
    void stop(){active=false;}
    bool sent(const uint8_t* w,uint32_t now){if(!active)return true;if(!w||pending){overflow=true;active=false;return false;}inflight_.sent_ms=now;for(std::size_t i=0;i<80;++i)inflight_.prefix[i]=w[i];pending=true;return true;}
    void cancel(){pending=false;active=false;}
    void complete(uint32_t now){if(!pending)return;pending=false;if(size_==capacity||total==UINT64_MAX){overflow=true;active=false;return;}inflight_.id=++total;inflight_.mac_ms=now;records_[(head_+size_)%capacity]=inflight_;++size_;}
    const EmissionWitness* front()const{return size_?&records_[head_]:nullptr;}
    void pop(){if(size_){head_=(head_+1)%capacity;--size_;}}
    std::size_t size()const{return size_;}
private:
    EmissionWitness inflight_{};std::array<EmissionWitness,capacity> records_{};std::size_t head_=0,size_=0;
};
}
