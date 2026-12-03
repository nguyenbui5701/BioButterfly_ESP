# 06 — Architecture Decisions, Design Gates, Roadmap and Review Ledger

**State:** DESIGN_DRAFT (full product) / TASK_001_SCOPED_DESIGN_APPROVED. **Last reviewed:** 2026-11-24.  
**Full product design remains unapproved. The owner has explicitly approved the limited TASK-001 ESP-NOW communication experiment only; see the scoped approval record below.** Entries marked PROPOSED are not finalized design decisions. Do not issue Task files or implement firmware against this draft without owner sign-off.

## 1. Design decision records

| ID | Proposed decision | State | Reason / conditions |
| --- | --- | --- | --- |
| ADR-001 | Start with XIAO ESP32-C3 | PROPOSED | Default target in reference; physical board/pins not yet verified |
| ADR-002 | Arduino framework + PlatformIO, pinned build | PROPOSED | Repeatable ESP32 toolchain, host tests separate from hardware |
| ADR-003 | Mobile-first local AP/web pilot concept | SUPERSEDED_DRAFT | Owner now intends ESP-NOW gamepad as M0 pilot; web may later support disarmed-only config/telemetry |
| ADR-004 | WebSocket v1 as pilot source | SUPERSEDED_DRAFT | ESP-NOW TX/RX bind/session/version proposal now takes precedence; no second active pilot |
| ADR-005 | Two SDS1601 servo wing actuation | OWNER_HARDWARE_REPORTED / FIT_VALIDATION_PENDING | SDS1601 nominal 25T Ø4.9 confirmed by owner; printed direct-mating plastic horn chosen, tooth geometry and fatigue not yet tested |
| ADR-006 | Device-side fail-closed safety state machine, boot DISARMED | PROPOSED | Safety must not depend on phone, Wi-Fi or UI refresh |
| ADR-007 | Separate flight-weight frame and optional removable aesthetic shell | PROPOSED | Reduce first prototype mass and simplify access |
| ADR-008 | Phase 0 bench validation before tethered/free flight | PROPOSED | No assumption that working firmware produces flyable vehicle |
| ADR-009 | Reimplement modular firmware contracts rather than wholesale copying ESP-FLUTTER | PROPOSED | Reference license is noncommercial and original code has broad coupling |
| ADR-010 | Use original wing reference as study material, create original approved CAD for our geometry | PROPOSED | Mass/scale and asset licensing decisions remain open |
| ADR-011 | Phone-only M0, defer ESP-NOW/ELRS | SUPERSEDED_DRAFT | ESP-NOW selected by owner; ELRS and other controllers remain out of M0 |
| ADR-012 | SA + 3 senior specialist AI roles (3D/HW/SW), shared interface/handoff contracts and isolated PR ownership | PROPOSED | Design/AGENTS.md and 08–11 define working protocols; no specialists automatically instantiated |
| ADR-013 | Primary M0 radio control = ESP-NOW gamepad TX -> XIAO ESP32-C3 RX | OWNER_DIRECTION / TECH_DESIGN_PENDING | Actual TX board/firmware unknown; design/approval gates per 13; optional web is not active pilot |
| ADR-014 | Preserve existing ARMV5, FC Mount V5 and PCB V1.1 as immutable source baselines | OWNER_INPUTS_RECORDED / DESIGN_PENDING | SHA and failures in 12; horn compatibility, rod-fit and PCB electrical audit blocked |
| ADR-015 | No PCB power/print/coupling work without domain gates and physical evidence | PROPOSED | 14 and 15 gate physical assembly; owner authorization is separate from doc commits |
| ADR-016 | **Fully 3D-printed** SG90-style derived horn directly mating SDS1601 spline; **3 collinear lever holes**, 2 aligned wing-arm holes, 2 installed bolts per wing | **OWNER_CONCEPT_CONFIRMED / DIMENSIONS_PENDING** | Owner explicitly selected all-plastic horn (no metal insert) and straight-line hole geometry; **25T/Ø4.9mm nominal & Bambu Lab A1 confirmed 2026-11-24**. **Owner-approved H1/H3 7mm apart (3.5mm adjacent)**; M1.6/Ø1.8mm remains a proposed fastener/bore size. Actual tooth form/fit, installed nozzle, filament, fatigue, retention screw and bolt length NOT approved; Design/16 and 17 |

| ADR-018 | Owner reports physical spline already available; horn plastic only | OWNER_DIRECTION / MOUNT_INTERFACE_PENDING | No separate printed male servo spline. Determine if existing spline means bare SDS1601 shaft (needs horn female cavity) or separate owned mating coupler (horn interfaces to coupler); P7 hole pitch unchanged. See Design/19. |
| ADR-017 | Reuse research from mezger customizable servo arm with source-verified SDS1601 custom 25T/4.9 and explicit 3-hole count | **OWNER_APPROVED_P7 / CAD_VALIDATION_PENDING** | Owner selected **Option B/P7: 3 collinear holes, 3.5mm adjacent pitch, 7mm H1/H3**, with only H1/H3 bolted and two ARM holes. Screenshot P12 (6mm/12mm) is NOT selected. 3F source is 25T/5.92mm, SG90 21T/4.9mm; custom measured spline still required. License LGPL-2.1, Design/18. |

**Approval mechanics:** Owner explicitly approves/rejects each major decision, SA updates state to ACCEPTED, DEFERRED or REJECTED, includes date and approval note, then commits Design baseline SHA. Approval of a draft is NOT inferred from silence or Git commits.

## Agent team and design handoff gate

- Read [AGENTS.md](AGENTS.md) before assigning an agent.
- **AI-3D** mechanical/print; **AI-HW** electrical/power; **AI-SW** firmware/UI; **SA** coordinates and reviews all.
- All three agents follow [08_MULTI_AGENT_RULES.md](08_MULTI_AGENT_RULES.md) with MECH-IF-001/002, ELEC-IF-001, SW-IF-001 versioned handoffs.
- Agent rules creation **does not approve MVP, hardware, interface revisions, tests, PRs or new Task**.
- Cross-domain changes must go to SA for impact analysis before code/CAD/schematic change.

## 2. Proposed project phases and implementation order

| Phase | Outcome | Hard gate before advancing |
| --- | --- | --- |
| D0: Discovery / design | Requirements, UI, architecture, power and safety design reviewed | Owner design approval, reference/license decision |
| D1: Host-only logic foundation | **TX/RX ESP-NOW wire contract** + fake-clock state machine + invalid/replay test vectors | Unit-test proof STOP, timeout, pairing/replay, version and numeric validation |
| D2: Dual ESP32 bootstrap | **Two separate builds**: real gamepad TX and XIAO ESP32-C3 RX; safe receiver boot | Both actual board pin maps/versions and no-motion reset evidence |
| D3: PCB/arm input verification then power/servo | Inspect four-layer Gerber V1.1 + BOM/net and horn/rod fit; only then servo neutral/endpoints, battery monitor | PCB-A0..A4, MECH-G0..G3, HW-G0..G3 and measured servo current/voltage/temperature |
| D4: ESP-NOW control link | TX/RX pairing, peer/session, joystick and button mapping, telemetry/diagnostics (web optional later) | Radio mismatch/restart/loss, duplicate seq, watchdog and STOP proofs |
| D5: Two-wing bench tuning | Flap waveform, bounded steering, tuning UI and profiles | HW-G4 + repeatability, no overload, control evidence |
| D6: Tethered flight investigation | Lift/steering/CG/weight measurements and hypothesis log | HW-G5; reject unsafe combinations, revise mechanical design |
| D7: Controlled free-flight candidate | Limited flight trials and tuning | HW-G6 owner approval and completed risk review |
| D8: Future features | RC transmitter, LED effects, IMU stabilization, OTA | New ADR and individual Task approvals |

Each implementation phase should be split into small tasks with one testable outcome. No automatic jump from build PASS to flight. Phases are **sequence suggestions, not schedule promises**.

