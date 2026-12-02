# GP-HW-001 — Gamepad Input Mapping

- Revision: 0.1 (preliminary, not signed hardware acceptance)
- Date: 2026-12-01
- Producer: AI-HW; consumer: AI-SW
- Task: TASK-002 G0
- Approved design: 08bb9e563f24b9d535ab03cfc4f81c8b68f56382
- Task baseline: 570078dbd546cf38b35ad4e9008320ab1045a667
- Status: G0_BLOCKED_PENDING_PHYSICAL_MAPPING; HOST_WORK_ALLOWED; TARGET_INPUT_ACTIVATION_BLOCKED

## Evidence and scope
Inherited TASK-001 accepted bench identities: TX ESP32-D0WD-V3 v3.1, ESP32-WROOM-32; RX XIAO ESP32-C3; encrypted channel 6. No retest required absent discrepancy. Earlier visual description suggested two joysticks and four red buttons; actual control count and PCB revision pending photo/marking confirmation. No exact board schematic located in the reviewed repository. Historical inner-left GPIO12 and outer-right GPIO2 associations are inferred from boot behavior only; do not use as input mapping.

## Map worksheet (NOT a firmware pin map)
| Provisional physical label | GPIO | ADC channel | Voltage min/center/max or released/pressed | Polarity/direction | Pull arrangement | Boot constraint | Evidence |
|---|---|---|---|---|---|---|---|
| Left joystick X | TBD | TBD | TBD | TBD | TBD | TBD | PENDING |
| Left joystick Y | TBD | TBD | TBD | TBD | TBD | TBD | PENDING |
| Right joystick X | TBD | TBD | TBD | TBD | TBD | TBD | PENDING |
| Right joystick Y | TBD | TBD | TBD | TBD | TBD | TBD | PENDING |
| Red outer-left | TBD | N/A | TBD | TBD | TBD | TBD | PENDING |
| Red inner-left | TBD (GPIO12 hypothesis only) | N/A | TBD | TBD | TBD | TBD | PENDING |
| Red inner-right | TBD | N/A | TBD | TBD | TBD | TBD | PENDING |
| Red outer-right | TBD (GPIO2 hypothesis only) | N/A | TBD | TBD | TBD | TBD | PENDING |

Actual labels/count, stick push switches (if present), axis order and button bit indexes must be verified, not inferred from this worksheet.

## Reference only: ESP32-WROOM-32 ADC1 candidates
GPIO36/CH0/pad4; GPIO39/CH3/pad5; GPIO34/CH6/pad6; GPIO35/CH7/pad7; GPIO32/CH4/pad8; GPIO33/CH5/pad9. Module pad numbers are not carrier-board header numbering. ADC2 is excluded for analog input while Wi-Fi runs. GPIO34–39 have no internal software pull and are input-only. Exclude GPIO6–11 and UART0 GPIO1/3. ESP32 strapping GPIO0/2/5/12/15 require documented boot behavior; no pull or strap changes. GPIO12 high at reset can select 1.8 V VDD_SDIO under applicable eFuse configuration. Retain established manual boot procedures.

## Minimal evidence collection
1. With all USB/battery power disconnected, provide sharp front/back PCB photos (markings, stick terminals, buttons, accessible ESP32 header labels), same orientation; exact schematic if available. Do not dismantle soldered parts.
2. After confirming accessible points, measure unpowered continuity/resistance from joystick wipers to known ADC1 pins; record resistance and any series path. Determine axis/direction via resistance change as stick moves, and rail connection from pot endpoints. For buttons identify signal/common, open/pressed resistance to GND/3V3 and actual resistor network. A beep alone is not proof of direct net or pull topology.
3. Use matching schematic or verified circuit to establish voltage envelope; if necessary only targeted DMM DC voltage on identified safe accessible points with USB-only power, subject to task restrictions; never probe arbitrary live pins, short rails, use resistance mode powered, or inject voltage. Stop if no safe accessible point or unclear circuitry. No new firmware or physical changes.
4. Record source/measurement per row, actual controls/count, mapping/sign/pulls and boot constraints. Only then sign G0 and send to AI-SW for their evidence/GP-HW-001.md. No separate HW PR; AI-SW owns repository evidence.

## References
- https://github.com/nguyenbui5701/BioButterfly_ESP/blob/570078dbd546cf38b35ad4e9008320ab1045a667/Task/TASK-002-gamepad-input-mvp.md
- https://github.com/nguyenbui5701/BioButterfly_ESP/blob/08bb9e563f24b9d535ab03cfc4f81c8b68f56382/Design/21_GAMEPAD_INPUT_MVP_PRETASK_PLAN.md
- https://documentation.espressif.com/esp32-wroom-32_datasheet_en.html
- https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32/api-reference/peripherals/gpio.html
- https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32/api-reference/peripherals/adc.html

## Handoff status
No physical measurement executed by AI-HW. No GPIO assignment admitted. AI-SW may continue map-independent codec/math/host work; final target build and physical activation blocked. No firmware write, source change, hardware modification, servo, flight PCB or 2S connection. SA interim review not needed for conforming evidence; G2 new deployment approval remains mandatory.
