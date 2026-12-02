#include <Arduino.h>
#include "gp_board.h"
#include "gp_input.h"
#if !defined(GP_TX) || defined(GP_RX) || !defined(CONFIG_IDF_TARGET_ESP32)
#error "GP-HW-001 input adapter is for the classic ESP32 TX only"
#endif
namespace gp_board {
static bool initialized=false;
bool init(){
    // External pull-ups in reference topology. GPIO12/15/2 touched only after boot.
    for(unsigned i=0;i<map.buttons;++i)pinMode(button_gpio[i],INPUT);
    analogReadResolution(adc_bits);
    for(unsigned i=0;i<map.axes;++i){
        pinMode(axis_gpio[i],INPUT);
        analogSetPinAttenuation(axis_gpio[i],ADC_11db);
    }
    initialized=true;
    return true;
}
bool read_raw(uint16_t (&raw)[4]){
    for(auto& v:raw)v=0;
    if(!initialized)return false;
    uint16_t result[4]{};
    for(unsigned i=0;i<map.axes;++i){
        uint16_t samples[5]{};
        for(auto& v:samples){
            const int sample=analogRead(axis_gpio[i]);
            if(sample<0||sample>gp::adc_max)return false;
            v=uint16_t(sample);
        }
        if(!gp::median5(samples,result[i]))return false;
    }
    for(unsigned i=0;i<map.axes;++i)raw[i]=result[i];
    return true;
}
bool read_pressed(uint16_t& bitmap){
    bitmap=0;
    if(!initialized)return false;
    uint16_t result=0;
    for(unsigned i=0;i<map.buttons;++i){
        const int level=digitalRead(button_gpio[i]);
        if(level!=LOW&&level!=HIGH)return false;
        if(level==LOW)result|=uint16_t(1u<<i);
    }
    bitmap=result;
    return true;
}
}
