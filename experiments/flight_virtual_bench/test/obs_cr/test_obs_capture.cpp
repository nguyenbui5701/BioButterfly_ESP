#include "obs_capture.h"
#include "obs_trace.h"
#include <cassert>
#include <cstdio>
#include <string>
using namespace fcl;
struct Lock {bool held=false;void lock(){assert(!held);held=true;}void unlock(){assert(held);held=false;}};
struct UART {int room=0;std::string out;int availableForWrite(){return room;}std::size_t write(const uint8_t* p,std::size_t n){assert(n<=64);auto k=std::min<std::size_t>(n,3);out.append(reinterpret_cast<const char*>(p),k);return k;}};
struct EntropyFixture {uint8_t n;explicit EntropyFixture(uint8_t v):n(v){}static bool fill(void* p,uint8_t* b,std::size_t len){auto& e=*static_cast<EntropyFixture*>(p);if(len==4){put(b,0x12345678,4);return true;}for(std::size_t i=0;i<len;++i)b[i]=uint8_t(e.n+i);++e.n;return true;}Entropy get(){return {fill,this};}};
static gp::Frame input(uint16_t bits=0){gp::Frame f{};f.kind=gp::Kind::input;f.axis_count=4;f.button_count=6;f.flags=3;f.buttons=bits;return f;}
static void linked_capture(){
    Mac tx={{2,1,2,3,4,5}},rx={{2,1,2,3,4,6}};Key key{};for(unsigned i=0;i<32;++i)key[i]=uint8_t(i+1);EntropyFixture a(16),b(64);Tx t(tx,rx,key,a.get());Rx r(tx,rx,key,b.get());Lock lock;Inbox<Lock> inbox(lock);LogQueue q;Trace trace(q,"RX");CaptureWindow capture;UART uart;uart.room=64;uint32_t ms=100;
    auto clock=[&](){assert(lock.held);return ms;};
    auto push=[&](const Wire& w){assert(inbox.push(w.data(),w.size(),tx,clock));};
    auto drain=[&](){std::array<Queued,queue_max> batch{};bool over=false;auto n=inbox.drain(batch,over);assert(!over);auto report=r.step(ms,batch.data(),n,false);inbox.publish(r.stamp());if(report.stop)trace.add(get(report.stop_wire.data()+44,4),1,ms-report.stop_latency,'B',&report.stop_wire);for(std::size_t i=0;i<report.count;++i){const auto& v=report.accepted[i];trace.add(v.seq,1,v.ms,'R',&v.wire);}return report;};
    auto refresh=[&](){Wire w;Response res;assert(r.telemetry(ms,w));assert(t.receive(ms,w.data(),w.size(),rx,res)&&!res.present);};
    auto values=[&](){CaptureAnchor v;v.boot=0x123;v.session=r.state().session;v.generation=r.state().generation;const auto& c=r.diagnostics().counts[5];v.accepted=c[unsigned(Decision::accepted)];v.stop=c[unsigned(Decision::stop)];return v;};
    auto anchor=[&](bool start){return capture.transact(start,inbox,q,trace,values(),r.diagnostics(),clock,"RX",2);};
    Wire w;Response res;assert(r.begin(ms,true)&&t.begin(ms,true,w));push(w);auto h=drain();assert(h.response.present&&t.receive(ms,h.response.wire.data(),96,rx,res)&&res.present);push(res.wire);h=drain();assert(h.response.present&&t.receive(ms,h.response.wire.data(),96,rx,res));refresh();
    // Before start, an actual authenticated CONTROL is in the pending queue.
    assert(t.control(ms,input(),w));push(w);assert(anchor(true)==CaptureResult::deferred);assert(drain().count==1);assert(anchor(true)==CaptureResult::committed&&capture.first.accepted==1);
    ++ms;assert(t.control(ms,input(),w));push(w);assert(drain().count==1);refresh();
    ++ms;Wire ordinary,stop;assert(t.control(ms,input(),ordinary)&&t.control(ms,input(8),stop));push(ordinary);push(stop);auto s=drain();assert(s.stop&&!s.count&&!r.snapshot().enable);assert(trace.size==2);
    // Pending STOP at close must not be dropped/retimestamped.
    ++ms;push(stop);assert(anchor(false)==CaptureResult::deferred);s=drain();assert(s.stop&&!s.count);assert(anchor(false)==CaptureResult::committed&&trace.size==3&&capture.last.accepted-capture.first.accepted==1&&capture.last.stop-capture.first.stop==2);assert(r.end(ms));inbox.publish(r.stamp());
    ++ms;push(stop);assert(!drain().stop&&trace.size==3);trace.dump();while(q.count||trace.dumping){trace.pump();q.pump(uart);}
    std::puts("B1_ACTUAL_LINKED_GRAMMAR_BEGIN");std::fputs(uart.out.c_str(),stdout);std::puts("B1_ACTUAL_LINKED_GRAMMAR_END");
}
int main(){
    Lock l;Inbox<Lock> inbox(l);LogQueue q;Trace tr(q,"RX");CaptureWindow cap;AuthDiagnostics auth;Wire w{};Mac mac{};std::array<Queued,queue_max> batch{};bool overflow=false;uint32_t ms=0xfffffff0;
    CaptureAnchor a;a.boot=1;a.session=3;a.generation=4;
    auto clock=[&](){assert(l.held);return ms;};
    // A callback before the boundary must be processed normally, not discarded.
    assert(inbox.push(w.data(),w.size(),mac,clock));
    assert(cap.transact(true,inbox,q,tr,a,auth,clock,"RX",2)==CaptureResult::deferred&&!tr.active);
    assert(inbox.drain(batch,overflow)==1&&!overflow);auth.authenticated(5,Decision::accepted,w.data(),ms,ms,3);tr.add(1,1,ms,'R',&w);a.accepted=1;
    for(unsigned i=0;i<15;++i)assert(q.add("backpressure\n"));
    assert(cap.transact(true,inbox,q,tr,a,auth,clock,"RX",2)==CaptureResult::deferred&&!tr.active);
    UART uart;q.pump(uart);assert(q.zero==1);uart.room=64;while(q.count)q.pump(uart);
    assert(cap.transact(true,inbox,q,tr,a,auth,clock,"RX",2)==CaptureResult::committed&&tr.active&&cap.first.drained==1&&cap.first.ms==ms);
    assert(cap.transact(true,inbox,q,tr,a,auth,clock,"RX",2)==CaptureResult::fault&&tr.size==0);
    // STOP after the start boundary is admitted and retained, including wrap.
    ms=0x10;assert(inbox.push(w.data(),w.size(),mac,clock));
    assert(inbox.drain(batch,overflow)==1&&!overflow&&batch[0].ms==ms);auth.authenticated(5,Decision::stop,w.data(),ms,ms,3);tr.add(2,1,ms,'B',&w);a.stop=1;a.generation=5;
    // A pending in-flight frame before close is also retained.
    ms=0x20;assert(inbox.push(w.data(),w.size(),mac,clock));
    assert(cap.transact(false,inbox,q,tr,a,auth,clock,"RX",2)==CaptureResult::deferred&&tr.active);
    assert(inbox.drain(batch,overflow)==1&&!overflow);auth.authenticated(5,Decision::accepted,w.data(),ms,ms,3);tr.add(3,1,ms,'R',&w);a.accepted=2;
    assert(cap.transact(false,inbox,q,tr,a,auth,clock,"RX",2)==CaptureResult::committed&&!tr.active&&tr.size==2&&cap.last.drained==3&&cap.last.stop-cap.first.stop==1&&cap.last.accepted-cap.first.accepted==1);
    ms=0x21;assert(inbox.push(w.data(),w.size(),mac,clock));assert(inbox.drain(batch,overflow)==1);auth.authenticated(5,Decision::closed,w.data(),ms,ms,0);tr.add(4,1,ms,'R',&w);assert(tr.size==2);
    tr.dump();while(q.count||tr.dumping){tr.pump();q.pump(uart);}
    assert(uart.out.find("FC_TRACE_BEGIN role=RX count=2 overflow=0")!=std::string::npos&&uart.out.find("FC_TRACE_END role=RX count=2 overflow=0")!=std::string::npos);
    assert(q.partial&&q.deferred&&!q.lost);assert(uart.out.find("edge=start ms=fffffff0")!=std::string::npos&&uart.out.find("edge=close ms=20")!=std::string::npos);
    std::fputs(uart.out.c_str(),stdout);assert(cap.binding());a.session=4;a.generation=6;ms=0x30;
    assert(cap.transact(true,inbox,q,tr,a,auth,clock,"RX",2)==CaptureResult::committed&&cap.first.id==2);
    a.session=5;assert(cap.transact(false,inbox,q,tr,a,auth,clock,"RX",2)==CaptureResult::fault);
    // Worst-case line length with full-width counters (LogQueue rejects truncation).
    CaptureAnchor wide;wide.boot=wide.id=wide.generation=wide.received=wide.drained=wide.accepted=wide.stop=wide.scheduled=wide.sent=wide.skipped=wide.pause=wide.invalid=UINT64_MAX;wide.ms=wide.session=UINT32_MAX;
    assert(wide.write(q,"TX","close"));
    // Real scheduler/SendGate and the same trace/anchor path: capture after a
    // prior scheduled slot, then count a compressed skip across clock wrap.
    Lock tl;Inbox<Lock> ti(tl);LogQueue tq;Trace tt(tq,"TX");CaptureWindow tc;AuthDiagnostics ta;Slots slots;SendGate gate;
    uint32_t t=0xfffffff0;slots.start(t);assert(slots.due(t)&&slots.scheduled==1);CaptureAnchor tx;tx.boot=2;tx.session=7;tx.generation=1;tx.scheduled=1;tx.sent=1;
    auto tclock=[&](){assert(tl.held);return t;};assert(tc.transact(true,ti,tq,tt,tx,ta,tclock,"TX",2)==CaptureResult::committed);
    t+=100;assert(slots.due(t)&&slots.scheduled==3&&slots.skipped==1);tt.add(2,1,t,'K');tt.add(3,1,t,'S',&w);assert(gate.start(t));assert(gate.complete(true));tx.scheduled=3;tx.sent=2;tx.skipped=1;
    assert(tc.transact(false,ti,tq,tt,tx,ta,tclock,"TX",2)==CaptureResult::committed&&tc.last.scheduled-tc.first.scheduled==2&&tt.size==2);
    linked_capture();
    std::puts("B1_SHARED_CAPTURE_COMPONENT_PASS");
}