## 3. Task issuance and review transitions

DESIGN_DRAFT -> DESIGN_REVIEW -> DESIGN_APPROVED -> TASK_READY -> AI_CODE_IN_PROGRESS -> PR_REVIEW -> (CHANGES_REQUIRED -> PR_REVIEW)* -> SA_APPROVED -> OWNER_MERGE_DECISION -> DONE.

- SA creates one task file in Task/ only when prior gates and approved Design SHA are known.
- Implementation branch belongs to AI Code; PR cannot modify fundamental architecture without an ADR.
- SA reviews in isolated ReviewPR/PR-N checkout, comments on PR and keeps findings auditable.
- No blocker/major finding: post SA_APPROVED, clean **only** the isolated ReviewPR checkout, remove the assigned Task file via Git commit and record review outcome here, as requested by owner. The deleted task still exists in Git history.
- Blocker/major finding: post CHANGES_REQUIRED, keep review checkout and Task, append numbered fixes and regression criteria in the same Task, commit the update; repeat review when AI Code pushes.
- If the environment cannot actually checkout locally, disclose read-only review limitations; do not report build PASS. If unable to post PR comment, do not declare review completed.

## 4. Risks and controls

| Risk ID | Risk | Priority | Control |
| --- | --- | --- | --- |
| R-01 | Servo stall / heating, wing linkage collision | CRITICAL | HW-G3/G4; current logging and measured endpoint clamp |
| R-02 | 2S LiPo charging/balancing and power errors | CRITICAL | Correct 2S charger/protection, physical review, controlled bench source |
| R-03 | Old packets resume unexpected flapping | CRITICAL | Stop latch, fresh-session sequence, no auto-rearm, deterministic watchdog |
| R-04 | Brownout / reboot into active servo motion | HIGH | Safe boot initialization, hardware neutral/power tests |
| R-05 | ADC battery scaling wrong between reference wiring/config | HIGH | Measure actual divider/DMM, reject invalid readings |
| R-06 | UI state does not match device state | HIGH | Ack/device snapshot, stale/disconnected banner, no optimistic arm |
| R-07 | Original code/CAD licensing restricts distribution | HIGH | Reuse review before copying source, PolyForm noncommercial conditions |
| R-08 | Wing weight / aerodynamic performance insufficient | HIGH | Mass and lift budget, test data before making flight claims |
| R-09 | Overly large coupled firmware slows AI Code/review | MEDIUM | Focused modules and small PR tasks |
| R-10 | Worktree collision or accidental PR cleanup data loss | HIGH | Dedicated ReviewPR, worktree-safe removal, no deletion of unrelated paths |

## 5. Required owner design sign-off input

**Needed before marking DESIGN_APPROVED:**
- Confirm or adjust current ESP-NOW gamepad primary M0 scope; two firmwares and optional web diagnostics only.
- Exact gamepad MCU, button/joystick GPIO and currently installed firmware/source (currently unknown).
- Printed horn spline geometry / retaining screw / tooth engagement and cyclic load validation (owner confirmed SDS1601 25T Ø4.9mm; old metal 21T concept superseded); owner-approved P7 3.5mm/7mm two-fastener hole spacing; actual radial placement, bolt size, nut/head clearance and printed joint strength remain pending.
- Four carbon socket fit measurement and print parameters; first physical FC Mount fit plan.
- Gerber V1.1 schematic/BOM/assembly/net confirmation, 2S charge/balance and PCB power safety gate.
- MVP target: stationary/showpiece, bench/tethered, or controlled free-flight ambition.
- Actual board, servo model, pack and buck, if already purchased.
- License intent: hobby/noncommercial only, or possibly commercial distribution.
- Physical style: follow original wing outline or original redesign; expected weight/size constraints.
- Confirm safety-first UI architecture and one-controller-at-a-time policy.

If hardware remains unknown, owner may approve **software design only** and explicitly leave wiring/flight tasks BLOCKED; record the partial scope precisely.

## 6. Release definitions

- **SOFTWARE_PASS** = documented build + tests on named revision. Does not prove output signal, mechanics or flying.
- **BENCH_PASS** = witness results of specific powered safety test at listed board, pack, servo and load; no broader safety claims.
- **TETHER_PASS** = tested tethered lift/steering evidence for specific geometry and environment.
- **FLIGHT_CANDIDATE** = owner approves bounded flight test after all prior gates.
- **REJECT** = safety invariant failed; stop and root-cause before retest.
- **NOT_RUN** = no evidence; never presented as pass.

## 7. SA review audit ledger

| PR | Task | Base/head reviewed | Result | Comment link | Cleanup commit | Date |
| --- | --- | --- | --- | --- | --- | --- |
| None yet | - | - | - | - | - | 2026-11-23 |

Review ledger entries are immutable audit facts; corrections append new records rather than quietly overwriting previous outcome.

## 8. Rules-first update log — 2026-11-23

- Owner-reported available hardware and uploaded source hashes recorded in [12_AS_BUILT_INPUTS_AND_BLOCKERS.md](12_AS_BUILT_INPUTS_AND_BLOCKERS.md).
- New domain gate rules: [13_ESP_NOW_DUAL_FIRMWARE_RULES.md](13_ESP_NOW_DUAL_FIRMWARE_RULES.md), [14_ARMV5_HORN_AND_CARBON_FIT_RULES.md](14_ARMV5_HORN_AND_CARBON_FIT_RULES.md), [15_PCB_V11_ASSEMBLY_AND_POWER_RULES.md](15_PCB_V11_ASSEMBLY_AND_POWER_RULES.md).
- This updates the DRAFT architecture and agent rules; it **does not count as approval of final dimensions, firmware, electronics or powered testing**.
- Explicit user instruction: **WRITE/PUSH RULES FIRST, DO NOT CREATE TASK YET**. Task/ remains absent. This instruction is independent of eventual design approval.

## Horn pre-task design review checkpoint

- [16_HORN_3HOLE_2BOLT_PRETASK_PLAN.md](16_HORN_3HOLE_2BOLT_PRETASK_PLAN.md) records the new uploaded STL SHA, geometric analysis and two fastening alternatives.
- SA preliminary candidate: two M1.6 through-bolts per wing with Ø1.8mm clearance and three provisioned horn holes. No physical strength or fit PASS.
- **Owner approved Option B/P7 on 2026-11-24:** 3 horn holes collinear with **3.5mm adjacent center pitch**, **7.0mm H1-H3 outer installed-bolt pitch**; ARM gets exactly 2 matching holes. Screenshot P12 (6mm adjacent, 12mm outer) is rejected as current target, retained for source audit only. Futaba 3F preset remains Ø5.92mm vs SDS1601 Ø4.9mm, so custom spline required. Absolute radial position, fastener and physical fit still pending. See [18_OPENSCAD_CUSTOMIZER_25T_REVIEW.md](18_OPENSCAD_CUSTOMIZER_25T_REVIEW.md).
- **Closed owner design-choice gate:** fully printed horn with direct SDS1601 mating spline and 3 collinear holes. Owner has confirmed **25T/Ø4.9mm** and **Bambu Lab A1**; do not ask these again. **Open technical gates:** actual internal tooth profile, installed nozzle & filament, printed micro-spline fit/fatigue, shaft-center retainer and real fastener stack. Detailed plan in [17_BAMBU_A1_25T_SPLINE_PRINT_VALIDATION.md](17_BAMBU_A1_25T_SPLINE_PRINT_VALIDATION.md).
- **No Task** and no derived STL should be created just from this preliminary plan.

## ESP-NOW first-task preapproval checkpoint — 2026-11-24

