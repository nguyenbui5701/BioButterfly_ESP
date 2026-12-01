# TASK-002 — Gamepad Input MVP (GP_INPUT_V1)
AI-SW, ADR-020, approved immutable design 08bb9e563f24b9d535ab03cfc4f81c8b68f56382. Base main 570078dbd546cf38b35ad4e9008320ab1045a667. Predecessor TASK-001 functional bench accepted with documentary exceptions ([SA decision](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7315310481)), merged 694ce52ce25e6220335782e3ba4680f6110941ae. No modification or RF rerun of predecessor.
**CURRENT: HOST_PORTABLE_PASS / G0_BLOCKED / TARGET_BUILD_BLOCKED / G2_NOT_AUTHORIZED.** AI-HW draft v0.1 archived at evidence/GP-HW-001_DRAFT.md. All pin mappings unknown. Do not create speculative verified_map.h or compile/upload target until signed actual map admitted. No hardware writes, no servo/PCB/2S, no flight commands.

## GP_INPUT_V1
28-byte explicit LE: B27E, version 1, INPUT=1/ACK=2, session/seq nonzero u32, counts u8/u8, flags=3, four signed i16 axes [-1000,1000], u16 bitmap, u16 reserved zero. Unused fields zero. Actual counts set by map. ACK matches entire outstanding sent payload except kind; no legacy frames. Fresh explicit session on both, one session per boot, no sequence wrap. Encrypted fixed peer STA channel 6 reused from TASK-001 radio source, adapted to 28 bytes, queue 32, one pending MAC send, no retry. ACK timeout 150ms (implementation choice; G3 thresholds unchanged); missing MAC callback 500ms or queue overflow stops affected run; no callback reuse. RX stale 450ms, zero flags/axis/bitmap display, measured <=500ms required. Invalid frame never refreshes age. Live display every 200ms; trace 512 bounded entries, dump only after end/drain. Scheduled count includes skipped periods; no burst catchup. Capture RX before TX for full matched-window trace. Overflow or unexplained gaps invalidate the evidence, not silently dropped from denominator.
Host code verified with C++11 GCC 14.2 + ASan/UBSan, 3 groups PASS, exact 5/5 source blobs matched, see evidence/host-gcc.log. The target runtime is implemented map-independently but not compiled or physically tested. PIO Unity remains NOT_RUN.

## GP-HW-001 required from AI-HW
Actual signed control labels/order/count (axes 1..4, buttons 0..16), board revision, GPIO/ADC1 channels, voltage envelope, centered/noncentered behavior, sign, button polarity and actual pull topology, boot straps, evidence per row. No inferred pins from old boot behavior. No GPIO6–11/UART0, ADC2 analog, unsafe voltage, output drive or strap/pull changes. GPIO34–39 input-only no internal pull. AI-SW owns final sanitized evidence/GP-HW-001.md. No separate HW PR. After G0, add a tracked verified_map.h defining gp_board::map, axis_label[4], axis_invert[4], button_label[16], and the TX-only gp_board::init/read_raw/read_pressed implementations in src/gp_board.cpp; ensure all labels/counts correspond to signed map. Noncentered axes require separately documented mapping before binding. Build guard blocks missing header. No placeholder pins or synthetic input. Until signed report arrives, no target activation/build.

## Host and final build
From repository root:
```powershell
cd experiments/gamepad_input
$env:PLATFORMIO_CORE_DIR = "D:\PlatformIO"
$env:TEMP = "D:\PlatformIO\Temp"
$env:TMP = "D:\PlatformIO\Temp"
$env:Path = "D:\msys64\ucrt64\bin;$env:Path"
python -m platformio test -e native
```
No need to run this now if waiting for G0: portable GCC suite already passed, run PIO Native once on final source with both targets. No reinstall/upgrade. After signed map and completed board adapter, copy existing private config **without regenerating**:
```powershell
if (!(Test-Path ../espnow_link/include/local_config.h)) { throw "Missing existing private config" }
if (Test-Path include/local_config.h) { throw "Existing config: verify equality privately, never overwrite silently" }
Copy-Item ../espnow_link/include/local_config.h include/local_config.h
git check-ignore include/local_config.h
python -m platformio test -e native
python -m platformio run -e gp_tx
python -m platformio run -e gp_rx
Get-FileHash .pio/build/gp_tx/firmware.bin,.pio/build/gp_rx/firmware.bin -Algorithm SHA256
Get-Item .pio/build/gp_tx/firmware.bin,.pio/build/gp_rx/firmware.bin | Select-Object Name,Length
git rev-parse HEAD
```
Use exact pinned Espressif32 6.9.0 / Arduino 2.0.17 / IDF4.4.7, native 1.2.1 Unity2.6.0. Preserve TASK-001 local images/config/factory backups; don't clean old project. Record full logs outside Git, sanitize. Current container lacks PlatformIO and Git DNS; local source copies verified by blob hash, no target execution claimed.

## G2 deployment gate
NOT authorized. Submit both new source SHA, app image hashes/sizes, exact installed boot/partition/OTA compatibility and capacity, expected erase sector ranges, exact per-device commands and current identity/port/USB-only/antenna conditions in one SA/Owner request. App-only only when compatibility verified; otherwise CR. TX standalone esptool 4.8.1 verified interpreter, COM5/57600, fresh ROM reset, DIO/40MHz/4MiB; RX previous PlatformIO esptool 4.5.1 COM3/115200, verified manual boot/CDC. Do not reuse TASK-001 receipts or execute before new explicit GO. One-use per device consume on launch, no retry/force/erase-all/NVS/eFuse/restore/reprovision. Preserve old images privately; restore only separate authorization. No new deployment command admitted here.

## G3 procedure (after G0/G1/G2, prospective)
Both USB-only, antenna fitted, record actual distance. Separate monitors at 115200 LF/DTR=0/RTS=0. TX normal boot inner-left red only during EN reset; RX RESET alone, confirm current ports. Verify both ROLE=... GP_INPUT_V1 ready=1, exact source SHA, SDK, channel_ok=1, encrypted=1 using info. TX released sticks: cal center; intentionally sweep every actual axis to both ends; cal finish, require CAL_RESULT ok=1 (RAM only; per-axis min/center/max, each span >=200). Five-sample median, piecewise normalization, deadzone 5% rescaled, clamp, 20ms stable debounce; no invalid/synthetic send.
Start RX then TX with same fresh nonzero eight-hex session using start XXXXXXXX. Live show actual raw TX/decoded RX values with map labels from info. Hold every axis direction and center and button press/release >=1s; one simultaneous axis+button. Keep logs. For full normal window, send capture to RX first, then TX, run >=10s normal input, then pause TX >=2s, resume and verify fresh recovery; deliberate pause excluded only from normal-window denominator, separately counted. End TX, allow pending ACK/callback drain, end RX, then status and dump on each. Trace cap 512; choose capture window <=25s after movement demo, retain live logs for demo and raw trace for normal window. Confirm >=95% unique ACK AND matching RX of all scheduled slots in normal interval, zero unexpected invalid acceptance or in-run stale; stale observed <=500ms from last valid RX, zero display, recovery. Compare by session/seq/payload, no cross-clock timing. If new gate FAIL stop affected work and preserve logs. No repeating old RF tests or SA interim reviews. Final GP-IF-001 and one exact-head SA Final Review after actual G3.
