# GP-HW-001 R1 — Gamepad input mapping, documentary verification

- ROLE: AI-HW / TASK-002 G0 / 2026-12-01
- Base main: `570078dbd546cf38b35ad4e9008320ab1045a667`
- Approved design: `08bb9e563f24b9d535ab03cfc4f81c8b68f56382`
- Contract: `GP-HW-001`, revision 1.0; producer AI-HW; consumer AI-SW.
- Status: **REFERENCE_NETMAP_VERIFIED / AS_BUILT_PHOTO_CONCORDANT / G0_FINAL_ACCEPTANCE_PENDING**. No physical electrical test or measured voltage claimed. AI-HW report prepared in chat, not cryptographically signed; no repository write or independent HW PR.

## Sources and method

1. Owner-supplied `Sender-ESP32-Hand-Controller_PCBWay Community.ino` SHA256 `b702ceda3e2b38d754914f87589005a24a4890c747c148bac1e2f0955c333851`. Pin definitions only, no source reuse or licensing decision. Original code uses digitalRead even for four axes; not adequate for analog MVP. Its unencrypted transport and example peer address MUST NOT be reused.
2. Owner-supplied `gerber_handcontroller_PCBWay Community.zip` SHA256 `fd291b7104127c5412a671dfcd379b7616fa374ec27e836ebf8ef11e087ce5c5`. Files `joys_v1.GTL`, `.GBL`, `.TXT` (two copper layers and drill); June 1, 2022 archive layer dates. The file stem is joys_v1; actual PCB revision marking not conclusively readable.
3. Owner photos front/back 20261201-154359 and 154414. Front image shows 30-pin ESP32 DevKit labels, two joystick modules, four red buttons, six visible resistor positions and matching connector/LED layout. Rear image shows solder pads and traces. Eight manually selected mounting-hole centers aligned to Gerber using a projective transform; residuals about 0.7–2.8 pixels on 1727x821 image. Both header endpoints and axis/button pad positions agree visually after projection. This is geometric corroboration, not a continuity or voltage measurement, and cannot exclude undocumented modifications.
4. Copper extraction: parse explicit inch 2.5 Gerber X/Y D01/D02/D03 drawing and flashes, render positive copper at 1200 px/in (octagonal flashes approximated by circular pads), label 8-connected regions per layer; join across non-mechanical drill centers; map to header labels from front photo. All ten GPIOs match original source. This is a raster connectivity analysis of supplied reference data, not a production CAM/DRC signoff. Each six switch signal nets connects to one resistor pad; other resistor pad connects to 3V3. One terminal of each switch connects to GND. Four potentiometer wipers connect to their GPIOs; their ends connect to 3V3/GND.

## Map (viewed from front)

Axis order proposed for protocol: LX, LY, RX, RY. Button order proposed: B1, B2, B3, B4, LSW, RSW. These orders are explicit proposed handoff choices, not physical sign or flight semantics.

| Axis index | Name | GPIO | ADC1 | Wiper drill X,Y (inch *100000) | Header X,Y | Design envelope |
|---:|---|---:|---:|---|---|---|
|0|LX|34|6|190276,150276|291389,186615|0..3.3V nominal|
|1|LY|33|5|230276,190276|291389,156615|0..3.3V nominal|
|2|RX|32|4|493426,150276|291389,166615|0..3.3V nominal|
|3|RY|35|7|533426,190276|291389,176615|0..3.3V nominal|

| Bit | Control | GPIO | Switch signal drill X,Y | Pull-up signal pad X,Y | Pull-up supply pad X,Y | Strap |
|---:|---|---:|---|---|---|---|
|0|B1 outer-left / leftButtonA|13|98655,106766|42670,129902|80258,143583|No|
|1|B2 inner-left / leftButtonB|12|225069,116615|274526,113347|239885,133347|Yes|
|2|B3 inner-right / rightButtonB|15|416014,92009|409176,113347|443817,133347|Yes|
|3|B4 outer-right / rightButtonA|2|631292,89934|642141,130286|604553,143967|Yes|
|4|Left joystick SW|25|142560,177776|265080,210276|265080,170276|No|
|5|Right joystick SW|26|445709,177776|418623,210276|418623,170276|No|

All six design switches: active-low, external pull-up to 3V3, press closes to GND. Resistors visually consistent with nominal 4.7k (not measured; Gerber doesn't encode resistance). Configure INPUT, not INPUT_PULLDOWN/OUTPUT; no additional internal pulls required by reference topology. GPIO25/26 are used digitally, not ADC2. GPIO34/35 input-only/no internal pulls. GPIO6–11 and UART0 excluded. GPIO23 is LED per original source, excluded from input map. Do not change LED or other outputs.

## Strap and voltage limitations

GPIO12 high on reset can select 1.8V flash supply when strap controls VDD_SDIO; this board requires 3.3V. GPIO2 low needed for serial download with GPIO0 low; GPIO15 low suppresses ROM boot messages. Retain TASK-001 normal boot (hold B2 during EN, release after reset) and download (hold B2+B4+BOOT during EN, release after reset) as observed; avoid B3 at reset. Do not change eFuse, resistors or board wiring. Strap-related buttons are inputs after boot only. No actual voltage measured; reference wipers are between 3V3 and GND, not VIN/5V. No VOM available. Need owner/SA acceptance of documentary electrical envelope or targeted safe measurement if required for G0. Physical direction/sign, actual voltage/min/max/center, switch function and actual resistor value remain unmeasured; click switches indicated by populated footprints but tactile/function confirmation outstanding. Use 12-bit ADC1 and propose 11 dB attenuation, subject to measured calibration; ESP32 recommended calibrated range ~0.15–2.45 V at 11 dB, saturation near ends possible. Do not assume 0..4095 or linear full 3.3V. Require calibrated spans >=200 counts each side, 5% deadzone, 20ms debounce, no synthetic fallback. Confirm sign by actual movement during approved G3; document proposed raw increasing sign until confirmation.

## Handoff

- AI-SW may prepare map constants/host code now. Do not claim final G0 electrical verification, activate physical target inputs or do final target build before G0 disposition per TASK-002 §4. Request only narrow SA disposition on missing actual voltage/physical revision evidence if documentary path is accepted. No need to repeat RF0–RF6, MCU/flash/backup checks or flash separate diagnostics. No additional hardware write authorized.
- Suggested minimal immediate owner check: with USB unplugged, gently press both joystick caps along their shafts to confirm click; no probes or external injection. Physical click does not prove electrical switching.
- AI-SW owns sanitized evidence/GP-HW-001.md and PR; copy report, preserve provenance and limitations. No source changes by AI-HW, no hardware changes, no physical tests executed by AI-HW. G2 authorization pending. No servo/flight PCB/2S.

## References
- https://github.com/nguyenbui5701/BioButterfly_ESP/blob/570078dbd546cf38b35ad4e9008320ab1045a667/Task/TASK-002-gamepad-input-mvp.md
- https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32/api-reference/peripherals/adc.html
- https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32/api-reference/peripherals/gpio.html
- https://docs.espressif.com/projects/esptool/en/release-v4/esp32/advanced-topics/boot-mode-selection.html
