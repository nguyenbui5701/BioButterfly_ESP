#pragma once
#include "gp_protocol.h"
// Intentionally unresolved until a signed GP-HW-001 is admitted.
// verified_map.h must define gp_board::map, axis_label[4], axis_invert[4], button_label[16].
// No placeholder GPIO or synthetic sample is permitted.
#include "verified_map.h"
namespace gp_board {
// TX-only implementations are supplied after verified map, voltage and pull review.
// init must configure only approved input channels, never drive outputs.
// Return false on invalid input; zero unused entries. ADC is 12-bit, median of five.
bool init();
bool read_raw(uint16_t (&raw)[4]);
bool read_pressed(uint16_t& bitmap);
}
