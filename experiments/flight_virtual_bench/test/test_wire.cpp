#include "fc_link.h"
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
using namespace fcl;
static unsigned assertions=0;
#define CHECK(x) do{++assertions;if(!(x)){std::cerr<<"FAIL line="<<__LINE__<<" "<<#x<<"\n";return 1;}}while(false)
static void resign(Wire& w,const Mac& s,const Mac& r,const Key& k){std::array<uint8_t,16> t{};if(!hmac_tag(k,s,r,w.data(),t))std::exit(2);for(unsigned i=0;i<16;++i)w[80+i]=t[i];}
int main(int argc,char** argv){
    CHECK(argc==2);std::ifstream in(argv[1]);CHECK(bool(in));
    const Mac tx={{2,1,2,3,4,5}},rx={{2,1,2,3,4,6}},wrong={{2,1,2,3,4,7}};Key key{};for(unsigned i=0;i<32;++i)key[i]=uint8_t(i+1);Key wrongkey=key;wrongkey[0]^=1;unsigned flips=0;
    for(unsigned k=1;k<=6;++k){std::string line;CHECK(bool(in>>line));CHECK(line.size()==192);Wire w{};for(unsigned i=0;i<96;++i)w[i]=uint8_t(std::stoul(line.substr(2*i,2),nullptr,16));bool is_tx=k==1||k==3||k==5;auto role=is_tx?Role::TX:Role::RX;const auto& s=is_tx?tx:rx;const auto& r=is_tx?rx:tx;Packet p{};
        CHECK(open(w.data(),w.size(),role,s,s,r,key,p));CHECK(uint8_t(p.kind)==k);Wire back{};CHECK(seal(p,role,s,r,key,back)&&back==w);
        CHECK(!open(w.data(),95,role,s,s,r,key,p));CHECK(!open(w.data(),96,role,wrong,s,r,key,p));CHECK(!open(w.data(),96,role,s,s,r,wrongkey,p));CHECK(!open(w.data(),96,role,s,s,r,Key{},p));CHECK(!open(w.data(),96,is_tx?Role::RX:Role::TX,s,s,r,key,p));CHECK(!open(w.data(),96,role,s,s,wrong,key,p));
        for(unsigned j=0;j<96;++j)for(unsigned bit=0;bit<8;++bit){auto b=w;b[j]^=uint8_t(1u<<bit);CHECK(!open(b.data(),96,role,s,s,r,key,p));++flips;}
        auto b=w;b[2]=2;resign(b,s,r,key);CHECK(!open(b.data(),96,role,s,s,r,key,p));b=w;b[79]=1;resign(b,s,r,key);CHECK(!open(b.data(),96,role,s,s,r,key,p));b=w;for(unsigned j=4;j<20;++j)b[j]=0;resign(b,s,r,key);CHECK(!open(b.data(),96,role,s,s,r,key,p));
        if(k==5){b=w;b[44]=8;resign(b,s,r,key);CHECK(!open(b.data(),96,role,s,s,r,key,p));b=w;b[72]=64;resign(b,s,r,key);CHECK(!open(b.data(),96,role,s,s,r,key,p));}
        if(k==6){State st;CHECK(state_body(p,st));CHECK(st.mode==3&&st.enable&&st.effective_throttle==650&&st.effective_steer==500);st.age=450;CHECK(!state_valid(st));st.age=50;st.flags=1;CHECK(!state_valid(st));st.flags=7;st.mode=1;CHECK(!state_valid(st));st.enable=0;st.effective_throttle=0;st.effective_steer=0;CHECK(state_valid(st));Packet q=p;CHECK(set_state(q,st));CHECK(seal(q,role,s,r,key,back));}
        std::cout<<"kind="<<k<<" golden PASS\n";
    }
    std::string extra;CHECK(!(in>>extra));std::cout<<"WIRE PASS golden=6 bitflip="<<flips<<" assertions="<<assertions<<"\n";return 0;
}
