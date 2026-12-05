# BioButterfly_ESP — AGENT ENTRYPOINT

**Status:** RULES_DRAFT for full product; TASK-001 functional bench acceptance recorded 2026-12-01. **Last update:** 2026-12-01. **Baseline extension:** owner-supplied real STL/Gerber/ESP-NOW plan.  
**Read this file FIRST in every new AI working session.** All paths are relative to repository root.

## 1. Select exactly one working role

| ID | Role / nhiệm vụ | Required role rules |
| --- | --- | --- |
| SA | Solution Architect — duyệt design, giao task, review PR | [05_AI_WORK_RULES.md](05_AI_WORK_RULES.md) + [08_MULTI_AGENT_RULES.md](08_MULTI_AGENT_RULES.md) |
| AI-3D | Senior Mechanical CAD & 3D Printing Engineer | [09_SENIOR_3D_AGENT.md](09_SENIOR_3D_AGENT.md) |
| AI-HW | Senior Electronics & Embedded Hardware Engineer | [10_SENIOR_HARDWARE_AGENT.md](10_SENIOR_HARDWARE_AGENT.md) |
| AI-SW | Senior Embedded Firmware & Web Control Engineer | [11_SENIOR_SOFTWARE_AGENT.md](11_SENIOR_SOFTWARE_AGENT.md) |

These are **agent role specifications**, not automatically running assistant instances. The Product Owner invokes each AI or delegates a task to the corresponding agent. No agent may invent approval or claim another agent has tested anything.

## 2. Mandatory read order for all AIs

1. Read this file fully and identify the assigned role.
2. Read [05_AI_WORK_RULES.md](05_AI_WORK_RULES.md) and [08_MULTI_AGENT_RULES.md](08_MULTI_AGENT_RULES.md).
3. Read the role-specific file from the table above.
4. Read [01_REQUIREMENTS.md](01_REQUIREMENTS.md), [03_SYSTEM_ARCHITECTURE.md](03_SYSTEM_ARCHITECTURE.md), [04_HARDWARE_AND_SAFETY.md](04_HARDWARE_AND_SAFETY.md), [06_DECISIONS_AND_ROADMAP.md](06_DECISIONS_AND_ROADMAP.md). UI work additionally reads [02_UI_UX.md](02_UI_UX.md); reference-derived work reads [07_REFERENCE_AUDIT.md](07_REFERENCE_AUDIT.md).
5. For this specific project, ALSO read [12_AS_BUILT_INPUTS_AND_BLOCKERS.md](12_AS_BUILT_INPUTS_AND_BLOCKERS.md) and the applicable gate documents: [13_ESP_NOW_DUAL_FIRMWARE_RULES.md](13_ESP_NOW_DUAL_FIRMWARE_RULES.md), [14_ARMV5_HORN_AND_CARBON_FIT_RULES.md](14_ARMV5_HORN_AND_CARBON_FIT_RULES.md), [15_PCB_V11_ASSEMBLY_AND_POWER_RULES.md](15_PCB_V11_ASSEMBLY_AND_POWER_RULES.md) and **[16_HORN_3HOLE_2BOLT_PRETASK_PLAN.md](16_HORN_3HOLE_2BOLT_PRETASK_PLAN.md)** plus **[17_BAMBU_A1_25T_SPLINE_PRINT_VALIDATION.md](17_BAMBU_A1_25T_SPLINE_PRINT_VALIDATION.md)** and **[18_OPENSCAD_CUSTOMIZER_25T_REVIEW.md](18_OPENSCAD_CUSTOMIZER_25T_REVIEW.md)** for horn and wing-root work. These take precedence where they explicitly mark an earlier DRAFT assumption as superseded; only SA/owner can approve a new contract.
6. **After design approval only:** read the assigned Task/TASK-*.md file, its exact approved design SHA, allowed edit paths and predecessor handoffs.
7. Inspect Git branch/HEAD and repository status before any write; do not rely on this file alone if the Task points to another pinned approved baseline.

## Latest owner mechanical clarification — read before horn CAD

