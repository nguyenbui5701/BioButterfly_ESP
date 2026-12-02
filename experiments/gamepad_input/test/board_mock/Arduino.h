#pragma once
#include <cstdint>
// Host-only API stub, not the ESP32 core and never on target include paths.
constexpr int INPUT=1, LOW=0, HIGH=1, ADC_11db=3;
void pinMode(uint8_t pin,uint8_t mode);
void analogReadResolution(uint8_t bits);
void analogSetPinAttenuation(uint8_t pin,int attenuation);
int analogRead(uint8_t pin);
int digitalRead(uint8_t pin);
