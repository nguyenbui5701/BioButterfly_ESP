#include "obs_logger.h"
#include "fc_session.h"
#include "obs_service.h"
#include <cassert>
#include <string>
#include <cstdio>
using namespace fcl;
struct UART {int room=64;unsigned limit=64;std::string out;uint64_t writes=0;
    int availableForWrite(){return room;}
    size_t write(const uint8_t* p,size_t n){++writes;assert(n<=64&&int(n)<=room);n=std::min<size_t>(limit,n);out.append(reinterpret_cast<const char*>(p),n);return n;}
};
struct Lock {bool held=false;void lock(){assert(!held);held=true;}void unlock(){assert(held);held=false;}};
static uint32_t read_clock(void* p){return *static_cast<uint32_t*>(p);}
static void record(LogQueue& q,std::string& expected,const std::string& s){assert(q.add("%s",s.c_str()));expected+=s;}
int main(){
    Lock lock;Inbox<Lock> inbox(lock);Wire w{};Mac mac{};std::array<Queued,queue_max> batch{};std::size_t pending=0;bool overflow=false;
    for(unsigned i=0;i<32;++i){w[0]=uint8_t(i);assert(inbox.push(w.data(),w.size(),mac,[&](){assert(lock.held);return i;}));}
    assert(!inbox.push(w.data(),w.size(),mac,[]{return 33u;}));auto snap=inbox.ingress(pending);assert(snap.conserved(pending)&&pending==32&&snap.dropped==1);
    assert(inbox.drain(batch,overflow)==32&&overflow);for(unsigned i=0;i<32;++i)assert(batch[i].wire[0]==i&&batch[i].ms==i);
    snap=inbox.ingress(pending);assert(snap.conserved(pending)&&pending==0&&snap.drained==32);
    IngressLedger ledger;AuthDiagnostics a;uint8_t prefix[80]{};
    for(unsigned i=0;i<32;++i)ledger.arrival(true);
    ledger.arrival(false);assert(ledger.conserved(32)&&ledger.dropped==1);
    ledger.drain(32);for(unsigned i=0;i<15;++i)a.failed();for(unsigned i=0;i<8;++i)a.authenticated(5,Decision::accepted,prefix,0,0,3);
    a.authenticated(5,Decision::stop,prefix,0,0,3);a.authenticated(5,Decision::suppressed,prefix,0,0,3);a.add_unexamined(7);
    assert(ledger.accounted(a,0)&&snap.accounted(a,0));++a.counts[5][0];assert(!ledger.accounted(a,0));--a.counts[5][0];++a.unexamined;assert(!ledger.accounted(a,0));--a.unexamined;
    ledger.arrival(true);assert(ledger.accounted(a,1));ledger.drain(1);assert(!ledger.accounted(a,0));a.add_unexamined(1);assert(ledger.accounted(a,0));
    ledger.received=UINT64_MAX;ledger.arrival(true);assert(ledger.saturated&&!ledger.accounted(a,0));
    LogQueue q;UART u;ServiceClock clock;uint32_t now=0;assert(clock.start(read_clock,&now));std::string expected;unsigned groups=0,heartbeats=0,safety=0;
    // 20 simulated seconds, 1ms service tick, sustained 115200-baud-like
    // 11 bytes/ms writer, periodic zero/partial writes and 60ms stall bursts.
    // This is a deterministic host schedule, NOT a measured target deadline.
    bool status=false,live=false;
    for(unsigned t=0;t<20000;++t){now+=1000;assert(clock.enter(ServiceKind::tick));
        if(t%100==1){record(q,expected,"SAFE "+std::to_string(t)+"\n");++safety;}
        if(t%200==0)live=true;
        if(live&&q.begin_group(3,5)){for(int j=0;j<3;++j)record(q,expected,"LIVE "+std::to_string(t)+" "+std::string(110,'x')+"\n");assert(q.commit_group());live=false;++heartbeats;}
        if(t%1000==0)status=true;
        if(status&&q.begin_group(12,4)){for(int j=0;j<12;++j)record(q,expected,"STATUS "+std::to_string(t)+" "+std::to_string(j)+" "+std::string(80,'s')+"\n");assert(q.commit_group());status=false;++groups;}
        u.room=(t%1000<60)?0:11;u.limit=(t%7==0)?3:11;q.pump(u);assert(!q.fault&&q.count<=16);
    }
    u.room=64;u.limit=64;while(q.count)q.pump(u);assert(u.out==expected&&groups==20&&heartbeats==100&&safety==200&&!q.lost&&q.zero&&q.partial&&q.deferred&&clock.calls==20000&&clock.max_us==1000);
    // Near maximum record widths at a sustainable nominal cadence; the
    // safety marker is still admitted ahead of status/live groups.
    LogQueue wide;UART wu;std::string we;unsigned wg=0,wl=0,ws=0;bool wd=false,wh=false;
    for(unsigned t=0;t<20000;++t){
        if(t%100==1){record(wide,we,std::string(140,'!')+"\n");++ws;}
        if(t%200==0)wh=true;
        if(wh&&wide.begin_group(3,5)){for(int j=0;j<3;++j)record(wide,we,std::string(318,'h')+"\n");assert(wide.commit_group());wh=false;++wl;}
        if(t%2000==0)wd=true;
        if(wd&&wide.begin_group(12,4)){for(int j=0;j<12;++j)record(wide,we,std::string(318,'d')+"\n");assert(wide.commit_group());wd=false;++wg;}
        wu.room=(t%2000<60)?0:11;wu.limit=(t%11==0)?3:11;wide.pump(wu);assert(!wide.fault&&wide.count<=16);
    }
    wu.room=64;wu.limit=64;while(wide.count)wide.pump(wu);assert(wu.out==we&&wg==10&&wl==100&&ws==200&&!wide.lost&&wide.zero&&wide.partial&&wide.deferred);
    std::printf("OBS_R6_WIDE_PASS status=%u live=%u safety=%u high=%u bytes=%zu\n",wg,wl,ws,wide.high,wu.out.size());
    LogQueue full;for(unsigned i=0;i<5;++i)assert(full.add("s\n"));assert(!full.begin_group(12,4)&&!full.fault&&full.deferred==1);for(unsigned i=5;i<16;++i)assert(full.add("s\n"));assert(!full.add("overflow\n")&&full.fault&&full.lost==1);
    std::printf("OBS_R6_COMPONENT_PASS ingress conservation, saturation, status=%u live=%u safety=%u service=%llu zero=%llu partial=%llu deferred=%llu high=%u\n",groups,heartbeats,safety,(unsigned long long)clock.calls,(unsigned long long)q.zero,(unsigned long long)q.partial,(unsigned long long)q.deferred,q.high);
}