Owner says the **spline hardware is already available** and wants to proceed with the **plastic horn only**. [19_HORN_EXISTING_SPLINE_INTERFACE.md](19_HORN_EXISTING_SPLINE_INTERFACE.md) governs this distinction. **Do NOT assume** the owner owns a separate spline adapter: identify whether they mean the SDS1601's bare toothed shaft (printed horn still needs a female 25T cavity) or a distinct premade coupler (printed horn would match that coupler's mounting geometry). Older direct-printed-spline instructions in 09/14/16/17 apply **only to bare-shaft Case A** pending this clarification. Do not ask again about approved P7 pitch.

## 3. First message / session checklist

Every AI must report:

- `ROLE`: SA / AI-3D / AI-HW / AI-SW.
- `DESIGN_GATE`: DRAFT / APPROVED (+ approved SHA if approved).
- `TASK`: assigned Task ID, or NONE.
- `SCOPE`: files permitted to modify; files read-only.
- `DEPENDENCIES`: exact upstream inputs, versions, measurements and missing evidence.
- `PLAN`: smallest verifiable work items and validation sequence.
- `STOP_CONDITIONS`: hazards/unknown interfaces/license or scope conflicts requiring SA review.

The owner has already selected ESP-NOW gamepad as the intended pilot control path. Do NOT continue treating phone/WebSocket as the M0 primary pilot. Do not automatically infer exact gamepad firmware, horn 21T compatibility or a soldered PCB that passed tests.

If no active Task and exact approved design scope exist: **study, propose and report ONLY**. An explicitly owner-approved scoped Task may proceed only within its allowlist even while full product Design remains DRAFT. SA may continue editing design documents with commits.

## 4. Immutable boundaries

- SA exclusively edits Design/; assigned specialist AIs may suggest design change via handoff or PR review comment, not silently rewrite Design/.
- AI-3D owns mechanical deliverables only when Task explicitly permits; AI-HW owns electrical deliverables only when Task permits; AI-SW owns firmware/UI/tests only when Task permits.
- One feature branch + one focused Task + one PR per change set unless explicitly approved otherwise.
- No agent may make a physical test claim from simulation, reference documents or compilation.
- No power-on, spin-up, wing flap, LiPo charger hookup, flashing while attached to moving machinery, tethered or free-flight trial without owner/hardware gate.
- If changes cross agent boundaries: raise HANDOFF / CHANGE_REQUEST and let SA reconcile versioned interface contracts. Never change another agent's artifact to make a local test pass.
- Third-party ESP-FLUTTER firmware and Drive CAD/assets are reference material; license and distribution restrictions apply.

## 5. Required finish / handoff response

```text
ROLE:
TASK:
APPROVED_DESIGN_SHA:
BRANCH / COMMIT_SHA / PR:
CHANGED_FILES:
INTERFACE_CHANGES:
TESTS: PASS / FAIL / NOT_RUN / BLOCKED + exact evidence
RISKS:
DEPENDENCIES / NEXT_RECEIVER:
SA_REVIEW_REQUIRED: yes/no
```

Do not mark `PASS` without reproducible evidence. Do not merge your own PR or perform review cleanup: SA/owner govern that lifecycle.

## Build-specific preflight (applies to every agent)