- Owner requested the plan for the first task: test communication between the two ESPs.
- SA proposed [20_ESPNOW_LINK_SMOKE_PRETASK_PLAN.md](20_ESPNOW_LINK_SMOKE_PRETASK_PLAN.md) at commit [56c005708fb9930691e4e6825b6ad82e674b6cb9](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/56c005708fb9930691e4e6825b6ad82e674b6cb9).
- Planned assignee AI-SW, priority P0; AI-HW consulted for exact gamepad board and safe USB/upload. Independent bench experiment in experiments/espnow_link/; synthetic DATA and ACK, measured delivery, RTT and stale-link detection. No servo, PCB, battery, real pilot commands or production flight protocol.
- Propose scoped design approval for this radio-only experiment. The owner has not yet approved the detailed plan. No active Task or implementation authorized. This limited scope does not require closing mechanical/flight power gates; board identification, safe USB and existing firmware preservation still must be checked before physical programming.
- After explicit scoped approval, pin the immutable plan/design commit, record owner's approval and create Task/TASK-001-espnow-link-smoke.md. Full product design remains DRAFT.

## Scoped owner approval — TASK-001 — 2026-11-24

- Decision ID: **ADR-019 / TASK_001_SCOPED_DESIGN_APPROVED**.
- Owner decision: explicitly approved SA's presented TASK-001 proposal and instructed SA to continue.
- Immutable approved design snapshot: [5f133d4e63fd2aa14085600e6742a847f151ea4e](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/5f133d4e63fd2aa14085600e6742a847f151ea4e).
- Normative approved plan: [Design/20_ESPNOW_LINK_SMOKE_PRETASK_PLAN.md](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/5f133d4e63fd2aa14085600e6742a847f151ea4e/Design/20_ESPNOW_LINK_SMOKE_PRETASK_PLAN.md), including LINK_TEST_V1 and RF0–RF6.
- Authorized role: AI-SW, priority P0, with AI-HW consulted for actual TX board and programming/power preflight. Scope is limited to synthetic DATA/ACK radio test between standalone USB-powered ESP32 gamepad and XIAO ESP32-C3, under experiments/espnow_link/.
- Approval authorizes creating the scoped task and implementing its code/tests. Physical board programming/testing is conditional on RF0, safe documented USB power and owner authorization for any factory-firmware overwrite. TX board model/flash/USB and preservation still unknown; no generic substitution as actual TX proof.
- Accepted bench-only targets: 20Hz, 1200 scheduled slots/60s, >=1188 unique matching application ACKs, RTT p95 <=100ms, receiver link-loss detection <=500ms in three pause/resume cycles, invalid packet rejection and fresh run after reboot. No acceptance threshold changes without SA/owner.
- RF-IF-001 experimental findings only; no production pilot protocol, production ARM/STOP/failsafe, joystick, GPIO, servo, PCB, LiPo, CAD, Web UI or flight implementation approved. Full hardware/MECH/flight gates remain unchanged. Historical pending-approval entries above are superseded **only for TASK-001**.
- Active assignment to be issued in Task/TASK-001-espnow-link-smoke.md. All RF gates are NOT_RUN/BLOCKED until real evidence. SA review and owner merge decision required.

## 9. Next SA checkpoint

Issue TASK-001 using the scoped approval above. AI-SW implements the approved experiment and submits one PR. SA reviews RF0–RF6 and actual evidence before completing the task. Other tasks and full MVP remain unapproved.

## TASK-001 S04 checkpoint review — 2026-11-24

- PR #1, reviewed head `f06a9c855cfad1adcd4edc1ed6c932dd9cb51c07`, tested source `1076bfbc9fb20f05560339d9010205ac4b130207`: **SA_BLOCKED / S05_REQUIRED**. [SA comment](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7124465544). RF1/RF2 owner-reported PASS, RF0 final verification pending, RF3–RF6 NOT_RUN. Isolated git checkout unavailable due DNS; API static source review only, no independent rerun.
- Task retained and handoff recorded in commit [79f2525](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/79f252532589dd3025e17652b3c0919b09ca94ee). AI-HW consultation for RF0 and physical S05 support within TASK-001; AI-SW retains source/evidence ownership. No new task, no approval for merge, no flight power or actuator authorization. Next gate: S05 evidence and SA re-review.

## HW-CR-001 TX full-image deployment remediation — 2026-12-01

