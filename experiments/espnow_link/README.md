# TASK-001 — LINK_TEST_V1

**CURRENT STATUS (2026-12-01): PHYSICAL_LINK_PASS / FINAL_EVIDENCE_SUBMITTED_WITH_DOCUMENTARY_GAPS / NO_HARDWARE_RERUN.** [SA Section 16 review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7314326837); [Final submission](evidence/FINAL_EVIDENCE_CLOSURE.md); [RF-IF-001](evidence/RF-IF-001.md); [current status.json](evidence/status.json). Exact runtime source 1076bfbc9fb20f05560339d9010205ac4b130207, latest main 3f7d272bf048307fe454d0d26fffb9a50830539f. RF1/RF2 retained, RF3 equivalent via RF5_REBOOT 10/10, RF4 1200/1200 ACK p95 9ms, RF5 3/3 450ms, RF6 50/50 rejects and 40/40 valid ACK. Original ZIP 30/30 entries verified and imported. Actual bench distance and original R3.3 authorization/receipt/full TX write log/earlier raw STOP records remain documentary gaps; SA disposition required. No formal LINK_TEST_PASS/merge/new task until final review. Do not follow historical execution commands in this closure.

AI-SW; approved design SHA 5f133d4e63fd2aa14085600e6742a847f151ea4e; ADR-019 0cac45ae57ab9534911f239d3a526e7497de9681. Base main e39157fade463f7d398db2445e8c5d98754414b7. PR #1 remains draft.

**Historical S04 resume record (superseded for current status):** [evidence/RESUME_CHECKPOINT.md](evidence/RESUME_CHECKPOINT.md) is the 2026-11-24 handoff; [status.json](evidence/status.json) records gate evidence, [owner-console-excerpts.log](evidence/owner-console-excerpts.log) records sanitized owner excerpts. Validated firmware source SHA `1076bfbc9fb20f05560339d9010205ac4b130207`; newer documentation-only commits are not the embedded firmware SHA.

## Preflight / owner evidence
TX: owner esptool 4.8.1 output ESP32-D0WD-V3 rev v3.1, WROOM-32 boot banner, 40 MHz crystal, 4MB flash manufacturer 0x5E device 0x4016; 3.3V strap. COM5 observed. Two complete 4194304-byte reads at 57600 baud, SHA256 identical (owner console output); backup binaries/hash stay local, recovery write NOT_RUN. Owner approves overwrite after RF0.
RX: owner esptool 4.8.1 output ESP32-C3 QFN32 rev v0.4, embedded XMC 4MB manufacturer 0x46 device 0x4016, 40 MHz crystal, COM3 observed. Owner identifies standalone Seeed XIAO ESP32-C3 and waives backup, approves overwrite after RF0. Owner confirms independent USB only, no battery/2S, flight PCB or servo.
TX strapping: hold inner-left red button (GPIO12 inferred), outer-right red button (GPIO2 inferred) and module BOOT, press/release EN. Boot log 0x03 DOWNLOAD_BOOT / waiting for download. Sometimes must do this during Connecting. For normal SPI boot, hold inner-left red only during EN reset and release after reset; do not hold BOOT/outer-right. Normal boot with GPIO12 high previously failed (invalid header). No soldering or GPIO probing. TX serial backup was unreliable at 115200; 57600 succeeded twice.
RX: hold BOOT, press/release RESET, release BOOT; check COM again. USB CDC enabled in RX build. No pins/servo outputs used. Antenna must be connected as specified by Seeed before RF testing.

## Build first — NO FLASH until RF0 complete
Toolchain pins: PlatformIO Espressif32 6.9.0, Arduino package 3.20017.0 (Arduino 2.0.17, IDF 4.4.7); native 1.2.1, Unity 2.6.0. Board targets esp32dev (verified WROOM-32 hardware characteristics, not vendor schematic) and seeed_xiao_esp32c3. IDF API https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32c3/api-reference/network/esp_now.html. Both target builds and the native suite passed on the owner's Windows machine at the validated source SHA above; no independent AI rerun. Successful compiles also satisfy the IDF 4.4.7 compile-time guard. Distinct role banners are present in source; physical execution subsequently passed per SA Section 16. Initial GCC host subset evidence in evidence/host-test.log is historical. Full original build/test logs were not supplied; see owner excerpts and recorded hashes. Preserve existing .pio artifacts and local_config.h; do not rebuild merely because a documentation checkpoint was committed.