- **Input provenance:** the Gerber RAR and two STL attachments have SHA-256 identities recorded in 12_AS_BUILT_INPUTS_AND_BLOCKERS.md; their bytes are NOT in GitHub, and /mnt/data is not a portable project source path. Re-acquire them via owner-approved attachment sharing; never invent a local file path.
- **Owner-CONFIRMED horn concept and P7 spacing (2026-11-24):** fully 3D-printed direct-mating SDS1601 horn from SG90_one_horn_without_holes.stl geometric reference, **exactly three collinear horn holes 3.5mm apart consecutively**, **two installed bolts at outer positions H1/H3 7mm apart**, with **exactly two matching ARM root holes 7mm apart**. No metal horn/insert without new owner decision. The STL's round stepped bore is NOT a verified 25T spline. **Owner confirmed 25T/Ø4.9mm nominal and Bambu Lab A1; do NOT ask those again.** Installed nozzle and filament remain unknown, and real tooth form, printed engagement/retention and durability require tests per Design/17. See Design/16.
- **Screenshot-specific warning:** mezger's Futaba 3F preset is 25T/**5.92mm**, not owner's SDS1601 25T/**4.9mm**. The screenshot's 6mm adjacent / 12mm outer arrangement **was NOT selected**. **P7 (3.5mm adjacent / 7mm outer) is OWNER-APPROVED**; source auto-generates hole count, so explicitly generate exactly three hole centers. Absolute H1 distance from spline axis remains unapproved. Design/18 contains verified source code and rules.
- **Highest-risk blockers:** the chosen fully printed 25T/Ø4.90mm SDS1601 mating spline is untested (metal horn 21T proposal is historical and superseded); four 1.5mm carbon sockets do not all fit on actual print; the PCB Gerber/drill revisions and schematic/BOM must be reconciled before power.
- **Software:** ESP-NOW needs TWO firmware sides (TX gamepad + RX XIAO ESP32-C3), explicit peer binding, neutral arm, receiver-side watchdog, STOP priority, no implicit dual-source takeover.
- **Tasks:** rules-first requirement satisfied. TASK-001 and TASK-002 functional bench experiments are closed and merged; TASK-003 host-only logic accepted; TASK-004 I0/I1 source/host tests/target builds alone authorized, hardware integration held. No CAD, PCB or flight firmware edits authorized.

## First communication experiment — scoped owner approval recorded

AI-SW and SA must read the [approved immutable plan](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/5f133d4e63fd2aa14085600e6742a847f151ea4e/Design/20_ESPNOW_LINK_SMOKE_PRETASK_PLAN.md). Owner approval is recorded in [06_DECISIONS_AND_ROADMAP.md](06_DECISIONS_AND_ROADMAP.md), commit 0cac45ae57ab9534911f239d3a526e7497de9681. TASK-001 is closed by [final SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7315310481); the [historical assignment](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/3f7d272bf048307fe454d0d26fffb9a50830539f/Task/TASK-001-espnow-link-smoke.md) is retained in Git history, not an active authorization. No more TASK-001 hardware writes or tests authorized. All other gates remain unchanged.

## 6. Current reality

Full product Design is **DESIGN_DRAFT**. TASK-001 is **SA_APPROVED_WITH_DOCUMENTARY_EXCEPTIONS / LINK_TEST_PASS (functional bench only)**; Owner merge verified at 694ce52ce25e6220335782e3ba4680f6110941ae. TASK-002 is **SA_APPROVED_WITH_DOCUMENTARY_EXCEPTIONS / GAMEPAD_INPUT_MVP_FUNCTIONAL_PASS / STRICT_S17_STOP_RETAINED / OWNER_MERGED** at reviewed HEAD 2bd1f0fc7e2658c5d6ad98819761f6b9d1d78576; [final SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7352315480), [historical assignment](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/92b8c398338d67c595975d5ae302ad17f371698a/Task/TASK-002-gamepad-input-mvp.md). Temporary assignment retired, all STOPs preserved. Owner merge verified at 9765785eaa599376c246419125759331b39e79da. Flash receipts consumed2/2, zero remaining. No new hardware run authorized. TASK-004 OBS1/OBS2 diagnostic source and focused host qualification is the sole active implementation scope; new target builds and hardware held. TASK-003 host-only logic accepted, Owner merge verified at 7c532332ed9e26594aece31950607a3e65cfc872. Owner merge only. No actuator or flight authorization. Specialist roles are not independently running agents.

## TASK-003 next design gate

[TASK-003 pretask proposal](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/98f8840fc41dee1d3e430c635d41bbb326bbc742/Design/22_FLIGHT_COMMAND_SAFETY_PRETASK_PLAN.md) — **SA_APPROVED / FC_HOST_LOGIC_PASS / C0–C3_ACCEPTED / OWNER_MERGED**. Owner approved immutable Design/22 at 98f8840fc41dee1d3e430c635d41bbb326bbc742; [approval record](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/b63cfdfbdb171278f34476f41c062929e82916b0). [Historical assignment](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/15923db00d69ff82ecdcfd698053eb7e9a1ef719/Task/TASK-003-flight-command-safety.md) retired after [SA final review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/3#issuecomment-7368795696) at exact HEAD 1e4f251a744a8e8f7df1d01c00e24fd38ee8a5b2. Independent focused host verification 13/13 scenarios,1782 assertions PASS; full C0–C3 campaign accepted from submitted evidence, not rerun. TASK-003 assignment retired; Owner merge verified at 7c532332ed9e26594aece31950607a3e65cfc872. TASK-004 separately approved for I0/I1 below; physical integration held. Virtual outputs only, no target build/flash/servo. TASK-001/002 frozen; no hardware rerun or previous write authority. Full product remains DRAFT.

## TASK-004 next design gate

[Design/23 — TX/RX Virtual Bench](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/cbc4815f7788dc5be244b7375ec954ba7d53602c/Design/23_TX_RX_VIRTUAL_BENCH_PRETASK_PLAN.md) — **I0_I1_ACCEPTED / I2_ARTIFACT_IDENTITY_ACCEPTED / D01_D11_B1_B2_B3_ACCEPTED / OBS1_OBS2_SOURCE_HOST_ACCEPTED / ORIGINAL_EVIDENCE_ACCEPTED / OBS3_INSTALLED_ONLY_POLICY_ACCEPTED / OBS3_CONSUMED_STOP_RETAINED / OBS3_MEM1_M01_M05_ACCEPTED / OBS3_MEM1_ACTUAL_ADMISSION_ACCEPTED / MEM1_TX_BUILD_EXIT_ZERO / MEM1_TX_STATIC_MEMORY_ACCEPTED / MEM1_COLLECTION_ENCODING_CAUSE_IDENTIFIED / RETAINED_TX_COLLECTION_ACCEPTED / RX1_SOURCE_HOST_ACCEPTED / RX1_ACTUAL_ADMISSION_ACCEPTED / RX1_BUILD_ACCEPTED_CONSUMED_PASS / DUAL_STATIC_MEMORY_ACCEPTED / I2_FINAL_OFFLINE_GO / I2_DEPLOYMENT_I3_HELD**. Owner approved exact Design/23 cbc4815f7788dc5be244b7375ec954ba7d53602c; [approval record](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/5a4b6dc24a3aa350dea622e14a68eb2c3e4fd8e1). Active [TASK-004](../Task/TASK-004-tx-rx-virtual-bench.md), AI-SW only, one draft PR #4. I0/I1 accepted; original artifacts frozen. [Owner-approved OBS1/OBS2 scope in Task §12](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/d3e8341a3744f77e5b21e53706694852d052b280): strict dual-role diagnostics, D01–D11, full held host tools, precise RX service deadline >10000us fail-closed. [SA acceptance and Owner-approved local admission in Task §18](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/0bf3cf703fe8430986b97147df58223a7bac3f1a): exact accepted host baseline 19ae6939ccd9e020d7ea34f4d05a92e3b7542f47. [Owner-directed environment simplification, Task §19](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/a8968ff79b956143af92825ec523d339a99dfa21) supersedes OS-wide isolation/SDK ACL prerequisites: normal network in admission, process-scoped installed-only no-acquisition build policy, exact installed SDK/package/tool integrity before/after each role. Minimal policy source/affected fixture change only, no historical suite rerun; bind new exact candidate HEAD/tree and digest. [SA exact admission acceptance](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7433631475) and [Owner build GO, Task §21](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/1f562a71fdd33f89c61095748c620aaa4773a906) authorize only HEAD f0baaaa9aea85fbafc191b99147a27ecb3e45937 with admission SHA256 75f01cb79804b9d002f34c578814fb3b6a0c839378d156a561b149c6a8f6534e. One guarded local command, canonical release/NEW one-use receipt/role leases, one TX then successful integrity and artifact collection before one RX. No source/private/package mutation, installation/update, direct PIO fallback, repeated manual admission or historical suite rerun, automatic retry, or intermediate Owner checkpoint. That authorization is now permanently CONSUMED_STOP after TX linker failure, RX NOT_RUN. [MEM1 Task §22](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/8ccd96f3e44124ef8ada3659840c629cf4ea2249) authorizes only read-only failed-map/log analysis, lossless static trace/storage correction, affected host tests and new exact admission preparation. Preserve 512 records, exact first80, STOP/anchors/logger/verifier and frozen132. Fixed successor namespace and new receipt paths; never reopen prior consumed ledger. [MEM1 final SA acceptance](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7435399839) and [Task §23](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/b77ae42d5bc131903898c23ccfc8afc53eadc271) close source/host and actual admission at ae3fca660d1dcb165e7fa25c85c16bc69102da9f / 907626948c908dbd0c16c7db3917a1c4d36c4759b0ea0bfff7bb1f5d10fcf4ef. [Exact Owner GO, Task §24](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/70efd62377df0b961602ed9e882c5cca5da51448) authorizes one MEM1 dual build using fixed successor namespace, canonical release/receipt and independent role leases. [Pinned Git management wrapper](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/4daacaa4e2628a113a55783d1c4a58e9bce0c6cb/Task/Tools/obs3_mem1_build_once.py), blob bd917dcf9e81778c9142de6ca02fe786dadad4ef, outside admitted tree, one fetch-and-run, no manual package handling or redundant admission/historical rerun. TX successful integrity/artifact collection and actual static margin gate before RX; reserve>=8192 and Trace<=33408. No retries, package acquisition, source/private change; old consumed STOP preserved. [MEM1 build result and SA diagnosis](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7435729326): TX exit0 and pre/post build identity PASS, collection incomplete, actual margin not verified, RX NOT_RUN. MEM1 one-use authorization CONSUMED_STOP permanently. [Task §26 and SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7435830014) accept actual TX static reserve18456/Trace33376, identify package listing UnicodeEncodeError. [Task §27 and R1 review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7436086924): previous read-only collection stopped at identity before commands. One corrected pinned R1 read-only collection only, exact integrity unchanged, known process environment normalization and bounded failure diagnostics; no automatic retry. [Task §28 and SA acceptance](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7436142523): R1 collection7/7 exit0, six artifacts and exact before/after admission match; TX recovery closed, no TX build/collection rerun. Minimal RX-only successor source/host prep retained, bind actual R1 terminal/log/artifact/memory evidence and role-specific lineage; no TX rebuild or consumed ledger reopening. [Task §29 and RX1 SA acceptance](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7436616604) accept exact RX HEAD ded169f05c45ddfba8af470239d025de0beb489e / admission cfbd41efa6855f3810cf990e58c10afe115759406bc1b3e5ac04976afeddb2ce, focused28/28, frozen132/132, compile95/95, original evidence verified. [Exact Owner GO, Task §30](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/24e72227d1494b674b440be3937c3cb81463cd04) authorizes fixed RX1 namespace, one RX1800s, existing collection and linked memory gate, [pinned Git management wrapper](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/3b4b3fcb33fb17ee8f217a81bad7c1457693d2b4/Task/Tools/obs3_mem1_rx1_build_once.py) blob e4999e9edcaca62d86d661790dcff36485091210 outside candidate, no TX rebuild/collection or historical rerun. [RX1 final build acceptance and Task §31](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7436888566): RX exit0, collection7/7 and memory inspection pass, both Trace33376 in BSS, TX reserve18456/RX159792, RX1 permanently consumed PASS. Freeze both role artifacts; no additional build authority or collection rerun. Only consolidated I2 final offline F01/F02 evidence and held deployment/I3 plan via pinned management Git wrapper outside admitted tree. Separate SA review and explicit Owner risk/deployment/physical GO required. Preserve both old ledgers and all outputs; no retry. I2 deployment/I3 remain held. All hardware held. No additional build authority. TASK001–003 frozen. I2 exact artifact review and separate new Owner GO mandatory before I3 hardware; zero available flash receipts, no current write/COM/reset authority. Virtual outputs only, no actuator/PCB/2S/flight. Full product remains DRAFT.
