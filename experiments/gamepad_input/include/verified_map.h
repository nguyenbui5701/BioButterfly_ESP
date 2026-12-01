#pragma once
#include "gp_protocol.h"
// GP-HW-001 R1 documentary mapping; target build held pending SA G0 admission.
// GPIO numbers are ESP32 GPIOs, not carrier header positions.
namespace gp_board {
constexpr gp::Map map{4,6};
constexpr uint8_t axis_gpio[4]={34,33,32,35};
constexpr uint8_t axis_adc1_channel[4]={6,5,4,7};
constexpr const char* axis_label[4]={"LX","LY","RX","RY"};
// Provisional raw-increasing sign; physical directions recorded at G3, not flight semantics.
constexpr bool axis_invert[4]={false,false,false,false};
constexpr uint8_t button_gpio[6]={13,12,15,2,25,26};
constexpr const char* button_label[16]={"B1","B2","B3","B4","LSW","RSW"};
constexpr bool button_active_low=true;
constexpr unsigned adc_bits=12;
constexpr unsigned proposed_attenuation_db=11;
static_assert(map.axes==4&&map.buttons==6,"GP-HW-001 R1 count mismatch");
}
