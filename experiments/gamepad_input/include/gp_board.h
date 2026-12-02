#pragma once
#include "verified_map.h"
namespace gp_board {
// Only TX links this adapter. No GPIO output or internal pull changes.
// Candidate documentary map; target build requires separately recorded G0 approval.
bool init();
bool read_raw(uint16_t (&raw)[4]);
bool read_pressed(uint16_t& bitmap);
}
