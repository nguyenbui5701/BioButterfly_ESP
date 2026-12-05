#include "obs_auth.h"
#include <cassert>
#include <cstdio>
using namespace fcl;
uint32_t clock_ms(void* p){return *static_cast<uint32_t*>(p);}
int main(){
    AuthDiagnostics a;uint8_t bytes[96]{};bytes[79]=123;bytes[80]=222;
    a.failed();a.add_unexamined(3);a.authenticated(5,Decision::stop,bytes,1,2,3);a.authenticated(6,Decision::closed,bytes,4,5,0);
    assert(a.examined==3&&a.auth_valid==2&&a.open_failed==1&&a.unexamined==3);
    assert(a.counts[5][static_cast<size_t>(Decision::stop)]==1);
    assert(a.pending()==1&&a.front()->prefix.size()==80&&a.front()->prefix[79]==123&&a.front()->event==2&&a.front()->arrival==4&&a.front()->decision_ms==5);
    a.pop();assert(!a.front());
    uint32_t actual=71;assert(a.set_clock(clock_ms,&actual));assert(!a.set_clock(clock_ms,&actual));
    for(size_t i=0;i<AuthDiagnostics::capacity;++i)a.authenticated(5,Decision::nonce,bytes,0,0,3);
    a.authenticated(5,Decision::nonce,bytes,0,0,3);assert(a.pending()==64&&a.drop==1);assert(a.front()->event==3&&a.front()->decision_ms==71);
    uint64_t sum=0;for(auto& row:a.counts)for(auto v:row)sum+=v;assert(sum==a.auth_valid);
    a.unexamined=UINT64_MAX;a.add_unexamined(1);assert(a.saturated&&a.unexamined==UINT64_MAX);
    std::puts("OBS_AUTH focused native: counts, STOP/closed separation, prefix length, bounded ring, drop/saturation PASS");
}
