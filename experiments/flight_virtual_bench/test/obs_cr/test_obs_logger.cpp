#include "obs_logger.h"
#include <cassert>
#include <string>
#include <cstdio>
using namespace fcl;
struct FakeUART {int room=64;unsigned limit=64,calls=0;bool bad=false;std::string out;
    int availableForWrite(){return room;}
    size_t write(const uint8_t* p,size_t n){++calls;assert(n<=64&&int(n)<=room);if(bad)return n+1;n=std::min<size_t>(n,limit);out.append(reinterpret_cast<const char*>(p),n);return n;}
};
int main(){
    LogQueue q;FakeUART uart;
    for(int i=0;i<6;++i)assert(q.add("safety%d\n",i));
    assert(!q.begin_group(11)&&q.count==6&&q.deferred==1&&!q.fault);
    uart.room=0;q.pump(uart);assert(q.zero==1&&uart.calls==0&&q.count==6);
    uart.room=64;uart.limit=0;q.pump(uart);assert(q.zero==2&&q.offset==0);
    uart.limit=2;q.pump(uart);assert(q.partial==1&&q.offset==2);
    uart.limit=64;q.pump(uart);assert(q.count==5);
    assert(q.begin_group(11));for(int i=0;i<11;++i)assert(q.add("status%d\n",i));
    auto calls=uart.calls;q.pump(uart);assert(uart.calls==calls);assert(q.commit_group()&&q.count==16&&q.high==16);
    while(q.count)q.pump(uart);
    std::string expected;for(int i=0;i<6;++i)expected+="safety"+std::to_string(i)+"\n";for(int i=0;i<11;++i)expected+="status"+std::to_string(i)+"\n";
    assert(uart.out==expected&&!q.fault&&!q.lost);
    assert(q.add("prior\n"));assert(q.begin_group(2));assert(q.add("partial\n"));assert(!q.add("%0320d",0));assert(!q.commit_group()&&q.count==1&&q.lost==2&&q.fault);q.pump(uart);assert(uart.out==expected+"prior\n");
    LogQueue full;for(unsigned i=0;i<16;++i)assert(full.add("x\n"));assert(!full.add("drop\n")&&full.lost==1&&full.fault);uart.bad=true;full.pump(uart);assert(full.lost==2&&full.count==16&&full.offset==0);
    std::puts("OBS_R1_LOGGER PASS: 11-record atomic group, deferred capacity, zero/partial UART, ordered wrap, rollback, overflow and invalid writer");
}