- SA disposition: **SA_CONDITIONAL_APPROVAL / OWNER_WRITE_AUTHORIZATION_PENDING / TX_RUNTIME_BLOCKED**. [PR #1 decision](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7311996496), [Task amendment](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/955ceb88bebda89d03fb4c70fab713e48555e5bf).
- AI-HW reports RF0 preflash PASS, RX upload/runtime PASS and TX app-only write PASS but incompatible factory boot/partition layout. Git evidence still S04; local logs/binaries not independently inspected. S05.4-R2 limited to four existing hash-pinned TX images, decoded partition map and sector audit, unchanged source/config, pinned esptool and original private backups. Owner explicit consent required for bootloader/partition/OTA overwrite and factory data loss risk; no new write authorized until consent and preflight. No RX reflash, full erase, separate NVS erase, force, eFuse changes, automatic retry or unapproved restore.
- RF1/RF2 retained with unchanged build; RF3–RF6 NOT_RUN until TX runtime passes and RX ready. AI-SW to preserve failed deployment evidence and correct documented first-install procedure. No new Task or merge; all other domain gates unchanged.

## Owner GO — HW-CR-001 / S05.4-R2 — 2026-12-01

- **OWNER_GO / SA_SCOPED_APPROVED / PREFLIGHT_REQUIRED / TX_RUNTIME_BLOCKED.** Owner explicitly approved the SA proposed scoped full-image TX write ("duyệt"), accepting the specified bootloader/partition/OTA/application replacement, associated sector erasures and factory-data-loss risk. [PR decision](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7312041921); [Task authorization commit](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/8047c62c8cb3014bbf8856923b641b7a80448ac6).
- Owner permission gate closed, but local preflight and all Section 10 manifest/STOP conditions remain mandatory. One authorized TX four-image deployment only; no rebuild, reprovision, RX write, full erase, additional NVS erase, force, eFuse change, retry or restore. No new test PASS inferred from consent. Proceed to RF3–RF6 only after TX runtime acceptance and RX readiness. AI-SW retains evidence/PR ownership; task and draft PR stay open.

## S05.4-R2.1 backup evidence exception — 2026-12-01

- **R2.1_PASS_WITH_ACCEPTED_EVIDENCE_EXCEPTION / R2.2_HARDWARE_PREFLIGHT_GO.** [SA decision on PR #1](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7312570797), [Task amendment](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/b77022eaff2c9439c7c28bce96e75c403866bb95). S04 records two independent 4MiB backup reads and historical hash equality; AI-HW reports originals present, exact sizes and current SHA256 equality. Full historical digest unavailable; historical byte identity NOT_VERIFIED; restore NOT_RUN. Accepted as a scoped evidence exception, not full historical hash verification. Keep originals and current hash private, record current comparison baseline, stop on discrepancy.
- Existing Owner GO, manifest and STOP conditions unchanged. Reported attempts authorized/consumed 1/0; only R2.2 preflight released now, existing one-write authorization applies after its PASS, consumed on write initiation even if failed. No retry, restore, new task, source/config/RX changes or merge. TX runtime BLOCKED; RF3–RF6 NOT_RUN. No independent local evidence inspection or hardware action by SA.

## S05.4-R2.3 STOP / R3 connection recovery — 2026-12-01

- **R2.3_STOP_ACCEPTED / R3_READ_ONLY_GO / NEW_FLASH_AUTHORIZATION_PENDING.** [SA decision](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7312925031), [Task amendment](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/cc51c8a42de1c1f74f26024c02a3568ce148a447). R2.3 connection FAIL Invalid head of packet (0x4E), exit 2; no erase/write evidence, verification NOT_RUN, prior authorization consumed 1/1. Preserve all evidence. Root cause UNCONFIRMED; no local device or logs independently verified by SA.
- R3 limited to fresh manual ROM reset and focused read-only flash identification using pinned esptool 4.5.1, COM5/57600, ROM-only then default stub path after separate fresh reset if ROM check passes. STOP on either failure. No repeat of valid preflight. R3 authorized/consumed flash attempts 0/0; one future write requires connection PASS, separate SA admission and explicit Owner GO. Manifest and scope unchanged; no rebuild, reprovision, RX write, erase-all, force, eFuse change, extra NVS erase, restore or automatic retry. TX runtime BLOCKED, RF3–RF6 NOT_RUN; PR draft and Task open.

## S05.4-R3.2C deployment tool change — 2026-12-01

- **R3_451_STOP_RETAINED / SA_481_DEPLOYMENT_TOOL_CHANGE_ACCEPTED / R3_481_STUB_READ_ONLY_GO / NEW_FLASH_AUTHORIZATION_PENDING.** [SA decision on PR #1](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7313161558), [Task amendment](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/7a69bed277a5eaa143c8f217decddd954fc47555). AI-HW reports passive ROM boot PASS, esptool 4.5.1 ROM-only FAIL and standalone esptool 4.8.1 ROM-only successful identification of actual TX on COM5/57600. Preserve prior STOP and observation separately, no retroactive authorization; root cause UNCONFIRMED. Local raw evidence/device not independently verified by SA.
- Adopt standalone esptool 4.8.1 for scoped recovery and candidate future deployment only. Pinned PlatformIO build packages, SDK, source/config, four images, manifest/offsets/sector map and flash settings unchanged. After fresh manual ROM reset, one default-stub read-only flash_id using verified 4.8.1 interpreter; capture stub startup, matching identity/flash ID/size and exit 0. STOP on failure, no retry. On PASS submit evidence and prospective exact write command for separate SA admission and explicit Owner GO. R2 receipt remains consumed 1/1; R3 authorized/consumed 0/0. No persistent write, rebuild, reprovision, RX modification, erase-all, extra NVS erase, force, eFuse change or restore. TX runtime BLOCKED, RF3–RF6 NOT_RUN, Task and draft PR retained.

## S05.4-R3.2C acceptance / R3.3 fast track — 2026-12-01

- **R3.2C_ACCEPTED / R3.3_TECHNICAL_APPROVAL / OWNER_GO_PENDING.** [SA decision](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7313346991), [Task amendment](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/cef8756ad559728cac401be2b1b0a5de178a3eb1). AI-HW reports standalone 4.8.1 default stub and identity PASS, exit 0, no persistent write; no independent local inspection by SA. Preserve 4.5.1 STOP and R2 consumed receipt; root cause unconfirmed. Section 15 pins prospective write command, exact manifest/settings unchanged; R3 authorized/consumed 0/0 until explicit Owner GO.
- Owner directs fast path toward real gamepad input received by XIAO ESP32-C3. After GO, one scoped write, boot/runtime acceptance, RX readiness and RF3–RF6 may run continuously without intermediate SA approvals on PASS. No repeated valid tests except mutable guards; no redundant readback if built-in verification sufficient. Original thresholds and STOP conditions retained. No source/config/RX modification, rebuild, erase-all, separate NVS erase, force, eFuse, retry or restore. AI-SW consolidates evidence and first-install documentation. In parallel, read-only preparation of minimal gamepad input design permitted; LINK_TEST_V1 synthetic only. No new implementation Task before existing acceptance and scoped approval; no actuator/PCB/2S integration.

## TASK-001 physical evidence review — 2026-12-01

- **PHYSICAL_LINK_PASS / FINAL_EVIDENCE_CLOSURE_PENDING / NO_HARDWARE_RERUN.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7314326837), [Task Section 16](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/40926be417f9f95033412753bfa50958f3d9eb11). SA independently reconciled Owner ZIP raw traces and CSV/JSON evidence: RF4 1200/1200 ACK, RTT p95 9ms, no in-run loss; RF5 three 450ms loss detections and recovery, reboot 10/10 (functional RF3 equivalent); RF6 50/50 wrong-version rejects, no invalid ACK/freshness, valid 40/40. Both roles runtime SHA 1076bfbc9fb20f05560339d9010205ac4b130207, encrypted channel 6. No SA hardware execution/readback.
- AI-SW closes documentation only in PR #1: sanitize and commit logs/manifest, actual bench conditions, existing R3.3 Owner GO/consumed receipt and write evidence, prior STOP history, status/README/PR description/RF-IF-001. Missing provenance explicitly flagged, not reconstructed. No rebuild, flash, reprovision, restore, config changes or test rerun. Final exact-head SA review before Task closure/Owner merge. Next priority real joystick/buttons -> ESP-NOW -> C3 serial display, minimal TASK-002 design preparation allowed, no new implementation until closure and scoped approval. No actuator/PCB/2S.

## TASK-001 final SA acceptance — 2026-12-01

- **SA_APPROVED_WITH_DOCUMENTARY_EXCEPTIONS / LINK_TEST_PASS (functional bench scope) / OWNER_MERGE_READY / NO_HARDWARE_RERUN.** [Final SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7315310481); exact accepted PR HEAD [e34c325](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/e34c3251de7e45336852992477ec2b0c72cf5015), runtime source 1076bfbc9fb20f05560339d9010205ac4b130207. All 54 PR paths in scope; 11/11 source/config/test/ignore blobs unchanged; 30/30 archive blobs independently matched owner ZIP, CRC clean. Prior raw trace reconciliation 1530 slots/1330 valid matches retained; RF3 original 10/10, RF4 1200/1200 and p95 9ms, RF5 3x450ms + recovery and reboot 10/10, RF6 50/50 rejects and 40/40 valid. Experimental RF-IF-001 accepted only for next bench gamepad task.
- Documentary exceptions: actual RF distance UNKNOWN, original R3.3 GO/receipt/full TX write log and prior STOP originals unavailable, prior reported authorization and write outcome retained without reconstructed artifacts or independent flash verification. Full original S04 logs missing; prior RF1/RF2 retained. R2 consumed 1/1; R3.3 consumed 1/1 reported, no reusable write permission. Backup restore/readback NOT_RUN, ROOT_CAUSE UNCONFIRMED. No range/flight or complete deployment audit claim. API exact-head review; isolated checkout DNS failed, no SA build/hardware execution. Accepted submitted evidence snapshots remain immutable; this decision supersedes their pending status.
- Close temporary TASK-001 per rules after review; historical assignment preserved at [main before closeout](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/3f7d272bf048307fe454d0d26fffb9a50830539f/Task/TASK-001-espnow-link-smoke.md). No self-merge, Owner merge decision retained. Next TASK-002 priority actual joystick/buttons -> encrypted ESP-NOW -> C3 serial display, scoped design approval required before assignment. No rebuild/reflash of TASK-001 or new authorization, no actuator/PCB/2S/flight.

## TASK-001 merged / TASK-002 pre-task design — 2026-12-01

- Owner merge verified: PR #1 closed/merged at 694ce52ce25e6220335782e3ba4680f6110941ae; accepted head e34c3251de7e45336852992477ec2b0c72cf5015. TASK-001 remains closed with documented exceptions. No additional hardware action required.
- **TASK_002_DESIGN_PROPOSED / OWNER_APPROVAL_PENDING.** [Proposed scoped design](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/08bb9e563f24b9d535ab03cfc4f81c8b68f56382/Design/21_GAMEPAD_INPUT_MVP_PRETASK_PLAN.md). One additive bench experiment and one AI-SW PR with AI-HW pinout consultation; actual joystick/buttons to encrypted ESP-NOW C3 serial data at 20Hz. Existing radio code and private config preserved; no new Task001 RF tests. Actual pin map remains unknown; no assumed ADC2 use or output drive. New build and scoped hardware write permission required for changed firmware. One continuous focused test and final review, no interim approvals on PASS. No servo/flight/PCB/battery work. Owner approval of exact design precedes task issue.

## ADR-020 — TASK-002 scoped Owner approval — 2026-12-01

- **TASK_002_SCOPED_DESIGN_APPROVED.** Owner explicitly approved the proposed TASK-002 design ("DUYỆT"). Immutable approved baseline: [08bb9e563f24b9d535ab03cfc4f81c8b68f56382](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/08bb9e563f24b9d535ab03cfc4f81c8b68f56382), [Design/21](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/08bb9e563f24b9d535ab03cfc4f81c8b68f56382/Design/21_GAMEPAD_INPUT_MVP_PRETASK_PLAN.md). Predecessor TASK-001 merged at 694ce52ce25e6220335782e3ba4680f6110941ae, with all documented limitations retained.
- Approve one AI-SW task/PR, with AI-HW pin-map consultation GP-HW-001, additive experiment experiments/gamepad_input/ only. GP_INPUT_V1, exact 28-byte schema, actual verified control map, encrypted 20Hz ESP-NOW, calibration, diagnostic Serial on C3, focused G0–G3 criteria per pinned design. Full product remains DRAFT. Actual GPIO/control count/voltage map remains unknown; no guessing or unsupported ADC2 input.
- Approval covers implementation and safe preparation, not a new firmware flash permission. G2 requires exact new binaries, verified app layout and explicit Owner scoped write authorization; prior consumed receipts cannot be reused. No Task001 rerun, factory re-backup, old transport investigation, reprovision, servo/PCB/2S/flight or unrelated edits.
- SA issues Task/TASK-002-gamepad-input-mvp.md. AI-HW provides map evidence to AI-SW (one file owner); host work may proceed in parallel. Conforming pin map requires no separate design review. One continuous focused physical demo after G2, no interim SA approvals on PASS, one final review and Owner merge. No fabricated evidence.

## TASK-002 G0 R1 documentary admission — 2026-12-01

- **SA_APPROVED_WITH_DOCUMENTARY_EXCEPTION / G0_R1_MAP_ADMITTED / G1_NATIVE_DUAL_BUILD_GO / G2_NOT_AUTHORIZED.** [SA checkpoint review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7317129436), [Task Section 9](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/685fad9bf08f6cb7d0d44181dba7ff018618af52); exact PR HEAD 716a64a81d14ee6e2b59fca25010f365b27514b4. All 26 changed paths in scope, all 54 TASK-001 experiment blobs unchanged, log-listed source identities 5/5 and 8/8 matched; host GCC/mock PASS reported, not SA reruns. Isolated checkout DNS failure; API static review only.
- GP-HW-001 R1 admitted solely for USB-only diagnostic bench: four ADC1 axes GPIO34/33/32/35, six active-low buttons GPIO13/12/15/2/25/26. Documentary evidence and owner confirmation accepted, no independent SA Gerber extraction or actual measurements; electrical continuity/voltage/resistance, exact as-built revision, physical direction/centering and button function remain unverified. Local safe bench and unchanged hardware required; G3 confirms actual control behavior. No dedicated diagnostic flash or VOM purchase required. Preserve documented boot straps, no output/pull changes, no actuator/PCB/2S/flight.
- AI-SW records actual admission permalink and canonical report hash in tracked guard, completes native/dual target builds once, then submits one consolidated G2 manifest with installed layout compatibility and precise per-device write scope. No new write permission, no reused receipt, no prior RF rerun, no extra review between passing build steps. PR draft/open and Task retained; no source changes by SA.

## TASK-002 G2-CR-001 focused read-only admission — 2026-12-02

- **G2_STOP_ACCEPTED / G2_CR001_FOCUSED_READ_ONLY_GO / WRITE_NOT_AUTHORIZED.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7346869808); [Task Section 10](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/ef6748f8fecb41081c120bb68da8c3886d3feb37). Exact HEAD 83b70bc12ee77263c76ade01df519fd9b056bbaf, build 26505f1257cdd552a0bbcb717e370e480ce7449c. 17/17 unchanged build/source/test blobs excluding collection runner, predecessor 54/54 unchanged. G1 owner-reported exit0 retained; package recovery 3/3, generated support pairs 4/4; full original logs pending, no rebuild. API-only review, no hardware or independent binary rehash.
- TX actual bootloader/partition digest match 2/2 with header parameters; existing 8192-byte OTA read needs offline decode. RX actual bootloader/partition digest mismatch 2/2; actual layout unknown and root cause unconfirmed. Approve bounded read-only CR001: existing TX file offline, RX one partition sector at 0x8000, conditional declared OTA metadata up to 0x2000, existing/normal boot evidence and conditional bounded bootloader region only if required and nonoverlapping. No NVS/app/full dump read or repeat verification. Exact bounds and STOP rules in Task Section 10 and PR decision.
- One consolidated G2 submission next with actual layout/slot/compatibility, image hashes and proposed write scope; app-only preferred if compatible; separate migration CR otherwise. No write permission or interim partial TX flash; no rebuild, reprovision, erase-all, separate NVS erase, force, eFuse changes, retry or restore. G3 NOT_RUN; PR draft and Task open; no actuator/PCB/2S.

## TASK-002 CR001 closure / G2-CR-002 conditional deployment admission — 2026-12-02

- **CR001_CLOSED / G2_CR002_CONDITIONAL_TECHNICAL_APPROVAL / OWNER_RISK_ACCEPTANCE_AND_GO_PENDING.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7347748160), [Task Section 11](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/f878a135c62bbe6cc98ef0467f5475a5a7d24132); reviewed HEAD 9c2e61294c9edb829a552dc6b814de3dd910edac; immutable build 26505f1257cdd552a0bbcb717e370e480ce7449c. Scope 37/37; source/config/test 17/17 unchanged excluding collection runner; TASK001 54/54 unchanged. G1 reported pass retained, full logs missing, SA API documentary review only. No more CR001 reads.
- Actual RX sole OTA0 2MiB, TX OTA0 1280KiB; both metadata select app0 at 0x10000 under reference policy. RX old bootloader IDF5.4.1 dirty vs app 4.4.7 is vendor-unsupported direction; old runtime evidence empirical. Select narrow RX bootloader+app migration, no partition conversion. TX app-only [0x10000,0xCE000); RX bootloader [0,0x4000) and app [0x10000,0xC8000). Exact manifest and commands pinned in Section 11/reviewed proposal, no partition/OTA/data writes or tail cleanup. Candidate header/config/identity/hash/size guards and private preservation required.
- Explicit Owner risk acceptance (bootloader replacement, single-slot overwrite, possible boot failure, no full RX backup/guaranteed recovery, 80-to-40MHz bootloader setting) and new GO required before two separate one-use write receipts. Prior waiver not reused. No further SA checkpoint if offline guards pass and Owner GO recorded. RX first and runtime PASS before TX; STOP on failure; if both ready, G3 directly, unchanged thresholds. No new reads/rebuild/reprovision/erase-all/NVS erase/force/eFuse/retry/restore. PR draft, Task open, G3 NOT_RUN; no actuator/flight.

