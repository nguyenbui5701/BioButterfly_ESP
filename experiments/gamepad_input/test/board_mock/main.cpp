#include "Arduino.h"
#include "gp_board.h"
#include <cassert>
#include <cstdio>
static const uint8_t axes[]={34,33,32,35};
static const uint8_t keys[]={13,12,15,2,25,26};
static unsigned configured[40]{}, attenuated[40]{}, samples[40]{}, resolution=0;
static unsigned pressed=0;
static int bad_adc=-1,bad_button=-1;
static int index(const uint8_t* p,unsigned n,uint8_t pin){for(unsigned i=0;i<n;++i)if(p[i]==pin)return int(i);return -1;}
void pinMode(uint8_t pin,uint8_t mode){assert(mode==INPUT);assert(index(axes,4,pin)>=0||index(keys,6,pin)>=0);++configured[pin];}
void analogReadResolution(uint8_t bits){resolution=bits;}
void analogSetPinAttenuation(uint8_t pin,int attenuation){assert(index(axes,4,pin)>=0&&attenuation==ADC_11db);++attenuated[pin];}
int analogRead(uint8_t pin){const int i=index(axes,4,pin);assert(i>=0);if(pin==bad_adc)return 4096;const int noise[]={-100,20,0,-20,100};return 1000+i*500+noise[samples[pin]++%5];}
int digitalRead(uint8_t pin){const int i=index(keys,6,pin);assert(i>=0);return pin==bad_button?2:((pressed>>i)&1)?LOW:HIGH;}
int main(){
    uint16_t raw[4]={1,2,3,4},bitmap=65535;
    assert(!gp_board::read_raw(raw)&&!gp_board::read_pressed(bitmap)&&bitmap==0);
    for(auto v:raw)assert(v==0);
    assert(gp_board::init()&&resolution==12);
    for(auto pin:axes)assert(configured[pin]==1&&attenuated[pin]==1);
    for(auto pin:keys)assert(configured[pin]==1&&attenuated[pin]==0);
    assert(gp_board::read_raw(raw));
    for(unsigned i=0;i<4;++i)assert(raw[i]==1000+i*500&&samples[axes[i]]==5);
    bad_adc=32;assert(!gp_board::read_raw(raw));for(auto v:raw)assert(v==0);bad_adc=-1;
    for(pressed=0;pressed<64;++pressed){assert(gp_board::read_pressed(bitmap)&&bitmap==pressed);}
    bad_button=15;assert(!gp_board::read_pressed(bitmap)&&bitmap==0);
    std::puts("PASS board adapter mock: input-only mapping, 12-bit/11dB configuration, median5, invalid ADC suppression, all 64 active-low bitmaps");
}
