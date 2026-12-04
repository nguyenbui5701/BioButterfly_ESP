#pragma once
#include <array>
#include <cstdint>
#include <cstddef>
#include <limits>
namespace fcl {
// Local adapter instrumentation only; no wire fields and no kernel changes.
enum class ServiceKind : uint8_t { tick, batch, provision, invalidate, clear, fault, restore, count };
struct ServiceClock {
    using Clock = uint32_t (*)(void*);
    Clock read=nullptr; void* ctx=nullptr;
    uint32_t previous=0, max_us=0;
    uint64_t calls=0, over=0, reversals=0;
    std::array<uint64_t,static_cast<std::size_t>(ServiceKind::count)> by_kind{};
    bool seen=false, terminal=false;
    // Enable only after startup. Never reconfigure/reset within a boot.
    bool start(Clock fn,void* arg){if(read||!fn)return false;read=fn;ctx=arg;return true;}
    // False means the caller must perform one direct safe fault tick INSTEAD
    // of the requested kernel call. Count that actual invocation as fault.
    bool enter(ServiceKind kind){
        if(!read)return true;
        const uint32_t now=read(ctx);
        if(seen){const uint32_t d=now-previous;
            if(d>=0x80000000u){bump(reversals);terminal=true;}
            else {if(d>max_us)max_us=d;if(d>10000u){bump(over);terminal=true;}}
        }
        previous=now;seen=true;
        bump(calls);
        const auto index=static_cast<std::size_t>(terminal?ServiceKind::fault:kind);
        if(index>=by_kind.size()){terminal=true;bump(by_kind[static_cast<std::size_t>(ServiceKind::fault)]);}
        else bump(by_kind[index]);
        return !terminal;
    }
private:
    void bump(uint64_t& n){if(n==std::numeric_limits<uint64_t>::max())terminal=true;else ++n;}
};
}