## TASK-002 CR002 deployment reconciliation / TX runtime recovery — 2026-12-02

- **G2_WRITES_ACCEPTED_DOCUMENTARY / RX_RUNTIME_PASS / TX_RUNTIME_STOP_RETAINED / TX_SERIAL_RECOVERY_ONE_SHOT_GO / G3_CONDITIONAL_GO.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7348488427); [Task Section 12](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/5f5678c8396d25ec5df5d773cdef47c533e69138). Reviewed HEAD 2aa4d34b3c5152d08ea323766a974df1dce147db, build 26505f1257cdd552a0bbcb717e370e480ce7449c. Scope 42/42; 17/17 unchanged frozen source/config/test blobs except prior collection runner; TASK001 54/54 preserved. Both writes exit0 and verify 3/3, reported erase intervals match; guard PASS documentary only; RX exact runtime PASS, TX exact banner absent and original STOP retained. Both receipts consumed 2/2, no further writes. SA API review, no local raw logs, image rehash, readback or hardware execution. Missing full G1/guard logs remain documentary gaps.
- One bounded TX application Serial observation authorized per Section 12: COM5/115200 8N1, one exclusive open, DTR/RTS false before open, no deliberate reset, raw capture, 2s passive + one info LF + up to 10s response, exact complete line/no persistent corruption/fault/reset. Separate supplemental receipt; no second observation on failure. On PASS proceed directly to G3 under existing Owner GO, retain original STOP and all thresholds; on FAIL preserve evidence and stop. No flash read/write, rebuild, reprovision, reset, retry or restore. PR draft, Task open, no actuator/flight.