Windows PowerShell from this directory (setup for a fresh machine; not required again for the existing verified build):
```powershell
python -m pip install platformio==6.1.18
python -m platformio --version
python test/provision.py
git check-ignore include/local_config.h
python -m platformio test -e native
python -m platformio run -e link_rx
python -m platformio run -e link_tx
python -m platformio pkg list -e link_rx
python -m platformio pkg list -e link_tx
Get-FileHash .pio/build/link_rx/firmware.bin,.pio/build/link_tx/firmware.bin -Algorithm SHA256
git rev-parse HEAD
```
Provision script asks for TX/RX STA MAC from the owner's own esptool outputs (never paste keys or MACs in PR); creates ignored include/local_config.h with random 16-byte PMK and LMK. Run once, both builds share this config. Keep header and binaries private; don't commit. Init compares actual STA MAC to expected and fails closed if mismatched; only encrypted unicast is implemented. No AP, router, plaintext fallback or automatic send. Native tests do not need local config. Windows native requires g++ on PATH (e.g. MSYS2 UCRT64 GCC); use `g++ --version` to check. If missing, report and install verified host toolchain before native testing. Target build script embeds exact Git HEAD and rejects dirty scoped source. Capture complete build/test logs OUTSIDE repo to avoid dirty source. Do not upload if any build failed or security checks unresolved.

## Read-only security precheck
Before write, enter each bootloader and read eFuse summary only (no burn/write commands).
```powershell
python -m espefuse --chip esp32 --port COM5 --before no_reset summary
python -m espefuse --chip esp32c3 --port COM3 --before no_reset summary
```
Ports may change; verify each. Keep raw output private; report only security status (FLASH_CRYPT_CNT or SPI_BOOT_CRYPT_CNT, ABS_DONE_0/1 or SECURE_BOOT_EN and download restrictions). Stop if security enabled/uncertain, no force. Both owner security checks passed and package list is recorded. RF0 prior preflight and runtime identity accepted by SA in Section 16. Actual runtime role/build/channel/encryption verified in physical logs. Remaining documentary provenance items are explicit in evidence/FINAL_EVIDENCE_CLOSURE.md. No eFuse changes.

## Deployment history and first-install vs app-only update (NOT authorization to flash)
**Current instruction: NO HARDWARE RERUN.** No build, upload, reprovision, restore or configuration changes during final evidence closure. Keep local binaries, config and all original logs/receipts private and unchanged. Historical commands below are documentation only.

RX actual app-only deployment at 0x10000 via PlatformIO esptool 4.5.1 succeeded, hash verified; see evidence/deployment/RX_upload_20261201_194549.sanitized.log. This worked with the existing RX boot/partition setup. A later TX application-only write at 0x10000 was reported successful at write level but did not boot the intended app because the factory layout selected 0x100000 (consistent with reported layout mismatch; not independent root cause proof). Do not use an app-only upload as a first-install migration on a board whose partition map/boot chain is incompatible.

SA HW-CR-001 Sections 10–15 approved a scoped TX four-image first migration only with distinct explicit owner authorization, verified local image/backup guards, manual ROM reset, actual identity/3.3V strap, standalone esptool 4.8.1, COM5/57600/no_reset/no_reset and DIO/40MHz/4MB. Images: bootloader 0x1000, partitions 0x8000, boot_app0 0xE000, application 0x10000. Expected sector ranges and hashes are in evidence/deployment/DEPLOYMENT_HISTORY.md. The exact prospective command and immutable approvals remain in latest main Task Sections 10–15. R2 4.5.1 connection failed, consumed attempt 1/1; R3.2C 4.8.1 read-only recovery accepted. R3.3 historical Owner report: GO, four writes verified, exit 0, consumed 1/1; original receipt/full TX write log not retrieved. TX runtime role/build/SDK/channel/encryption PASS observed. Do not infer raw deployment proof from runtime PASS, and do not issue or reuse any authorization. No erase-all, separate NVS erase, force, eFuse, retry or restore. Future app-only update only after a matching existing bootloader/partition/OTA layout is established and a new scoped owner/SA authorization is obtained. Stop on any mismatch.

