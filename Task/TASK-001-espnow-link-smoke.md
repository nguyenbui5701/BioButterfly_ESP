# TASK-001 — ESP-NOW Bidirectional Communication Smoke Test

**Version:** 1.0 | **Issued:** 2026-11-24 | **Owner:** AI-SW | **SA:** design/review owner | **Priority:** P0  
**Status:** PHYSICAL_LINK_PASS / FINAL_EVIDENCE_CLOSURE_PENDING / NO_HARDWARE_RERUN  
**Base branch:** main (fetch latest containing this task)  
**Feature branch:** feature/task-001-sw-espnow-link-smoke  
**Approved design SHA:** 5f133d4e63fd2aa14085600e6742a847f151ea4e  
**Owner approval record:** 0cac45ae57ab9534911f239d3a526e7497de9681 (Design/06_DECISIONS_AND_ROADMAP.md, ADR-019)  
**PR:** [#1](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1); one focused PR, title [TASK-001][AI-SW] ESP-NOW bidirectional link smoke test.  
**Peer consultation:** AI-HW for board identity, USB/programming safety and factory-firmware preservation; AI-3D not required.

## 1. Goal

Implement and verify a small isolated **two-way ESP-NOW DATA/ACK link** between the owner's actual ESP32 gamepad TX and standalone XIAO ESP32-C3 RX. Establish whether both real boards can exchange valid data reliably and report link interruption. This is NOT production flight firmware or a complete safety supervisor. No prerequisite closure of the unrelated horn/PCB/power gates is implied.

## 2. Mandatory reading / precedence

First read current Design/AGENTS.md, Design/05_AI_WORK_RULES.md (scoped-approval clarification), Design/08_MULTI_AGENT_RULES.md and this Task. Confirm ROLE=AI-SW, TASK=001, exact approved SHA and permitted paths in your first response.
Read the immutable approved snapshot at 5f133d4e63fd2aa14085600e6742a847f151ea4e:
- [20_ESPNOW_LINK_SMOKE_PRETASK_PLAN.md](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/5f133d4e63fd2aa14085600e6742a847f151ea4e/Design/20_ESPNOW_LINK_SMOKE_PRETASK_PLAN.md) — normative technical design, full RF0–RF6 and acceptance.
- Design/11_SENIOR_SOFTWARE_AGENT.md; 01_REQUIREMENTS.md; 03_SYSTEM_ARCHITECTURE.md; 04_HARDWARE_AND_SAFETY.md; 06_DECISIONS_AND_ROADMAP.md; 12_AS_BUILT_INPUTS_AND_BLOCKERS.md; 13_ESP_NOW_DUAL_FIRMWARE_RULES.md.
- Current approval record: [ADR-019](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/0cac45ae57ab9534911f239d3a526e7497de9681/Design/06_DECISIONS_AND_ROADMAP.md).
- Official Espressif ESP-NOW documentation for exact pinned SDK: https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/network/esp_now.html and https://docs.espressif.com/projects/arduino-esp32/en/latest/api/espnow.html.

Follow AGENTS.md read order for other applicable docs. The pinned plan's historical PENDING status is superseded by ADR-019 only; technical requirements are unchanged. If rules conflict, stop affected work and raise to SA, never broaden the scope. Do not import ESP-FLUTTER code/assets; only study reference if needed, subject to licensing.

## 3. Preflight and implementation sequence

S01 — Identify actual TX chip/module, flash size, USB/programming/boot method and existing firmware using owner photos or read-only tooling; verify actual XIAO ESP32-C3 target profile, USB CDC/boot behavior and safe independent USB power. Record exact board IDs and SDK versions. No assumed generic DevKit or joystick pins.
S02 — Implement portable codec and link-state/counter helpers, native tests and golden vector. RX build may proceed independently if TX identity remains blocked; explicitly mark TX actual target build/test BLOCKED.
S03 — Implement distinct TX and RX firmware environments with pinned PlatformIO toolchain and board profiles. Use same local channel, run ID and peer provisioning. Encrypted unicast is expected where supported; unencrypted bench mode requires separate explicit owner/SA permission, marked NO_AUTHENTICATION.
S04 — Run host tests and both actual-target builds. Submit logs, exact build SHA and upload/recovery steps.
S05 — Owner/builder executes physical RF3–RF6 after RF0 and safe flash authorization. AI-SW provides exact commands and explains how to collect separate serial logs and results. If hardware not accessible, submit honest NOT_RUN/BLOCKED evidence and keep task open.
S06 — Submit one PR containing scoped source/test/report; SA reviews exact PR head separately. No self-merge or task cleanup by AI-SW.

**Physical stop condition:** before flashing TX, check factory firmware preservation; obtain owner's permission to overwrite after providing verified backup/recovery instructions (backup/verify where supported; if preservation required but unavailable, stop). Never erase entire flash or NVS as routine. USB power only from documented safe inputs, no attached servo, flight PCB, battery 2S or external actuator, no dual power. No GPIO writes/PWM/ADC/external pin probing. Physical hardware claims must come from real logs.

## 4. Strict writable path allowlist

Only create/edit files within experiments/espnow_link/:
- platformio.ini: link_tx, link_rx and native test environments; explicit source filters and pinned platform/core/dependencies.
- include/link_protocol.h, src/link_protocol.cpp, src/tx.cpp, src/rx.cpp; minimal related helpers under include/ and src/.
- test/ (portable codec, link state, timer, accounting tests); README.md (preflight, provision, commands, recovery, troubleshooting); .gitignore (local secrets and build outputs); evidence/ (sanitized raw logs, manifests, summary).
Everything else READ ONLY: Design/, Task/, Hardware/, Mechanical/, existing source or unrelated paths. No committing real MAC addresses, peer identities/keys, binaries, local secrets or fabricated logs. No Web UI, AP, BLE, joystick, real ARM/DISARM/STOP, flight session/pairing protocol, servo, PWM, ADC, 2S, CAD or PCB work.

## 5. Protocol contract — LINK_TEST_V1

Fixed 16 bytes, explicit little-endian encoding, unsigned fields, no raw C++ struct casting. Offset 0 magic u16=0xB17E, 2 version u8=1, 3 kind u8=1 DATA or 2 ACK, 4 run_id u32 nonzero, 8 seq u32 starting 1 strictly increasing, 12 pattern u32=seq XOR 0xA5A5A5A5. ACK echoes all but kind.
Golden DATA vector run_id=0x11223344, seq=1: 7E B1 01 01 44 33 22 11 01 00 00 00 A4 A5 A5 A5; ACK byte 3=02.

- Both in Wi-Fi STA mode without router or AP; same allowed 2.4GHz channel (default proposal 6), actual channel verified; unicast known local peers. Locally provision keys/peer/run IDs without exposing secrets.
- Validate exact length/magic/version/kind/peer/run/pattern and sequence; RX counts only strictly new valid DATA; invalid and duplicate frames do not ACK or refresh last-valid age. TX counts only unique matching ACK for actually attempted/sent seq of current run.
- 50ms nominal period, no retries for baseline. Bounded outstanding tracking, bounded callback queues, account for skipped slots, queue drops and send failures. MAC callback success is not application ACK. Keep callbacks short; no logging flood.
- RX WAITING/LINK_OK/LINK_LOST diagnostics only; proposed stale threshold 450ms, nominal check <=10ms; measured detection <=500ms. Valid same-run data may restore diagnostic link after pause; after either reboot end run, explicitly provision fresh run_id on both endpoints. No automatic pilot behavior.
- RTT measured on TX local monotonic clock from accepted send attempt to matching ACK; no cross-clock one-way latency claim. Report actual valid RX gaps and timestamps. See full pinned design for remaining normative details.

## 6. Acceptance gates (all required; initial status NOT_RUN)

| ID | Acceptance | Evidence required |
| --- | --- | --- |
| RF0 | Actual TX/RX identities, safe USB, preservation and programming procedure, local peer setup, pinned SDK | Board marking/identification, verified commands, owner permission where overwrite required |
| RF1 | Host unit tests pass (golden bytes, roundtrip, malformed lengths/types/version, peer/run/pattern, duplicate/reverse, invalid ACK, timeout, counter accounting) | Actual native test command + raw output |
| RF2 | Both exact actual-board target builds pass, distinct role banners, no actuator/ADC/PWM code | Build logs and code audit; firmware SHA/toolchain |
| RF3 | 10 consecutive unique correct DATA/ACK pairs at 0.5–1m, same channel, no duplicate counts | Separate TX and RX logs |
| RF4 | 60s nominal 20Hz, exactly 1200 scheduled slots, >=1188 unique matched ACKs (>=99% of ALL slots), RTT p95 <=100ms; no payload mismatch, LINK_LOST, accepted duplicate/wrong frames | Raw logs, counts including skipped/attempted/send-error/MAC-success/RX-unique/ACK-unique/queue-drop, loss, RTT min/p50/p95/max, maximum RX gap, conditions and bounded 500ms drain; late/ignored separate |
| RF5 | 3 TX pause/resume cycles >=2s, RX loss detected <=500ms from last valid DATA, no false freshness, recovery by fresh DATA; restart both and establish fresh run | Receiver monotonic timestamps, actual detection delays and restart logs |
| RF6 | Real-radio wrong run/version or duplicate frame rejected without ACK/age refresh; optional channel mismatch if safe | TX/RX logs showing rejection and subsequent known-config restoration; report unexecuted host/physical cases separately |

No rounding up failed measurements, retries hidden in baseline, denominator based only on successfully sent frames or acceptance threshold changes without approval. If any required gate fails or is blocked, report cause, next action and actual scope; do not claim LINK_TEST_PASS. Full detailed plan at pinned Design/20 governs.

## 7. Local run commands and builder handoff

From repository root, cd experiments/espnow_link. Verify commands against actual selected toolchain and board profiles, then document in README:
- pio test -e native
- pio run -e link_rx
- pio run -e link_tx
- pio run -e link_rx -t upload --upload-port <RX_PORT>
- pio run -e link_tx -t upload --upload-port <TX_PORT>
- pio device monitor --port <PORT> --baud 115200 (separate monitors; board-specific CDC if needed)
These are proposed commands, not claims of successful build/upload. Never guess COM port, flash size or board identity. Provide owner with actual run order and a concise checklist for RF3–RF6, including 60s baseline start/end, pause/resume, restart and negative test procedure.

## 8. PR evidence / definition of done

- Task ID, role, pinned design SHA, exact implementation commit SHA, board/environment/build dependency versions, file list and test results PASS/FAIL/BLOCKED/NOT_RUN by RF gate.
- Raw sanitized TX/RX serial logs with timestamps, machine-readable summary CSV/JSON and reproducible accounting (denominator, counts, p95 calculation, RX gap and detection time), test run configuration and conditions.
- Recovery/reflash instructions, no secrets, licensing statement and known limitations. RF-IF-001 experimental handoff records radio channel, protocol rev, toolchain, actual board IDs, measured link results and unresolved issues; it is not a production interface approval.
- Create one PR against main and report URL. AI-SW must not modify Design or Task, change thresholds or merge its own PR.
- SA reviews exact head in isolated ReviewPR/PR-N, posts review decision and findings. If missing required evidence, keep Task open; if BLOCKER/MAJOR, retain review checkout and append remediation to this task. If approved with all required RF gates supported, clean exact review checkout and remove assigned task via SA commit, preserving audit history. Owner decides merge.

Next task planning only after SA review and LINK_TEST_PASS. Mechanical/PCB/battery/flight gates remain blocked regardless of RF result.

## 9. SA checkpoint review and AI-HW handoff — 2026-11-24

Reviewed PR head f06a9c855cfad1adcd4edc1ed6c932dd9cb51c07, build source 1076bfbc9fb20f05560339d9010205ac4b130207. [SA comment](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7124465544). Verdict SA_BLOCKED / S05_REQUIRED, not approved for merge. RF1/RF2 owner-reported PASS; RF0 final local check pending, RF3–RF6 NOT_RUN. Git clone to isolated ReviewPR failed DNS; API source review only, no SA rerun. Keep task and draft PR. Do not repeat validated steps unless source/config/artifacts change or evidence contradicts.

- SA-001: AI-HW assists RF0/S05 as consultant, not code owner. Check standalone USB-only bench, RX antenna, actual ports, existing private TX backup and unchanged shared local provisioning and binary hashes without exposing secrets. Owner overwrite consent already recorded conditional on RF0; no repeated consent request for same scope. Respect documented TX reset/strapping and 57600 upload, no eFuse changes or flash-wide erase. Verify runtime role/build/channel/encryption after safe upload. Stop on mismatch/error.
- SA-002: AI-SW retains implementation, instructions and evidence/PR ownership; owner runs physical RF3–RF6, AI-HW supports setup/troubleshooting. Resume the exact checkpoint at the reviewed head, preserve existing artifacts, collect separate raw TX/RX logs and computed summaries, reconcile skipped/attempted/ACKs, RTT p95, loss detection and invalid frame rejection. Distinguish terminal cessation from in-run LINK_LOST. Retest only affected gate if needed. No LINK_TEST_PASS until all gates supported.
- SA-003: AI-SW updates PR description and evidence/status.json to match latest results and exact tested source SHA, commits sanitized evidence, requests SA re-review. No merge or cleanup before SA review.
- AI-HW may study existing PCB documentation in read-only mode independently, but no new Task, PCB assembly/power, joystick mapping, servo or battery integration authorized by this handoff.

## 10. HW-CR-001-TX-FULL-FLASH — S05.4-R2 (2026-12-01)

Normative scoped SA disposition and exact four-image SHA256 manifest: [PR #1 SA comment](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7311996496). Build SHA 1076bfbc9fb20f05560339d9010205ac4b130207; PR HEAD f06a9c855cfad1adcd4edc1ed6c932dd9cb51c07. RF0 preflash/RX upload/RX runtime/TX app write PASS per submitted AI-HW CR (raw evidence not yet in Git); TX runtime BLOCKED. Factory boot at 0x100000 versus app-only write at 0x10000 is consistent with reported mismatch. Historical S04 evidence remains intact. No independent hardware run or binary verification by SA.

**SA_CONDITIONAL_APPROVAL; Owner explicit GO required before any new write.** Scope: one TX four-image write with existing binaries and unchanged private config, esptool 4.5.1, verified COM5, 57600, DIO/40MHz/4MB, manual download and normal boot. Owner must accept replacement of bootloader/partition map/OTA selection, sector erasures and factory data loss risk. Original backups remain private and immutable; verify both against recorded hash. Restore NOT_RUN and requires separate authorization.

| Offset | File | Bytes | SHA256 |
| --- | --- | ---: | --- |
| 0x1000 | bootloader.bin | 17536 | 3D234A7471F67B013686DABD4DEE7C1FA915C9928463616A94BC9297ACF1ABF8 |
| 0x8000 | partitions.bin | 3072 | 148B959CBFF1C38AA8E1D5C0BA9D612C54997B945E56A63F41223EEF650653A1 |
| 0xE000 | boot_app0.bin | 8192 | F94C5D786A7A8FAB06AC5D10E33BF37711A6697636DC037559EA19CC410A17F0 |
| 0x10000 | firmware.bin | 762016 | 5A0C5149B85D60A18CAAEFFECB74F51A2E9D4ACC0E9CBDAFA05386E4D12B78EB |

Before write: rehash all four, verify same pinned TX build/package provenance, decode actual partitions.bin with matching SDK, check app0 location/capacity, OTA data size/offset, chip images/headers, no overlap/out-of-range and erase-sector map against old/new layout. Supporting hashes newly recorded (not historical S04 verification). Expected half-open sector ranges 0x1000–0x6000, 0x8000–0x9000, 0xE000–0x10000, 0x10000–0xCB000; no extra erase. Verify USB only, no actuator, actual device/port and 3.3V strap. No rebuild, reprovision, RX writes, full erase, force, eFuse changes, separate NVS erase, auto retry or unapproved rollback. Unwritten factory data can be incompatible; stop on NVS/boot/init error rather than silently erase. Capture full write verification and exit status; account for boot header overrides. Manual normal boot; require ROLE=TX LINK_TEST_V1 ready=1, exact build SHA, SDK v4.4.7 (dirty suffix accepted), actual channel 6/channel_ok=1, encrypted=1 and RADIO_READY.

AI-HW executes with owner after GO; AI-SW records sanitized S05 evidence and corrects README first-deployment vs app-only update procedure. Preserve R1 failures; RF1/RF2 retained if unchanged artifacts, RF3–RF6 NOT_RUN until both runtime-ready. Stop and return to SA on any mismatch/error. PR stays draft, Task stays open; no merge, no further task. No code modification approved by this CR.

## 11. Owner GO — HW-CR-001 / S05.4-R2 (2026-12-01)

Owner explicitly approved the SA proposal ("duyệt"). [Owner GO recorded on PR #1](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7312041921). The owner-write-authorization gate in Section 10 is CLOSED; all other technical preflight, exact manifest, execution and STOP conditions remain unchanged. Owner authorizes one TX four-image deployment, replacing bootloader, partition table, OTA selection and application within the approved erase-sector scope, accepting corresponding factory-data-loss risk. No separate NVS erase, force, eFuse change, full erase, restore, retry, RX write, rebuild or reprovision authorized. AI-HW proceeds only once local preflight passes, retains R1/R2 evidence and stops on discrepancy. RF3–RF6 may proceed after TX runtime acceptance and RX readiness; AI-SW owns Git evidence and PR. No additional consent for this exact write is needed. No physical flash or runtime PASS inferred from approval; PR and task remain open.

## 12. SA evidence exception — S05.4-R2.1 (2026-12-01)

**R2.1_PASS_WITH_ACCEPTED_EVIDENCE_EXCEPTION / R2.2_HARDWARE_PREFLIGHT_GO.** [SA decision](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7312570797). S04 owner-console-excerpts.log and status.json at PR HEAD f06a9c855cfad1adcd4edc1ed6c932dd9cb51c07 document two independent 4MiB reads and historical hash equality, with private full digest withheld. AI-HW reports both original files remain, exact sizes 4194304 each, current SHA256 equality and binary/layout/header/sector/toolchain preflight PASS. Historical full digest unavailable; historical byte identity NOT_VERIFIED, restore NOT_RUN. SA inspected Git evidence and accepted current report as scoped risk-based alternative, without independent local file verification. This exception supersedes only Section 10's requirement to compare current digests to the unavailable historical digest. Privately retain current hash/check time as new baseline (not historical digest), preserve originals and separate private copy, retain historical evidence. Stop on mismatch, file modification or evidence of corruption/replacement. Do not disclose backup hash or bytes; no new factory read of modified TX as substitute.

Proceed R2.2 under existing Owner GO. No change to manifest, sector map, hardware preflight, authorized write scope or STOP conditions. AUTHORIZED_FLASH_ATTEMPTS=1 / CONSUMED_FLASH_ATTEMPTS=0 (reported) / BACKUP_RESTORE=NOT_RUN / SOURCE_CHANGES=NONE. One authorized write only after R2.2 passes; consume attempt upon initiation of write even on failure; no retry. No rebuild, reprovision, RX write, erase-all, separate NVS erase, force, eFuse or restore. TX runtime BLOCKED; RF3–RF6 NOT_RUN. AI-SW records sanitized evidence; PR and Task remain open. No local flash or restore performed by SA.

## 13. S05.4-R2.3 STOP and R3 Connection Recovery — 2026-12-01

[SA decision](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7312925031). R2.1 exception retained; R2.2 hardware preflight PASS per Owner evidence. AI-HW reports R2.3 image guard 4/4, backup baseline 2/2, esptool 4.5.1 COM5/57600, readiness confirmed, connection FAIL Invalid head of packet (0x4E), exit 2; no erase/write evidence, verification/retry/restore NOT_RUN, source NONE. SA accepts STOP, not proof that flash is unchanged. R2 authorization permanently consumed 1/1; preserve receipt and all logs. Stub transition 4.8.1 -> 4.5.1 without fresh ROM reset is plausible but root cause UNCONFIRMED. Local evidence not independently inspected.

**R3_READ_ONLY_GO.** Retain valid PASS evidence. R3.1 close serial monitors, verify actual TX/COM5, USB-only setup, use documented manual ROM download reset with correct 3.3V strap, verify pinned esptool 4.5.1 executable/interpreter. R3.2 execute one ROM-only read-only flash_id with --chip esp32 --port COM5 --baud 57600 --before no_reset --after no_reset --no-stub; expect correct chip/rev, flash ID/4MiB, private identity match if emitted, 3.3V strap evidence, exit 0. If PASS, fresh manual ROM reset and one read-only flash_id via same pinned tool's default stub path (RAM stub only); require successful stub startup, correct flash identity and exit 0. If either check fails, STOP, no automatic retry or tool/baud escalation. Preserve full private logs, publish only sanitized evidence. Connection recovery PASS does not establish root cause.

**R3 write authorization NOT ISSUED.** R3 AUTHORIZED_FLASH_ATTEMPTS=0 / CONSUMED_FLASH_ATTEMPTS=0. A new one-use write requires R3 connection PASS, separate SA admission and explicit Owner GO; R2 receipt cannot be reused. Any later authorized write must begin from fresh manual ROM reset, not retained stub; immediate identity/port readiness and image/backup guards unchanged. Preserve Section 10 four-image manifest, erase-sector scope and all STOP conditions. No rebuild, reprovision, RX write, erase-all, separate NVS erase, force, eFuse change, restore or automatic retry. TX runtime BLOCKED, RF3–RF6 NOT_RUN. AI-SW owns Git evidence, Task and draft PR stay open; no merge or new task.

## 14. R3.2C deployment tool change and focused stub verification — 2026-12-01

[SA decision](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7313161558). AI-HW reports passive ROM boot PASS; esptool 4.5.1 ROM-only FAIL; esptool 4.8.1 ROM-only successful identification at COM5/57600, ESP32-D0WD-V3 v3.1, device 4016, 4MiB, 3.3V strap. Preserve 4.5.1 STOP and subsequent observation separately; no retroactive authorization; ROOT_CAUSE=UNCONFIRMED. SA reviewed Git governance and submitted report, not local raw logs/device. 

**SA_481_DEPLOYMENT_TOOL_CHANGE_ACCEPTED / R3_481_STUB_READ_ONLY_GO.** This section supersedes 4.5.1 deployment tool selection only for R3 recovery and a separately authorized future TX write; pinned PlatformIO build package, SDK, firmware SHA, four binary hashes, offsets, sector map, private configuration and DIO/40MHz/4MB/57600 remain unchanged. Use exact standalone 4.8.1 interpreter/module from successful identification; record version/path privately. Fresh manual ROM reset, verified straps/COM5/USB-only setup, closed monitors. Exactly one default-stub read-only check: <verified Python> -m esptool --chip esp32 --port COM5 --baud 57600 --before no_reset --after no_reset flash_id (omit --no-stub). Require 4.8.1 banner, successful stub upload/start, correct chip/revision, manufacturer 0x5E/device 0x4016, 4MB, private identity match where emitted, retained 3.3V strap evidence, exit 0. Capture full private log and sanitized receipt. No persistent flash writes; STOP on failure; no retry/escalation. Do not repeat successful 4.8.1 ROM-only observation if evidence remains valid.

After stub PASS, submit connection evidence and exact proposed 4.8.1 write command (NOT executed) with current image/backup guard and unchanged erase-sector map/header settings. Separate SA admission and explicit Owner GO required before new one-use flash authorization; fresh manual ROM reset before future write. R2_AUTHORIZATION=CONSUMED 1/1; R3_AUTHORIZED_FLASH_ATTEMPTS=0; R3_CONSUMED_FLASH_ATTEMPTS=0. No rebuild, reprovision, RX write, erase-all, separate NVS erase, force, eFuse change, auto retry or restore. TX runtime BLOCKED, RF3–RF6 NOT_RUN, Task/PR open. AI-SW owns sanitized evidence and PR. No local physical action by SA.

## 15. R3.2C acceptance and R3.3 fast-track deployment — 2026-12-01

[SA decision](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7313346991). AI-HW reports standalone esptool 4.8.1 default stub PASS, verified private identity, ESP32-D0WD-V3 v3.1, 5E/4016, 4MiB/3.3V, COM5/57600, exit 0, fresh ROM reset, private log and sanitized receipt saved, no persistent write. SA accepts connection recovery on reported evidence, not independent local verification. Preserve all R2/R3 STOP evidence and interpreter-resolution incident; no retroactive 4.5.1 PASS; ROOT_CAUSE=UNCONFIRMED. No additional ROM/stub checks or root-cause investigation required absent discrepancy.

**R3.3_TECHNICAL_APPROVAL / OWNER_GO_PENDING.** From experiments/espnow_link, approved prospective PowerShell command (NOT authorized for execution until explicit Owner GO):
```powershell
& 'C:\Python\Python310\python.exe' -m esptool --chip esp32 --port COM5 --baud 57600 --before no_reset --after no_reset write_flash -z --flash_mode dio --flash_freq 40m --flash_size 4MB 0x1000 .pio/build/link_tx/bootloader.bin 0x8000 .pio/build/link_tx/partitions.bin 0xE000 D:/PlatformIO/packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin 0x10000 .pio/build/link_tx/firmware.bin
```
Keep Section 10 exact hashes, offsets, erase-sector scope and build SHA 1076bfbc9fb20f05560339d9010205ac4b130207. Final image guard 4/4, current private backup baseline guard 2/2, verify interpreter/version/port/identity and USB-only readiness, fresh manual ROM reset. R2 consumed 1/1; R3 authorized/consumed 0/0 until Owner GO; separate one-use receipt, consume on write launch even if failed. Capture full log, all four built-in verifications and exit 0; account for boot header changes. No redundant extra readback if evidence is sufficient. STOP on mismatch/failure; no rebuild, reprovision, RX write, erase-all, separate NVS erase, force, eFuse change, retry or restore.

**Owner-directed fast track:** after explicit GO, run R3.3 write, manual normal boot, TX runtime acceptance, existing RX readiness, RF3–RF6 in one continuous sequence, no separate SA review between PASS gates. Preserve original RF criteria, report failures rather than waive them. No repeated preflight except mutable final guards. AI-SW submits one consolidated evidence/README update and final SA review. Actual joystick is not implemented in LINK_TEST_V1 (synthetic only). Parallel read-only preparation of next gamepad input proposal allowed: verify GPIO/ADC1 axes and strap constraints, button map, calibration, encrypted TX->RX serial-display MVP, no actuator. No next implementation Task or source changes until existing Task acceptance and scoped design approval. No PCB/servo/2S work. PR draft, Task open; TX runtime BLOCKED and RF3–RF6 NOT_RUN until real evidence.

## 16. Physical link evidence acceptance — 2026-12-01

[SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7314326837). Owner-supplied TASK001_RF4_RF6_EVIDENCE.zip SHA256 3e140968d5714406b006adfa9cf79be80765006e18a1605bf1f58ced9eba1855, 30 entries, CRC clean. Exact runtime build 1076bfbc9fb20f05560339d9010205ac4b130207; PR head f06a9c855cfad1adcd4edc1ed6c932dd9cb51c07. Both roles ready, encrypted channel 6, SDK v4.4.7-dirty. SA independent offline raw trace/CSV/summary reconciliation confirms RF4 1200/1200 ACK and RX, RTT 3/5/9/40ms min/p50/p95/max, max gap 77ms, zero in-run losses; RF5 80/80 attempted sends acknowledged, 150 intentional skips, three 450ms detections and fresh recovery, reboot 10/10; RF6 50/50 intentional wrong-version rejects, unchanged last-valid time, no invalid ACK and 40/40 valid ACK. RF5 reboot mode s accepted as functional RF3 equivalent, subject to documenting actual bench conditions. Terminal losses separate. RF1/RF2 retained on previous evidence; no independent hardware execution or flash readback by SA.

**PHYSICAL_LINK_PASS / FINAL_EVIDENCE_CLOSURE_PENDING / NO_HARDWARE_RERUN.** AI-SW completes one documentation/evidence-only submission: sanitized archive contents and manifest, actual USB-only/0.5–1m test conditions (unknown if not recorded, no guessing), existing explicit R3.3 Owner GO, one-use receipt and actual consumed status, sanitized full upload/verification/sector/exit evidence, retained R2/R3 STOP records and RF0/host provenance; update status.json, README first-install deployment, PR description and experimental RF-IF-001. No retroactive authorization or fabricated receipt; report missing evidence honestly. No rerun, rebuild, reprovision, flash, restore or config change. Final SA exact-head review required after push; PR remains draft and Task open until evidence closure. Next priority TASK-002 minimal actual joystick/buttons to encrypted ESP-NOW C3 serial display, read-only design preparation permitted in parallel, no new implementation before closure and scoped approval; no actuators/PCB/2S. No merge or cleanup yet.