## TASK-002 G3 calibration R1 STOP / R2 focused admission — 2026-12-02

- **G2_RUNTIME_RECOVERY_DOCUMENTARY_PASS_RETAINED / G3_R1_STOP_ACCEPTED / G3_R2_OWNER_GO_PENDING.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7349116248); [Task Section 13](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/cc3736d04bf704dc066a88a8eeccbe6684b42f6e). Reviewed HEAD d4e906bd4a99312437b214bf543286122cdde1a4, immutable build 26505f1257cdd552a0bbcb717e370e480ce7449c. Scope 45/45, frozen blobs 17/17 and TASK001 54/54 unchanged. AI-SW reports archive 7/7, raw/event 292/292, original write hashes 2/2; SA API review only. Recover original G2 raw evidence offline only. Writes consumed 2/2, none remaining.
- R1 LX center4095 at rail, other three axes complete; correct rejection by existing >=200 each-side rule. Cause unconfirmed. One R2 conditional on explicit Owner GO, hands-off neutral confirmation and measured center guard before sweep, unchanged firmware/thresholds; see Section13. On PASS continue G3 directly; on FAIL stop and targeted HW diagnosis. No reset, repeat G2, flash/read_flash, rebuild, reprovision, restore or automatic retry. Task/PR open, no actuator/flight.

## TASK-002 G3 R2 calibration acceptance / same-session continuation — 2026-12-02

- **G2_RUNTIME_PASS_DOCUMENTARY / G3_CALIBRATION_PASS_4_OF_4 / G3_LINK_OBSERVED / G3_R2_PHYSICAL_STOP_RETAINED / G3_SAME_SESSION_CONTINUATION_GO_CONDITIONAL.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7349703381); [Task Section 14](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/56ba27c86fd6e6b8ae8418a573a0362d7548f1e8). Exact HEAD f9a67283054b132dcc89573273adfc1b122ca7aa, immutable firmware 26505f1257cdd552a0bbcb717e370e480ce7449c. Scope49/49, frozen build/source/config/test17/17 unchanged excluding collection runner, TASK00154/54 unchanged. G2 original recovery banner/guard logs and R2 raw archive reconciliation reported by AI-SW, SA API review only; full G1 originals missing. Both write receipts consumed, no remaining writes. R2 centers1943/1910/1920/1903 and all spans PASS; 44/44 matching neutral samples, final ACK175/RX175/rejected0; physical LX STOP retained, nonneutral/buttons/final normal/stale unproven.
- Authorize one conditional continuation of active DAAE6FAF after local Owner confirmation; exact receipt/held-runner release audit, passive continuity admission and bounded action confirmations per Section14. No calibration/start/info/reset/flash/rebuild. Preserve cumulative historical overflow before fresh capture, retain original G3 thresholds and exact normal/stale/recovery trace reconciliation. If session invalid or test fails STOP, no retry. Final review after real consolidated evidence, PR draft and Task open; no actuator/flight.

## TASK-002 Section14 STOP closure / fresh G3-only admission — 2026-12-02

- **G2_RUNTIME_PASS_DOCUMENTARY_RETAINED / OLD_SESSION_INVALIDATED / G3_FRESH_SESSION_OWNER_GO_PENDING.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7350398519); [Task Section 15](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/e1626faae6ab2a40cf7f0ba6c4ff5359dd60d301). Exact reviewed HEAD ca9624aa484ee1eee3063dde88908373f631a8f4; immutable build 26505f1257cdd552a0bbcb717e370e480ce7449c. Scope53/53, frozen source/config/test17/17 unchanged excluding collection runner, TASK00154/54 preserved. SA isolated clone DNS failure; API documentary review only. AI-SW reports archive7/7, prior R2 pins10/10, TX260 bytes/26 repeated fragments, RX0, close t0.078, no commands. Cause unconfirmed. RX power interruption independently invalidates old joint session, continuation receipt consumed1/1, no reuse. G2 and historical R2 calibration4/4/link evidence retained; no current RAM/session claim. Writes consumed2/2, zero remaining.
- One fresh G3-only execution conditionally admitted after explicit Owner GO for controlled normal reset once each, new distinct receipt, bounded raw runtime readiness and fresh zero-state status, then RAM calibration and new nonzero session. Section15 details exact boot sequence and host guards; Section13/14 actions and Section7 thresholds retained. No firmware edits, flash/read_flash/rebuild/reprovision/restore/old RF rerun or automatic retries. STOP on failed gate; otherwise one continuous physical demo and final consolidated evidence review. Task open, PR draft, no actuator/flight.

## TASK-002 Section15 STOP / corrected G3 observation contract — 2026-12-02

- **G2_DOCUMENTARY_PASS_RETAINED / G3_PHYSICAL_STOP_RETAINED / HOST_OBSERVATION_CONTRACT_REVISION / OWNER_GO_PENDING.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7351126767); [Task Section 16](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/ae6234deead3dc08c71b8db274c4b5fdae2a8e76). Exact HEAD b5f6ef3e927e2a6487003031303a7ed1d8e5db29, immutable build 26505f1257cdd552a0bbcb717e370e480ce7449c. Scope56/56, frozen source/config/test17/17 unchanged excluding collection runner, TASK00154/54 preserved. API documentary review only. AI-SW reports manifest12/12, prior pins35/35, old writes2/2, raw/event reconciliation, readiness2/2, calibration4/4, F27536F7 neutral action PASS, 182 exact common neutral samples; nonneutral LX/LY and LSW observed asynchronously, isolated LX not sustained, normal/stale acceptance NOT_RUN. Preserve STOPs and consumed receipts, remaining writes0.
- SA corrects structurally flawed exact common live-sequence gate (independent 5Hz print vs20Hz packets). Use sustained overlapping per-role live observations with strict timing, isolation, all actions and exact comparison where possible; do not claim exact per-action packet matches. Formal representative nonneutral/button/combo trace retains exact ACK+RX and original Section7 thresholds. Section16 defines bounded windows and host-only fixtures. One new receipt after explicit Owner GO, preselect same F27536F7 only with confirmed continuity or fresh normal boot path if interrupted/uncertain; no automatic fallback/retry. No new firmware/flash/rebuild/read_flash/reprovision/restore. PR draft and Task open; final review after actual G3 evidence, no actuator/flight.

## TASK-002 Section16 CONTINUE STOP / fresh-only G3 — 2026-12-02

- **G2_DOCUMENTARY_PASS_RETAINED / S16_CONTINUE_STOP_ACCEPTED / G3_FRESH_ONLY_OWNER_GO_PENDING.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7351635322); [Task Section 17](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/99bab6222b7888a08c8e1532f274e4d1b409d2a5). Exact HEAD 5282176f4ce75c8e386b78471cf7093a2b40f039; immutable firmware 26505f1257cdd552a0bbcb717e370e480ce7449c. Scope59/59, frozen source/config/test17/17 unchanged excluding collection runner, TASK00154/54 preserved. API review only; AI-SW reports archive7/7, prior pins48/48, writes2/2, TX260 bytes/26 identical fragments, RX0, no commands. S16 receipt consumed, root cause unconfirmed, no new physical test. Historical G2/calibration/link evidence retained; writes remaining0.
- Retire CONTINUE; one fresh-only S16 host execution after explicit Owner GO, Section15 controlled normal reset once each, exact readiness/calibration, fresh session and uninterrupted COM handles. Narrow host changes and focused offline guards only, preserve Section16 live overlap and exact formal trace criteria. No reflash/rebuild/read_flash/reprovision/restore or automatic retry. STOP on failure for targeted diagnosis. PR draft and Task open, final review pending actual G3 evidence, no actuator/flight.