TX manual ROM download: inner-left red + outer-right red + BOOT held while EN press/release; then release. Normal TX boot: inner-left red ONLY during EN reset, release after reset. RX BOOT+RESET for ROM, RESET alone for normal boot. These historical procedures remain documented for a separately authorized future deployment, not commands to execute now.

TX rollback only if required and authorized and security precheck permits: verify local backup size/hash against saved independent original; manual download mode; command from local backup directory:
```powershell
python -m esptool --chip esp32 --port COM5 --baud 57600 --before no_reset --after no_reset write_flash --flash_mode keep --flash_freq keep --flash_size keep 0x0 TX_factory_backup.bin
```
No preliminary erase; full overwrite is destructive and ONLY for rollback. Read back full flash and compare original SHA256, then normal TX reset as above. Recovery procedure not physically validated yet. RX backup explicitly waived. No eFuse changes.

## Physical RF3–RF6 (historical test procedure; completed, do not rerun)
Fit RX antenna according to Seeed instructions; both boards USB only, 0.5–1m apart. Open separate monitors, ideally store raw logs outside repo (PlatformIO log2file writes local files; use outside repo or ignored local/ directory). In each monitor send `info` followed by LF to get exact build SHA, role, SDK, verified channel and encryption readiness even if startup banner missed. If INIT_FAILED, mismatch or channel not OK, stop. Record conditions and firmware hashes. No secrets in logs.
One run per boot. Reset both before every new mode; choose a fresh nonzero 8-hex-digit run ID on both (never reuse). Start RX first then TX with exactly same command: `start XXXXXXXX s` (replace X with same actual hex ID). After TX_DONE, send `end` to RX, then `dump` to both for full timestamped slot/receive traces. No serial commands during measurement. Capture both logs including startup and transitions.
- RF3 mode s: 10 scheduled slots; require 10 consecutive matched sequences and RX valid data. Check no accepted duplicates.
- RF4 mode b: 1200 slots at 50ms over 60s plus bounded 500ms drain. TX starts 1s after command. Require >=1188 unique matching ACK / ALL 1200 scheduled slots, p95 <=100ms, no LINK_LOST during baseline interval and no accepted malformed/duplicate frames. RX intentionally continues watchdog after final slot: terminal LINK_LOST after cessation is recorded, not hidden; distinguish terminal loss from in-run loss using receiver trace, sequence and relative local time. If ambiguous, gate remains unproven. No cross-clock one-way latency. TX_SLOT outcome S accepted send, K skipped, E send API error, N intentional invalid version in negative mode. Trace timestamps use local monotonic millis. RTT nearest-rank min/p50/p95/max; no matching ACK means RTT unavailable. Check TX scheduled=skipped+attempted; attempted=send_error+accepted sends; count MAC callbacks and queue drops, pending, late/outside and unexpected separately; report loss=(1200-ack_unique)/1200. RX unique, max_gap_ms and all rejections reported. No retries in baseline. Trace overflow or unexplained counters require investigation.
- RF5 mode p: 230 scheduled slots, three 50-slot intentional pauses (slots 21–70,91–140,161–210; 2.5s each). Verify three in-run loss/recovery transitions, actual detection delay <=500ms, fresh data recovery; inspect local RX gaps/timestamps. Terminal loss after run is separate. Then reset both, new ID, mode s; record both boot banners and fresh successful DATA/ACK.
- RF6 mode n: 90 slots, valid 1–20, wrong-version 21–70, valid 71–90. RX rejects wrong version (Result enum version=3), no ACK/age refresh during invalid stream; TX unexpected ACK must be zero; compare rejection timestamps and last_valid_ms, verify recovery after slot 70. Wrong peer/run/duplicate covered by host only unless separately executed. Channel mismatch optional, NOT_RUN. No persistent changes to known config.
Save separate raw logs, sanitized copies for evidence, and computed JSON/CSV summary before SA final review. Don't claim RF PASS from source or compile.

## Scope
Only experiments/espnow_link changes. No original ESP-FLUTTER code/assets copied. No production flight pairing, ARM/STOP, servo/PWM/ADC, joystick, GPIO writes, battery or PCB. New dependencies are pinned Arduino/ESP-IDF and Unity for host only; transitive package lists recorded in evidence/owner-console-excerpts.log; actual native GCC version and PlatformIO Core version not yet recorded. RF-IF-001 experimental handoff submitted; no production approval. Revert scoped commits on feature branch if needed; no force push, self-merge or Design/Task edits.
