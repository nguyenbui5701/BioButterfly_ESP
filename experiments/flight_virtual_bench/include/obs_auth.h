#pragma once
#include <array>
#include <cstdint>
#include <cstddef>
#include <limits>
namespace fcl {
// Only a successful unchanged open() may call authenticated().
enum class Decision : uint8_t { accepted, stop, closed, nonce, session, generation, duplicate, reverse, epoch, window, kind, kernel, suppressed, count };
struct RejectWitness {
    uint64_t event=0; uint32_t arrival=0, decision_ms=0; uint8_t phase=0, kind=0;
    Decision reason=Decision::closed; std::array<uint8_t,80> prefix{};
};
struct AuthDiagnostics {
    static constexpr std::size_t capacity=64;
    static constexpr std::size_t outcomes=static_cast<std::size_t>(Decision::count);
    uint64_t examined=0, auth_valid=0, open_failed=0, unexamined=0, drop=0;
    std::array<std::array<uint64_t,outcomes>,7> counts{};
    bool saturated=false;
    bool witness_enabled=true; // strict capture default; operational counters still conserved
    using Clock=uint32_t (*)(void*);
    bool set_clock(Clock fn,void* ctx){if(clock_||!fn)return false;clock_=fn;ctx_=ctx;return true;}
    void add_unexamined(std::size_t n){add(unexamined,n);}
    void failed(){add(examined,1);add(open_failed,1);}
    void authenticated(uint8_t kind,Decision why,const uint8_t* prefix,uint32_t arrival,uint32_t now,uint8_t phase){
        const auto d=static_cast<std::size_t>(why);
        if(kind<1||kind>6||d>=outcomes){saturated=true;return;}
        add(examined,1);add(auth_valid,1);add(counts[kind][d],1);
        if(witness_enabled&&(kind==5||kind==6)&&(why==Decision::closed||why==Decision::nonce||why==Decision::session)){
            if(!prefix||size_==capacity){add(drop,1);return;}
            auto& w=records_[(head_+size_)%capacity];w.event=auth_valid;w.arrival=arrival;w.decision_ms=clock_?clock_(ctx_):now;w.phase=phase;w.kind=kind;w.reason=why;
            for(std::size_t i=0;i<w.prefix.size();++i)w.prefix[i]=prefix[i];
            ++size_;
        }
    }
    const RejectWitness* front() const{return size_?&records_[head_]:nullptr;}
    void pop(){if(size_){head_=(head_+1)%capacity;--size_;}}
    std::size_t pending() const{return size_;}
private:
    std::array<RejectWitness,capacity> records_{};
    std::size_t head_=0,size_=0;
    Clock clock_=nullptr; void* ctx_=nullptr;
    void add(uint64_t& a,uint64_t b){if(b>std::numeric_limits<uint64_t>::max()-a){a=std::numeric_limits<uint64_t>::max();saturated=true;}else a+=b;}
};
}