## TASK-002 final SA acceptance — 2026-12-02

- **SA_APPROVED_WITH_DOCUMENTARY_EXCEPTIONS / GAMEPAD_INPUT_MVP_FUNCTIONAL_PASS / STRICT_S17_STOP_RETAINED / OWNER_MERGE_PENDING / NO_HARDWARE_RERUN.** [Final SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7352315480), exact PR HEAD 2bd1f0fc7e2658c5d6ad98819761f6b9d1d78576; approved design 08bb9e563f24b9d535ab03cfc4f81c8b68f56382; frozen firmware 26505f1257cdd552a0bbcb717e370e480ce7449c. [GP-IF-001](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/2bd1f0fc7e2658c5d6ad98819761f6b9d1d78576/experiments/gamepad_input/evidence/GP-IF-001.md); [historical assignment](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/92b8c398338d67c595975d5ae302ad17f371698a/Task/TASK-002-gamepad-input-mvp.md). Canonical SA disposition overlays historical STOP/pending labels; originals immutable.
- Independent SA Git audit: scope63/63, main78/78, frozen build/source/config/test17/17 excluding collection runner, TASK00154/54 unchanged. Isolated clone DNS failed, API source review only. Independent private S17 ZIP and runner inspection: CRC, manifest46/46, runner identity, raw/event coverage381591/317213 bytes, ordered logs2664/2620, all31 raw-backed action records and predicates/overlap, exact common live474/474 (90 nonneutral/button), normal281/281 exact ACK+RX over14s, RTT p95 15ms, fresh trace overflow0/0, stale450ms zero output and recovery8958 trace-anchored. Historical pin56/56/write2/2 results AI-SW-reported, not independently rehashed in this SA review. Full G1 originals, nine standalone pins, binary readback and actual electrical measurements remain limited; no independent COM/physical execution. Owner-attested USB-only 0.5m and RX reset.
- S17-E01 nonblocking: pause2499ms vs strict2500ms runner FAIL retained; original >=2s requirement met, 50 P slots and exact stale/recovery demonstrated. S17-E02 nonblocking for functional bench only: isolated LX representative run100/104ms, only3 exact records; strict >=1s FAIL retained, 4/5 representative states. Independent sustained isolated LX physical action and exact representative nonneutral/button/combo normal trace together support functional scope; no claim all strict S17 gates or exact per-action matching passed. No future general waiver.
- S17 session ended/receipt consumed1/1, writes consumed2/2 remaining0. No additional hardware run/reset/open/read/flash/build/reprovision/restore. Close temporary assignment according to Rules05, retain historical Task, evidence and STOPs. Owner merge only; full product remains DRAFT, no next task or actuator/flight authorization.

## TASK-002 merge verified / TASK-003 design proposal — 2026-12-02

- **TASK-002 CLOSED / OWNER_MERGED.** Verified PR #2 merged at 9765785eaa599376c246419125759331b39e79da, exact reviewed head 2bd1f0fc7e2658c5d6ad98819761f6b9d1d78576. Gamepad experiment blobs63/63 and TASK00154/54 unchanged; no active Task. [Final SA acceptance](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7352315480) including both S17 exceptions retained, no hardware rerun or remaining write authority.
- **TASK-003 DESIGN_PROPOSED / OWNER_APPROVAL_PENDING.** [Immutable pretask proposal](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/98f8840fc41dee1d3e430c635d41bbb326bbc742/Design/22_FLIGHT_COMMAND_SAFETY_PRETASK_PLAN.md). Combine host-only FC_CMD_V1 mapping and deterministic RX safety kernel, use existing GP_INPUT_V1 read-only fixtures and virtual outputs; proposed LY throttle, RX steering, B1 deliberate ARM and B4 STOP, neutral/rearm and watchdog; no target build, flash or servo. Distinct production wire epoch/bind/telemetry and target integration design deferred until host logic accepted. No Task file until explicit scoped Owner approval. Full product remains DRAFT, all electrical/mechanical/flight gates unchanged.

## TASK-003 scoped Owner approval — 2026-12-02

**SCOPED_DESIGN_APPROVED / TASK-003 HOST_ONLY_IMPLEMENTATION_GO.** Owner explicitly approved: “DUYỆT TASK-003 theo Design/22. Gộp Flight Command Mapper và Safety Supervisor, giữ nguyên mapping đề xuất, thực hiện Fast Track và giao Task cho AI-SW.”

- Approved immutable design commit: 98f8840fc41dee1d3e430c635d41bbb326bbc742; [Design/22](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/98f8840fc41dee1d3e430c635d41bbb326bbc742/Design/22_FLIGHT_COMMAND_SAFETY_PRETASK_PLAN.md), verified Git blob 5a984f5ee0ab6a28b3205662c60f8f978ce8425f unchanged on preapproval main ac6d54bc0a6bdb70760d30ed3e8b4e16f8e32241.
- Approve combined FC_CMD_V1 command mapper + deterministic RX safety kernel with virtual FC_STATE_V1 outputs, frozen GP_INPUT_V1 fixture decoder, mapping throttle=max(0,-LY), steer=-RX, B1 ARM and B4 STOP; all-axis neutral and reserved-button inhibition, neutral500ms/ARM hold1000ms/release, STOP priority, 450ms watchdog, <=10ms host tick and <=500ms observed host stop, C0–C3 tests including >=10000 deterministic adversarial events. No changes to the approved contract or thresholds.
- One AI-SW task, one branch/PR, additive experiments/flight_command_safety/ only, continuous C0–C3 with a consolidated final SA review. No separate interim approvals for conforming steps. No target builds, physical execution, flash/read_flash/reset, real PWM/GPIO, production radio/session/bind/telemetry implementation, battery/servo/PCB or flight. No previous RF or physical reruns; prior TASK001/002 frozen with original limitations and consumed receipts.
- Actual power validity, mechanical limits, persistent epoch/replay/binding, electrical conditions and real hardware timing remain unresolved for production; injected test health is mock only. Full product remains DESIGN_DRAFT. Separate future scoped design/Owner approval required for target integration and any writes or powered tests. Owner retains merge.

## TASK-003 final SA acceptance — 2026-12-03

