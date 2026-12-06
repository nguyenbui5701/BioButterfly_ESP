// Host-only dual-role linked storage differential. Synthetic keys and clock.
#include "obs_capture.h"
#include "obs_trace.h"
#include "obs_trace_reference.h"
#include <cassert>
#include <cstdio>
#include <functional>
#include <string>
using namespace fcl;
#ifdef MEM1_REFERENCE
using Store=OriginalTrace;
static char outcome(const Store& t,unsigned i){return t.records[i].outcome;}
static uint8_t byte(const Store& t,unsigned i,unsigned j){return t.records[i].wire[j];}
#else
using Store=Trace;
static char outcome(const Store& t,unsigned i){return t.outcome_at(i);}
static uint8_t byte(const Store& t,unsigned i,unsigned j){return t.prefix_byte(i,j);}
#endif
struct Lock {bool held=false;void lock(){assert(!held);held=true;}void unlock(){assert(held);held=false;}};
struct UART {int room=11;unsigned limit=11;std::string out;int availableForWrite(){return room;}std::size_t write(const uint8_t* p,std::size_t n){assert(n<=64&&n<=unsigned(room));auto k=std::min<std::size_t>(n,limit);out.append(reinterpret_cast<const char*>(p),k);return k;}};
struct Random {uint8_t n;explicit Random(uint8_t v):n(v){}static bool fill(void* p,uint8_t* b,std::size_t len){auto& e=*static_cast<Random*>(p);if(len==4){put(b,0x12345678,4);return true;}for(std::size_t i=0;i<len;++i)b[i]=uint8_t(e.n+i);++e.n;return true;}Entropy get(){return {fill,this};}};
struct HookTrace {Store& trace;std::function<void()> start_hook,end_hook;explicit HookTrace(Store& t):trace(t){}void start(){if(start_hook)start_hook();trace.start();}void end(){if(end_hook)end_hook();trace.end();}};
struct Load {
    Mac tm={{2,1,2,3,4,5}},rm={{2,1,2,3,4,6}};Key key{};Random a{16},b{64};
    Tx tx;Rx rx;Lock tl,rl;Inbox<Lock> ti{tl},ri{rl};LogQueue tq,rq;Store tt{tq,"TX"},rt{rq,"RX"};HookTrace hook{rt};CaptureWindow tc,rc;Slots slots;SendGate gate;UART tu,ru;
    uint32_t ms=0xfffff000u,us=0xfffff000u;uint64_t sent=0,skipped=0;unsigned stops=0,groups=0,live=0;std::array<Queued,queue_max> batch{};
    static Key fixture_key(){Key k{};for(unsigned i=0;i<k.size();++i)k[i]=uint8_t(i+1);return k;}
    Load():key(fixture_key()),tx(tm,rm,key,a.get()),rx(tm,rm,key,b.get()){}
    static uint32_t micro(void* p){return static_cast<Load*>(p)->us;}
    uint32_t rx_clock(){assert(rl.held);return ms;}uint32_t tx_clock(){assert(tl.held);return ms;}
    void push_rx(const Wire& w){assert(ri.push(w.data(),w.size(),tm,[&](){return rx_clock();}));}
    void push_tx(const Wire& w){assert(ti.push(w.data(),w.size(),rm,[&](){return tx_clock();}));}
    void step_rx(){bool over=false;auto n=ri.drain(batch,over);assert(!over);auto r=rx.step(ms,batch.data(),n,false);ri.publish(rx.stamp());if(r.response.present)push_tx(r.response.wire);
        if(r.stop){++stops;assert(!rx.snapshot().enable);rt.add(get(r.stop_wire.data()+44,4),1,ms-r.stop_latency,'B',&r.stop_wire);assert(rq.add("STOP %u\n",stops));}
        for(std::size_t i=0;i<r.count;++i){const auto& v=r.accepted[i];rt.add(v.seq,1,v.ms,'R',&v.wire);}std::size_t pending=0;auto d=ri.ingress(pending);assert(d.accounted(rx.diagnostics(),pending));}
    void step_tx(){bool over=false;auto n=ti.drain(batch,over);assert(!over);tx.tick(ms);for(std::size_t i=0;i<n;++i){Response out;const auto& p=batch[i];tx.receive(ms,p.ms,p.wire.data(),p.length,p.source,out);if(out.present)push_rx(out.wire);}std::size_t pending=0;auto d=ti.ingress(pending);assert(d.accounted(tx.diagnostics(),pending));}
    void state(){Wire w;assert(rx.telemetry(ms,w));push_tx(w);}
    void advance(){++ms;us+=1000;}
    void service(){step_rx();step_tx();assert(!rx.service_clock().terminal);}
    CaptureAnchor values(bool is_tx){CaptureAnchor v;v.boot=is_tx?1:2;v.session=is_tx?tx.session():rx.state().session;v.generation=is_tx?tx.generation():rx.state().generation;auto& d=is_tx?tx.diagnostics():rx.diagnostics();unsigned k=is_tx?6:5;v.accepted=d.counts[k][unsigned(Decision::accepted)];v.stop=d.counts[k][unsigned(Decision::stop)];if(is_tx){v.scheduled=slots.scheduled;v.sent=sent;v.skipped=skipped;}return v;}
    CaptureResult anchor_tx(bool start){return tc.transact(start,ti,tq,tt,values(true),tx.diagnostics(),[&](){return tx_clock();},"TX",start?2:5);}
    CaptureResult anchor_rx(bool start){return rc.transact(start,ri,rq,hook,values(false),rx.diagnostics(),[&](){return rx_clock();},"RX",start?2:5);}
    bool make(uint16_t bits,Wire& w){gp::Frame f{};f.kind=gp::Kind::input;f.axis_count=4;f.button_count=6;f.flags=3;f.buttons=bits;return tx.control(ms,f,w);}
    void write_slot(bool stop,Wire* held=nullptr){auto before=slots.scheduled;assert(slots.due(ms));auto n=slots.scheduled-before;if(n>1){tt.add(before+1,uint32_t(n-1),ms,'K');skipped+=n-1;}Wire w;if(make(stop?8:0,w)){assert(gate.start(ms));++sent;tt.add(slots.scheduled,1,ms,'S',&w);if(held)*held=w;else push_rx(w);}else{assert(!stop&&!held);++skipped;tt.add(slots.scheduled,1,ms,'K');}}
    void pressure(unsigned t,bool& status,bool& heartbeat){
        if(t%2000==0)status=true;
        if(t%200==0)heartbeat=true;
        if(heartbeat&&rq.begin_group(3,5)){for(unsigned i=0;i<3;++i)assert(rq.add("LIVE %0140u\n",i));assert(rq.commit_group());heartbeat=false;++live;}
        if(status&&rq.begin_group(12,4)){for(unsigned i=0;i<12;++i)assert(rq.add("STATUS %0280u\n",i));assert(rq.commit_group());status=false;++groups;}
        ru.room=tu.room=(t%2000<60)?0:11;ru.limit=tu.limit=(t%11==0)?3:11;rq.pump(ru);tq.pump(tu);assert(!rq.fault&&!tq.fault);
    }
    void run(bool duplicate_stop){
        assert(rx.start_service_clock(micro,this));Wire w;assert(rx.begin(ms,true)&&tx.begin(ms,true,w));ri.publish(rx.stamp());push_rx(w);
        service();advance();service();assert(rx.phase()==Phase::ready&&tx.phase()==Phase::ready);state();step_tx();
        slots.start(ms);Wire leading;write_slot(false,&leading);assert(gate.complete(true));hook.start_hook=[&](){assert(!rl.held);push_rx(leading);};
        assert(anchor_rx(true)==CaptureResult::committed);hook.start_hook={};assert(anchor_tx(true)==CaptureResult::committed);
        bool status=false,heartbeat=false;Wire last{};bool held=false;unsigned tick=0;
        for(;tick<10200;++tick){advance();if(gate.busy)assert(gate.complete(true));service();
            if(tick%50==0){state();step_tx();}
            if(!held&&uint32_t(ms-slots.next)<0x80000000u){const bool final=slots.scheduled==201;write_slot(slots.scheduled==51||final,final?&last:nullptr);if(final)held=true;}
            pressure(tick,status,heartbeat);if(held&&!gate.busy)break;
        }
        assert(held&&!gate.busy&&slots.scheduled==202);assert(anchor_tx(false)==CaptureResult::committed);tx.end();
        push_rx(last);assert(anchor_rx(false)==CaptureResult::deferred);advance();step_rx();assert(stops==2);
        // Authenticated duplicate STOP from an older generation must still stop,
        // and its original bytes must be retained in the closing capture.
        assert(get(last.data()+36,8)<rx.state().generation);if(duplicate_stop){push_rx(last);advance();step_rx();assert(stops==3&&!rx.snapshot().enable);}
        hook.end_hook=[&](){assert(!rl.held);push_rx(last);};
        while(rq.count>9){advance();step_rx();rq.pump(ru);}
        assert(anchor_rx(false)==CaptureResult::committed);hook.end_hook={};assert(rx.end(ms));ri.publish(rx.stamp());advance();step_rx();
        assert(!rx.snapshot().enable&&rx.state().session==0&&stops==2+unsigned(duplicate_stop));
        assert(tc.last.scheduled-tc.first.scheduled==201&&tc.last.sent-tc.first.sent>=191);
        assert(tc.last.sent-tc.first.sent+tc.last.skipped-tc.first.skipped==201);
        assert(rc.last.accepted-rc.first.accepted+rc.last.stop-rc.first.stop==rt.size&&rc.last.stop-rc.first.stop==2+unsigned(duplicate_stop));
        assert(rt.size==tc.last.sent-tc.first.sent+1+unsigned(duplicate_stop)&&tt.size==201&&!tt.overflow&&!rt.overflow);
        for(unsigned j=0;j<80;++j)assert(byte(rt,0,j)==leading[j]);
        unsigned match=1;for(unsigned i=0;i<tt.size;++i)if(outcome(tt,i)=='S'){
            assert(match<rt.size);for(unsigned j=0;j<80;++j)assert(byte(tt,i,j)==byte(rt,match,j));++match;
        }
        assert(match+unsigned(duplicate_stop)==rt.size);if(duplicate_stop){assert(outcome(rt,match)=='B');for(unsigned j=0;j<80;++j)assert(byte(rt,match,j)==last[j]);}
        std::size_t remaining=0;const auto late=ri.ingress(remaining);
        assert(!remaining&&late.drained==rc.last.drained+1&&rx.diagnostics().counts[5][unsigned(Decision::closed)]==1);
        assert(rc.last.drained==rc.last.received&&tc.last.drained==tc.last.received&&rq.zero&&rq.partial&&rq.deferred&&groups>=4&&live>=45);
        tt.dump();rt.dump();for(unsigned i=0;(tt.dumping||rt.dumping||tq.count||rq.count)&&i<30000;++i){advance();step_rx();tt.pump();rt.pump();tu.room=ru.room=64;tu.limit=ru.limit=64;tq.pump(tu);rq.pump(ru);assert(!tq.fault&&!rq.fault);}
        assert(!tt.dumping&&!rt.dumping&&!tq.count&&!rq.count&&rx.service_clock().max_us<=1000&&!rx.service_clock().terminal);
        std::puts("MEM1_LINKED_TX_BEGIN");std::fputs(tu.out.c_str(),stdout);std::puts("MEM1_LINKED_TX_END");
        std::puts("MEM1_LINKED_RX_BEGIN");std::fputs(ru.out.c_str(),stdout);std::puts("MEM1_LINKED_RX_END");
        std::printf("MEM1_LINKED_LOAD_PASS slots=%llu tx_trace=%u rx_trace=%u stop=%u status=%u live=%u zero=%llu partial=%llu deferred=%llu service=%llu max_us=%u\n",(unsigned long long)(tc.last.scheduled-tc.first.scheduled),tt.size,rt.size,stops,groups,live,(unsigned long long)rq.zero,(unsigned long long)rq.partial,(unsigned long long)rq.deferred,(unsigned long long)rx.service_clock().calls,rx.service_clock().max_us);
    }
};
int main(int argc,char**){assert(argc==1||argc==2);Load l;l.run(argc==2);}
