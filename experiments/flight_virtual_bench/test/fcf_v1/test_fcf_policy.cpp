#include "fcf_policy.h"
#include <cassert>
#include <cstdio>
int main(){
    gp::Calibration a[4],out[4];fcf::CalRecord b{};
    for(auto& x:a){assert(x.set_center(2000));assert(x.observe(200));assert(x.observe(3800));assert(x.finish());}
    assert(fcf::encode(a,b));assert(fcf::decode(b,out));assert(out[0].low==200&&out[3].high==3800);
    for(std::size_t i=0;i<b.size();++i){auto bad=b;bad[i]^=1;assert(!fcf::decode(bad,out));assert(out[0].center==2000);}
    auto bad=b;bad[6]=2;fcf::put_le(bad.data()+32,fcf::crc32(bad.data(),32),4);assert(!fcf::decode(bad,out));
    bad=b;fcf::put_le(bad.data()+8,1999,2);fcf::put_le(bad.data()+32,fcf::crc32(bad.data(),32),4);assert(!fcf::decode(bad,out));
    fcf::Retry r;assert(r.due(0));r.failed(0);assert(!r.due(499)&&r.due(500));r.failed(500);assert(!r.due(1499)&&r.due(1500));for(int i=0;i<10;++i)r.failed(i*10000);assert(r.delay_ms==5000);r.connected();assert(r.due(0));
    fcf::Neutral n;assert(!n.observe(0,true)&&!n.observe(499,true)&&n.observe(500,true));assert(!n.observe(501,false)&&!n.observe(502,true)&&n.observe(1002,true));n.clear();assert(!n.observe(0xffffff00,true)&&n.observe(244,true));
    assert(fcf::crc32(reinterpret_cast<const uint8_t*>("123456789"),9)==0xcbf43926u);
    std::puts("FCF policy checks PASS: calibration round-trip, 36 corrupt byte positions, mapping, span, CRC, retry, neutral and wrap");
}
