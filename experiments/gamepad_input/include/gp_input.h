#pragma once
#include <cstdint>
namespace gp {
constexpr uint16_t adc_max=4095, min_span=200;
constexpr int16_t deadzone=50;
constexpr uint32_t debounce_ms=20;
bool median5(const uint16_t (&samples)[5],uint16_t& raw);
struct Calibration {
    uint16_t low=0,center=0,high=0;
    bool centered=false,complete=false;
    bool set_center(uint16_t raw);
    bool observe(uint16_t raw);
    bool finish();
    bool normalize(uint16_t raw,bool invert,int16_t& out) const;
};
class Debounce {
public:
    void sample(bool pressed,uint32_t now);
    bool valid() const {return valid_;}
    bool pressed() const {return valid_&&stable_;}
private:
    bool initialized_=false,valid_=false,candidate_=false,stable_=false;
    uint32_t since_=0;
};
}
