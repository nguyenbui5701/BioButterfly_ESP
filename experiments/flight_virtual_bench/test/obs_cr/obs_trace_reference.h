#pragma once
#include "fc_link.h"
#include "obs_logger.h"
namespace fcl {
struct OriginalTraceRecord {uint64_t slot=0;uint32_t count=0,ms=0;char outcome='K';Wire wire{};};
// Single owner. The target and native capture fixture use identical storage,
// record admission, dump framing and bounded serialization.
struct OriginalTrace {
    OriginalTraceRecord records[512]{};unsigned size=0,read=0;bool active=false,overflow=false,dumping=false;
    LogQueue& logs;const char* role;
    OriginalTrace(LogQueue& q,const char* r):logs(q),role(r){}
    void start(){size=read=0;overflow=false;active=true;dumping=false;}
    void end(){active=false;}
    void add(uint64_t slot,uint32_t count,uint32_t ms,char outcome,const Wire* w=nullptr){if(!active)return;if(size==512){overflow=true;active=false;return;}auto& r=records[size++];r.slot=slot;r.count=count;r.ms=ms;r.outcome=outcome;r.wire=w?*w:Wire{};}
    void dump(){if(!active){read=0;dumping=true;logs.add("FC_TRACE_BEGIN role=%s count=%u overflow=%u\n",role,size,unsigned(overflow));}}
    void pump(){if(!dumping||logs.count>=12)return;if(read==size){logs.add("FC_TRACE_END role=%s count=%u overflow=%u\n",role,size,unsigned(overflow));dumping=false;return;}const auto& r=records[read++];char hex[161]{};static const char digits[]="0123456789abcdef";if(r.outcome=='S'||r.outcome=='R'||r.outcome=='B'){for(unsigned j=0;j<80;++j){hex[2*j]=digits[r.wire[j]>>4];hex[2*j+1]=digits[r.wire[j]&15];}}logs.add("FC_TRACE role=%s slot=%llu count=%lu ms=%lu outcome=%c prefix=%s\n",role,(unsigned long long)r.slot,(unsigned long)r.count,(unsigned long)r.ms,r.outcome,hex);}
};
}
