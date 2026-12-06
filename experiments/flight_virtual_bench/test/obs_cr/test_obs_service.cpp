#include "obs_service.h"
#include <cassert>
#include <cstdio>
using namespace fcl;
uint32_t now(void* p){return *static_cast<uint32_t*>(p);}
int main(){
    for(uint32_t gap: {9999u,10000u,10001u}){
        ServiceClock c;uint32_t t=0;assert(c.start(now,&t));assert(!c.start(now,&t));
        assert(c.enter(ServiceKind::tick));t+=gap;
        assert(c.enter(ServiceKind::batch)==(gap<=10000));assert(c.max_us==gap);
        assert(c.over==(gap>10000));assert(c.calls==2);
        assert(c.by_kind[static_cast<size_t>(gap<=10000?ServiceKind::batch:ServiceKind::fault)]==1);
        ++t;assert(c.enter(ServiceKind::provision)==(gap<=10000));
    }
    ServiceClock wrap;uint32_t t=0xfffffff0u;assert(wrap.start(now,&t));assert(wrap.enter(ServiceKind::tick));t=20;assert(wrap.enter(ServiceKind::batch));assert(wrap.max_us==36);--t;assert(!wrap.enter(ServiceKind::clear));assert(wrap.reversals==1);assert(wrap.terminal);
    ServiceClock disabled;assert(disabled.enter(ServiceKind::tick));assert(disabled.calls==0);
    ServiceClock all;t=0;assert(all.start(now,&t));for(size_t i=0;i<static_cast<size_t>(ServiceKind::count);++i){assert(all.enter(static_cast<ServiceKind>(i)));++t;assert(all.by_kind[i]==1);}assert(all.calls==7);
    std::puts("OBS_SERVICE focused native: boundary 9999/10000/10001, wrap/reversal, terminal, disabled, call-kind accounting PASS");
}
