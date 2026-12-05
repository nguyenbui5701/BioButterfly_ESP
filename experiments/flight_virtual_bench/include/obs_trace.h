#pragma once
#include "fc_link.h"
#include "obs_logger.h"
namespace fcl {
// One owner, fixed static storage. Only the exact 80-byte evidence prefix is
// required by FC_TRACE. The nonce pair is invariant within a valid capture.
// A first pair violation is retained exactly, then capture fails closed using
// the existing overflow/fault path; never reconstruct from endpoint state.
struct Trace {
    static constexpr unsigned capacity=512;
    unsigned size=0,read=0;bool active=false,overflow=false,dumping=false;
    LogQueue& logs;const char* role;
    Trace(LogQueue& q,const char* r):logs(q),role(r){}
    void start(){size=read=0;overflow=false;active=true;dumping=false;pair_set_=false;mismatch_at_=capacity;}
    void end(){active=false;}
    char outcome_at(unsigned i) const{return outcomes_[i];}
    uint8_t prefix_byte(unsigned i,unsigned j) const{
        if(j<4)return tails_[i][j];
        if(j<36)return (i==mismatch_at_?mismatch_pair_:pair_)[j-4];
        return tails_[i][j-32];
    }
    void add(uint64_t slot,uint32_t count,uint32_t ms,char outcome,const Wire* w=nullptr){
        if(!active)return;
        if(size==capacity){overflow=true;active=false;return;}
        const unsigned i=size;slots_[i]=slot;counts_[i]=count;times_[i]=ms;outcomes_[i]=outcome;
        if(has_prefix(outcome)){
            bool mismatch=false;
            for(unsigned j=0;j<32;++j){const uint8_t v=w?(*w)[j+4]:0;if(!pair_set_)pair_[j]=v;else if(pair_[j]!=v)mismatch=true;}
            pair_set_=true;
            if(mismatch){mismatch_at_=i;for(unsigned j=0;j<32;++j)mismatch_pair_[j]=w?(*w)[j+4]:0;}
            for(unsigned j=0;j<4;++j)tails_[i][j]=w?(*w)[j]:0;
            for(unsigned j=36;j<80;++j)tails_[i][j-32]=w?(*w)[j]:0;
            if(mismatch||!w){overflow=true;active=false;}
        }
        ++size;
    }
    void dump(){if(!active){read=0;dumping=true;logs.add("FC_TRACE_BEGIN role=%s count=%u overflow=%u\n",role,size,unsigned(overflow));}}
    void pump(){if(!dumping||logs.count>=12)return;if(read==size){logs.add("FC_TRACE_END role=%s count=%u overflow=%u\n",role,size,unsigned(overflow));dumping=false;return;}const unsigned i=read++;char hex[161]{};static const char digits[]="0123456789abcdef";if(has_prefix(outcomes_[i])){for(unsigned j=0;j<80;++j){const uint8_t v=prefix_byte(i,j);hex[2*j]=digits[v>>4];hex[2*j+1]=digits[v&15];}}logs.add("FC_TRACE role=%s slot=%llu count=%lu ms=%lu outcome=%c prefix=%s\n",role,(unsigned long long)slots_[i],(unsigned long)counts_[i],(unsigned long)times_[i],outcomes_[i],hex);}
private:
    static bool has_prefix(char o){return o=='S'||o=='R'||o=='B';}
    uint64_t slots_[capacity]{};
    uint32_t counts_[capacity]{},times_[capacity]{};
    char outcomes_[capacity]{};
    uint8_t tails_[capacity][48]{};
    uint8_t pair_[32]{},mismatch_pair_[32]{};
    unsigned mismatch_at_=capacity;bool pair_set_=false;
};
static_assert(Trace::capacity==512,"MEM1 trace capacity must remain 512");
static_assert(sizeof(uint64_t)==8&&sizeof(uint32_t)==4&&sizeof(Wire)==96,"MEM1 wire/metadata width");
static_assert(sizeof(Trace)<=33408,"MEM1 static trace budget");
}
