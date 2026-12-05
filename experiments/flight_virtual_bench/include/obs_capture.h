#pragma once
#include "fc_session.h"
#include "obs_logger.h"
namespace fcl {
// Owner-only capture transaction. Callbacks may enqueue after the locked empty
// snapshot, but cannot admit frames or change trace/counters. No formatting or
// cryptography is performed under the queue lock.
struct CaptureAnchor {
    uint64_t boot=0,id=0,generation=0,received=0,drained=0,accepted=0,stop=0,scheduled=0,sent=0,skipped=0,pause=0,invalid=0;
    uint32_t ms=0,session=0;
    bool write(LogQueue& q,const char* role,const char* edge) const {
        return q.add("FC_OBS_ANCHOR role=%s boot=%016llx id=%llx edge=%s ms=%lx session=%lx gen=%llx counts=%llx,%llx,%llx,%llx,%llx,%llx,%llx,%llx,%llx\n",role,(unsigned long long)boot,(unsigned long long)id,edge,(unsigned long)ms,(unsigned long)session,(unsigned long long)generation,(unsigned long long)received,(unsigned long long)drained,(unsigned long long)accepted,(unsigned long long)stop,(unsigned long long)scheduled,(unsigned long long)sent,(unsigned long long)skipped,(unsigned long long)pause,(unsigned long long)invalid);
    }
};
enum class CaptureResult { deferred, committed, fault };
struct CaptureWindow {
    uint64_t serial=0;bool active=false,used=false;CaptureAnchor first{},last{};
    bool binding(){if(active)return false;used=false;return true;}
    template<class Queue,class Clock,class Trace>
    CaptureResult transact(bool start,Queue& inbox,LogQueue& logs,Trace& trace,CaptureAnchor a,const AuthDiagnostics& auth,Clock clock,const char* role,unsigned reserve){
        if(!a.boot||!a.session||!a.generation||(start?(used||active||serial==UINT64_MAX):(!active||a.boot!=first.boot||a.session!=first.session)))return CaptureResult::fault;
        if(!logs.reserve(reserve,start?4u:2u))return CaptureResult::deferred;
        IngressLedger ingress;
        if(!inbox.empty_boundary(ingress,a.ms,clock))return CaptureResult::deferred;
        if(ingress.dropped||!ingress.accounted(auth,0))return CaptureResult::fault;
        a.received=ingress.received;a.drained=ingress.drained;
        if(start){a.id=++serial;first=a;used=active=true;trace.start();}
        else{a.id=first.id;if(uint32_t(a.ms-first.ms)>25500||a.generation<first.generation)return CaptureResult::fault;last=a;trace.end();active=false;}
        // Same owner operation: trace activation/closure and anchor are committed
        // before the next admission or scheduler operation. ACK is emitted by caller.
        if(!a.write(logs,role,start?"start":"close"))return CaptureResult::fault;
        return CaptureResult::committed;
    }
};
}
