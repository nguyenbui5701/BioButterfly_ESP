#pragma once
#include "obs_auth.h"
#include <cstdint>
#include <cstddef>
namespace fcl {
// Inbox owns this ledger under the existing callback/drain lock. No crypto,
// formatting, allocation or new lock in the receive callback.
struct IngressLedger {
    uint64_t received=0,enqueued=0,dropped=0,drained=0;
    bool saturated=false;
    void arrival(bool queued){bump(received,1);bump(queued?enqueued:dropped,1);}
    void drain(std::size_t n){bump(drained,n);}
    bool conserved(std::size_t pending) const{
        return !saturated&&received>=dropped&&received-dropped==enqueued&&enqueued>=drained&&enqueued-drained==pending;
    }
    bool accounted(const AuthDiagnostics& a,std::size_t pending) const{
        if(!conserved(pending)||a.saturated||a.examined>drained||drained-a.examined!=a.unexamined||a.examined<a.open_failed||a.examined-a.open_failed!=a.auth_valid)return false;
        uint64_t left=a.auth_valid;
        for(const auto& row:a.counts)for(auto n:row){if(n>left)return false;left-=n;}
        return left==0;
    }
private:
    void bump(uint64_t& n,uint64_t v){if(v>UINT64_MAX-n){n=UINT64_MAX;saturated=true;}else n+=v;}
};
}
