#include "fcf_stop_link.h"
#include <cassert>
#include <cstdio>
#include <cstdint>
int main(){
    fcf::StopLinkProof p;
    assert(!p.recent(0,450));
    assert(!p.observe(10,10,1,0,false,50));
    assert(!p.observe(10,10,0,0,true,50));
    assert(!p.observe(10,10,1,1,true,50));
    assert(p.observe(100,100,2,1,true,50));
    assert(p.recent(549,450)&&!p.recent(550,450));
    assert(!p.observe(200,200,2,1,true,50));
    assert(!p.observe(200,200,1,0,true,50));
    assert(!p.observe(200,200,3,3,true,50));
    assert(!p.observe(200,149,3,1,true,50));
    assert(!p.observe(200,201,3,1,true,50));
    assert(!p.observe(200,200,3,1,false,50));
    assert(p.observe(200,150,3,1,true,50));
    assert(p.recent(599,450)&&!p.recent(600,450));
    p.reset();assert(!p.recent(200,450));
    assert(p.observe(20,UINT32_MAX-9,1,0,true,50));
    assert(p.recent(439,450)&&!p.recent(440,450));
    p.reset();
    for(uint32_t n=1;n<=10000;++n){assert(p.observe(n*50,n*50,n,0,true,50));assert(p.recent(n*50+449,450));assert(!p.recent(n*50+450,450));}
    std::puts("STOP_LINK_PROOF_PASS 30017 assertions");
}
