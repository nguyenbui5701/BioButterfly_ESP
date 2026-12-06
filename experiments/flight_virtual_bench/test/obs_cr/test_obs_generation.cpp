// Actual accepted READY/STATE generation provenance through the shared emitter.
#include "obs_generation.h"
#include <cassert>
#include <cstdio>
#include <string>
using namespace fcl;
struct Lock {bool held=false;void lock(){assert(!held);held=true;}void unlock(){assert(held);held=false;}};
struct Uart {std::string out;int availableForWrite(){return 64;}std::size_t write(const uint8_t* p,std::size_t n){assert(n<=64);out.append(reinterpret_cast<const char*>(p),n);return n;}};
struct Random {uint8_t n;explicit Random(uint8_t v):n(v){}static bool fill(void* p,uint8_t* b,std::size_t len){auto& e=*static_cast<Random*>(p);if(len==4){put(b,0x12345678,4);return true;}for(std::size_t i=0;i<len;++i)b[i]=uint8_t(e.n+i);++e.n;return true;}Entropy get(){return {fill,this};}};
int main(){
    Mac tm={{2,1,2,3,4,5}},rm={{2,1,2,3,4,6}};Key k{};for(unsigned i=0;i<32;++i)k[i]=uint8_t(i+1);Random a(16),b(64);Tx tx(tm,rm,k,a.get());Rx rx(tm,rm,k,b.get());Lock l;Inbox<Lock> inbox(l);LogQueue logs;Uart uart;uint32_t ms=100;
    auto deliver=[&](const Wire& w){assert(inbox.push(w.data(),w.size(),tm,[&](){assert(l.held);return ms;}));std::array<Queued,queue_max> q{};bool overflow=false;auto n=inbox.drain(q,overflow);assert(n==1&&!overflow);auto r=rx.step(ms,q.data(),n,false);inbox.publish(rx.stamp());return r;};
    auto receive=[&](const Wire& w,Response& out){auto before=tx.generation();const bool ok=tx.receive(ms,w.data(),w.size(),rm,out);if(ok)assert(observe_tx_generation(logs,1,ms,before,tx,w));return ok;};
    Wire w;Response out;assert(rx.begin(ms,true)&&tx.begin(ms,true,w));auto r=deliver(w);assert(r.response.present&&receive(r.response.wire,out)&&out.present);r=deliver(out.wire);assert(r.response.present&&receive(r.response.wire,out));assert(logs.count==1&&tx.generation()==rx.state().generation);
    assert(rx.telemetry(ms,w)&&receive(w,out)&&logs.count==1);assert(!receive(w,out)&&logs.count==1);
    gp::Frame f{};f.kind=gp::Kind::input;f.axis_count=4;f.button_count=6;f.flags=3;f.buttons=8;++ms;assert(tx.control(ms,f,w));r=deliver(w);assert(r.stop&&!rx.snapshot().enable);auto old=tx.generation();++ms;assert(rx.telemetry(ms,w)&&receive(w,out)&&tx.generation()>old&&logs.count==2);
    assert(!receive(w,out)&&logs.count==2);auto bad=w;bad[36]^=1;assert(!receive(bad,out)&&logs.count==2);
    while(logs.count)logs.pump(uart);
    assert(!logs.fault&&!logs.lost);std::fputs(uart.out.c_str(),stdout);std::puts("RF01_ACTUAL_TX_GENERATION_PASS");
}
