#pragma once
#include "gp_protocol.h"
#include <Arduino.h>
namespace gp {
constexpr unsigned trace_capacity=512;
struct Record {
    Frame frame{};
    uint16_t raw[4]{};
    uint32_t ms=0, ack_rtt=0;
    char outcome='K';
    bool matched=false;
};
struct Trace {
    Record records[trace_capacity]{};
    unsigned used=0;
    uint32_t overflow=0;
    bool enabled=false;
    void capture(){used=0;overflow=0;enabled=true;}
    Record* add(const Frame& f,uint32_t now,char outcome,const uint16_t* raw=nullptr){
        if(!enabled)return nullptr;
        if(used>=trace_capacity){++overflow;return nullptr;}
        Record& t=records[used++];
        t=Record{};t.frame=f;t.ms=now;t.outcome=outcome;
        if(raw)for(unsigned i=0;i<4;++i)t.raw[i]=raw[i];
        return &t;
    }
    void match(uint32_t seq,uint32_t rtt){
        for(unsigned i=used;i>0;--i)if(records[i-1].frame.seq==seq){
            records[i-1].matched=true;records[i-1].ack_rtt=rtt;break;
        }
    }
    void dump(const char* role)const{
        Serial.printf("TRACE_BEGIN role=%s count=%u overflow=%lu\n",role,used,(unsigned long)overflow);
        for(unsigned i=0;i<used;++i){
            const Record& t=records[i];const Frame& f=t.frame;
            Serial.printf("GP_TRACE role=%s session=%08lX seq=%lu ms=%lu outcome=%c flags=%u axes=%d,%d,%d,%d buttons=%04X raw=%u,%u,%u,%u matched=%u rtt_ms=%lu\n",
                role,(unsigned long)f.session,(unsigned long)f.seq,(unsigned long)t.ms,t.outcome,unsigned(f.flags),
                int(f.axes[0]),int(f.axes[1]),int(f.axes[2]),int(f.axes[3]),unsigned(f.buttons),
                unsigned(t.raw[0]),unsigned(t.raw[1]),unsigned(t.raw[2]),unsigned(t.raw[3]),unsigned(t.matched),(unsigned long)t.ack_rtt);
        }
        Serial.println("TRACE_END");
    }
};
inline void print_frame(const char* role,const char* state,const Frame& f,uint32_t now){
    Serial.printf("GP_LIVE role=%s state=%s ms=%lu session=%08lX seq=%lu flags=%u axes=%d,%d,%d,%d buttons=%04X",
        role,state,(unsigned long)now,(unsigned long)f.session,(unsigned long)f.seq,unsigned(f.flags),
        int(f.axes[0]),int(f.axes[1]),int(f.axes[2]),int(f.axes[3]),unsigned(f.buttons));
}
}
