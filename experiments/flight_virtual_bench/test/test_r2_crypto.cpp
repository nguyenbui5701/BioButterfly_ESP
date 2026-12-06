#include "fc_link.h"
#include <cstdlib>
#include <iostream>
#include <iomanip>
int main(){
    fcl::Key key{}; fcl::Mac a{{2,1,2,3,4,5}}, b{{2,6,7,8,9,10}};
    std::array<uint8_t,80> prefix{}; std::array<uint8_t,16> tag{};
    for(unsigned i=0;i<key.size();++i)key[i]=uint8_t(i+1);
    for(unsigned i=0;i<prefix.size();++i)prefix[i]=uint8_t(i*3+1);
    unsigned checks=0;
    if(!fcl::hmac_tag(key,a,b,prefix.data(),tag))return 1;
    ++checks;
    if(!fcl::tag_equal(tag.data(),tag.data()))return 2;
    ++checks;
    for(unsigned i=0;i<128;++i){auto x=tag;x[i/8]^=uint8_t(1u<<(i%8));if(fcl::tag_equal(tag.data(),x.data())||fcl::tag_equal(x.data(),tag.data()))return 3;checks+=2;}
    auto emit=[](const std::array<uint8_t,16>& x){for(auto v:x)std::cout<<std::hex<<std::setw(2)<<std::setfill('0')<<unsigned(v);std::cout<<'\n';};
    emit(tag);
    if(!fcl::hmac_tag(key,b,a,prefix.data(),tag))return 4;
    emit(tag);++checks;
    key[0]^=1;
    if(!fcl::hmac_tag(key,a,b,prefix.data(),tag))return 5;
    emit(tag);++checks;
    std::cout<<std::dec<<"checks="<<checks<<'\n';
}
