#include "gp_input.h"
namespace gp {
bool median5(const uint16_t (&samples)[5],uint16_t& raw) {
    uint16_t sorted[5];
    for(unsigned i=0;i<5;++i) {
        if(samples[i]>adc_max)return false;
        sorted[i]=samples[i];
        for(unsigned j=i;j>0&&sorted[j]<sorted[j-1];--j){uint16_t t=sorted[j];sorted[j]=sorted[j-1];sorted[j-1]=t;}
    }
    raw=sorted[2];return true;
}
bool Calibration::set_center(uint16_t raw) {
    *this=Calibration{};
    if(raw>adc_max)return false;
    low=center=high=raw;centered=true;return true;
}
bool Calibration::observe(uint16_t raw) {
    if(!centered||complete||raw>adc_max)return false;
    if(raw<low)low=raw;
    if(raw>high)high=raw;
    return true;
}
bool Calibration::finish() {
    complete=centered&&low<center&&center<high&&high<=adc_max&&center-low>=min_span&&high-center>=min_span;
    return complete;
}
bool Calibration::normalize(uint16_t raw,bool invert,int16_t& out) const {
    out=0;
    if(!complete||!centered||raw>adc_max||high>adc_max||low>=center||center>=high||center-low<min_span||high-center<min_span)return false;
    int32_t v=raw>=center?int32_t(raw-center)*1000/(high-center):-int32_t(center-raw)*1000/(center-low);
    if(v>1000)v=1000;
    if(v< -1000)v=-1000;
    if(v>deadzone)v=(v-deadzone)*1000/(1000-deadzone);
    else if(v< -deadzone)v=(v+deadzone)*1000/(1000-deadzone);
    else v=0;
    out=int16_t(invert?-v:v);return true;
}
void Debounce::sample(bool pressed,uint32_t now) {
    if(!initialized_||pressed!=candidate_) {
        initialized_=true;candidate_=pressed;since_=now;
    }
    if(uint32_t(now-since_)>=debounce_ms){stable_=candidate_;valid_=true;}
}
}