- **SA_APPROVED / FC_HOST_LOGIC_PASS / C0–C3_ACCEPTED / OWNER_MERGE_PENDING / TARGET_INTEGRATION_NOT_AUTHORIZED.** [Final SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/3#issuecomment-7368795696); exact reviewed HEAD 1e4f251a744a8e8f7df1d01c00e24fd38ee8a5b2; base 15923db00d69ff82ecdcfd698053eb7e9a1ef719; approved design 98f8840fc41dee1d3e430c635d41bbb326bbc742; approval b63cfdfbdb171278f34476f41c062929e82916b0. [FC-IF-001](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/1e4f251a744a8e8f7df1d01c00e24fd38ee8a5b2/experiments/flight_command_safety/evidence/FC-IF-001.md); [historical assignment](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/15923db00d69ff82ecdcfd698053eb7e9a1ef719/Task/TASK-003-flight-command-safety.md).
- Independent Git audit 142/142 original main blobs preserved, 12/12 added in approved experiment, TASK00154/54 and TASK00263/63 unchanged. Six source/runner blob identities match submitted log/tree. AI-SW host execution GCC/gcov14.2.0 strict C++11 ASan/UBSan exit0, C0–C3 PASS, 12000 seeded scenario injections, 128149 C2 state observations, 747141 assertions, kernel91/91 lines and255/312 branch edges. Compile-only warning corrected before acceptance run. Full campaign not independently repeated.
- Independent SA focused host verification: clone DNS failure; reconstructed isolated API snapshot ReviewPR/PR-3 with exact Git SHA1/SHA256 source/header of kernel and frozen codec 4/4 verified. GCC14.2.0 C++11 strict warnings ASan/UBSan, 13/13 focused scenarios and1782 assertions PASS, exit0, no sanitizer diagnostic. Harness SHA256 ca805ee108f5965c7ed89bd6ae210ac98db0b704c45e7bd6583377f734321e4a; log SHA256 d0886af71ba75e539ffc18af43d3d5c9879aeb7f2b7b86cab571311d639e44ac; review archive SHA256 143fae29cfbff73be25fdddae0502b3016380754a4b85ded18879724facadfd7 retained for Owner. No BLOCKER/MAJOR in approved host contract. No exhaustive/MC/DC proof. Windows runner not executed; actual target scheduler/concurrency, enqueue-time trusted generation/epoch/timestamps, production binding/replay/telemetry, physical health and servo limits remain integration blockers. Mock health/virtual output never hardware authority.
- Close temporary assignment after ledger; preserve prior historical STOPs and source. Owner merge only at exact reviewed HEAD. No target build, COM/flash/read/reset, actuator/PCB/2S/flight or old test rerun. No next task authorized without separate scoped design and Owner GO. Full product DESIGN_DRAFT.

## TASK-003 merge verified / TASK-004 design proposal — 2026-12-03

- **TASK-003 CLOSED / OWNER_MERGED / FC_HOST_LOGIC_PASS.** Verified PR #3 merge 7c532332ed9e26594aece31950607a3e65cfc872, exact reviewed HEAD 1e4f251a744a8e8f7df1d01c00e24fd38ee8a5b2. TASK00154/54, TASK00263/63, TASK00312/12 experiment blobs preserved; no active Task. [SA final review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/3#issuecomment-7368795696) and prior independent host verification retained, target integration not yet verified.
- **TASK-004 DESIGN_PROPOSED / OWNER_APPROVAL_PENDING.** [Immutable Design/23](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/cbc4815f7788dc5be244b7375ec954ba7d53602c/Design/23_TX_RX_VIRTUAL_BENCH_PRETASK_PLAN.md). Proposed authenticated FC_LINK_V1 96-byte protocol, private independent per-pair HMAC key, fresh 128-bit nonce pair on explicit local handshake, wire generation and local enqueue-time metadata, RX-authoritative STATE, frozen command/safety kernel and existing calibrated inputs. Virtual-only; no actuator path. I0 focused host integration tests + I1 dual target builds and exact manifest after scoped Owner design GO. I2 separate SA/artifact review and explicit new Owner write/risk/bench GO mandatory before I3 continuous USB-only virtual bench; no automatic retries, old permissions consumed. App-only preferred only if actual layout/security compatibility evidence supports. No production security, actual battery/servo or flight acceptance. Full product remains DRAFT. No Task until Owner approves exact design.

## TASK-004 scoped Owner approval — 2026-12-03

**SCOPED_DESIGN_APPROVED / TASK-004 I0_I1_IMPLEMENTATION_GO / I2_I3_HELD.** Owner explicitly approved: “DUYỆT TASK-004 theo Design/23, chấp nhận FC_LINK_V1, HMAC key riêng, session/anti-replay và Virtual Flight Monitor. Thực hiện Fast Track I0–I1, giao Task cho AI-SW. I2/I3 cần approval riêng trước khi nạp firmware.”

- Approved immutable design [Design/23](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/cbc4815f7788dc5be244b7375ec954ba7d53602c/Design/23_TX_RX_VIRTUAL_BENCH_PRETASK_PLAN.md), commit cbc4815f7788dc5be244b7375ec954ba7d53602c, Git blob b76383f2d8086831a3d3140555afb334c863f7fc verified unchanged on preapproval main dfd24a254f8b47320ed14801f2d404dd231a5e90. TASK003 merged at 7c532332ed9e26594aece31950607a3e65cfc872.
- Approve FC_LINK_V1 96-byte explicit LE schema, encrypted fixed-channel peer, independent private 32-byte HMAC key with 16-byte tag, fresh 128-bit TX/RX nonce pair, explicit local admission, authenticated generation/sequence and RX-authoritative STATE, frozen GP_INPUT_V1/FC safety kernel, BENCH_ONLY mock health and virtual monitor. Preserve all design thresholds and no real actuator path. Private key acceptance does not imply actual key/config availability; no default, no public disclosure, no hardware provisioning.
- One AI-SW task, one feature branch and PR, additive experiments/flight_virtual_bench/ only. I0 host delta validation and I1 dual target builds/manifest/monitor preparation may proceed continuously on conforming PASS; no intermediate SA checkpoint. Exact source and artifact identities, layout compatibility and proposed app-only write plan are evidence for I2 only. Missing private config or uncertain layout/security => focused STOP, no guessed compatibility or placeholder target key.
- I2 SA review and separate explicit Owner authorization for any hardware write/reset/COM and I3 bench plan mandatory. Zero flash receipts available; old permissions consumed. No target deployment, hardware readback, reset, COM, new NVS/eFuse or provisioning, restore, bootloader/partition/OTA writes or powered tests under I0/I1. No servo/PCB/2S/flight, old campaign reruns or automatic retries. Existing electrical/mechanical/power and security limitations retained. Full product DESIGN_DRAFT; Owner merge only.

## TASK-004 I0 STOP disposition / focused R1 — 2026-12-03

- **REQUEST_CHANGES / I0_STOP_RETAINED / I0_R1_GO / I1_CONDITIONAL / I2_I3_HELD.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7381037739), [Task Section 7](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/1c3566bef8ebba103e20bdd23bf03dcdf5042795); reviewed exact HEAD e5876eb5f35feb73ffdc0c2885a748276321a71f, base57dd5747c0ecca6fcc81db48263f0b64568d71da. Baseline155/155 preserved, scope35/35, reported source IDs34/34 Git blob match. Clone DNS failed; API static review only, no independent host execution. Reported wire4705/session4366 PASS and fixture logs retained, supplemental exit1 preserved; I0 not complete, no target artifacts.
- R1 fixes: valid nonzero lower-generation STATE fixture and clock reversal; trusted enqueue-time local handshake admission window; monitor duplicate timestamp freshness and armed-state RX-age budget; complete offline build/manifest and plan I3 evidence boundaries without hardware launch. One focused correction and impacted regression only; I1 conditional after mandatory I0/R1 PASS and no unresolved blocker, private local config/pinned tools and exact source-bound build guard. No old campaign rerun, frozen source/threshold changes, auto retry. I2/I3 held, zero write authority, no COM/reset/flash/readback/servo/PCB/2S. Task retained and PR draft; no merge.

## TASK-004 I0-R1 acceptance / I1 linker STOP / I1-R2 — 2026-12-03

- **I0_R1_HOST_ACCEPTED / I1_R1_CONSUMED_STOP / I1_R2_SOURCE_GO / NEW_BUILD_OWNER_GO_PENDING / I2_I3_HELD.** [SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7382652389), [Task Section 8](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/56d28245e8f26151131aa08c80dc1df496bc320b). Exact HEAD 04558e92f84db163ceee30b16bd33db06eab5b00. Main155/155, scope44/44, frozen pins9/9 and selected historical14/14 matched. AI-SW R1 3783/session4366 assertions and monitor/guard PASS accepted, historical wire4705 retained by identity. Original supplemental STOP immutable. SA API static and synthetic ABI fixture only; no full independent regression or actual target build.
- TX linker exit1 reported for mbedtls_ct_memcmp C++ symbol, RX NOT_RUN, old build receipt CONSUMED_STOP; no accepted artifacts. Pinned upstream declaration/definition and synthetic GCC fixture support C/C++ linkage diagnosis, installed library symbols not verified. One focused source-only correction with extern-C target header and ABI/tag/HMAC tests, no crypto downgrade or other behavior change. New exact source-bound receipt/ledger/worktree; existing private key/config reused by identity, no regeneration. New corrected TX/first RX build requires explicit Owner GO and local read-only header/library/package preflight. I2/I3 held, no hardware action or flash authority, no merge. Task retained and PR draft.
