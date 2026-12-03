# TASK-004 - TX/RX Integration & Virtual Bench

AI-SW. Base `57dd5747c0ecca6fcc81db48263f0b64568d71da`. Approved Design/23 `cbc4815f7788dc5be244b7375ec954ba7d53602c` (blob `b76383f2d8086831a3d3140555afb334c863f7fc`), Owner approval `5a4b6dc24a3aa350dea622e14a68eb2c3e4fd8e1`. Branch `feature/task-004-sw-tx-rx-virtual-bench`. I0/I1 implementation scope only; I2/I3 HELD.

**CURRENT: I0 STOP / I1 BLOCKED / I2_I3 HELD.** Wire and session focused suites passed; supplemental test failed at a structurally invalid test fixture. Do not rerun acceptance, build target, generate keys, connect COM or flash under this STOP. Target source is an uncompiled implementation candidate, not approved firmware. `test/build_meta.py` deliberately blocks all target builds; `test/run_i1.py` exits2 without side effects. These are containment, not a release path. A reviewed focused disposition is required to correct the fixture and complete I0 before I1.

## Source
- `fc_link`: 96-byte wire schema, explicit endian access, direction, peer/HMAC and inner frozen decoder validation. Host OpenSSL and candidate SDK mbedTLS backend; no embedded default key.
- `fc_session`: explicit local handshake, bounded nonce/session history, frozen RX supervisor, enqueue-time stamps, STOP pre-scan, exact accepted input records, STATE and TX freshness, scheduler/one-in-flight helpers. Bounded history32 per boot is a fail-closed fixture implementation choice, not wire change.
- `target.cpp`: candidate ESP-NOW adapter and TX actual board input/virtual RX, bounded nonblocking logs and traces, explicit local commands. Not compiled against pinned target SDK. Frozen `.cpp` wrappers refer directly to old modules, not copies.
- `test/monitor.py`: offline RX/TX display parser (no serial). `test/i3_held.py`: offline selected-window exact trace parser only, hardware launch deliberately unavailable.

## Evidence
[FC-IF-002 preliminary](evidence/FC-IF-002_PRELIMINARY.md), [status](evidence/i0_status.json), [wire log](evidence/wire.log), [final session log](evidence/session_final.log), [failed supplemental log](evidence/extra.log), [monitor log](evidence/monitor.log), [offline trace log](evidence/i3_offline.log). `session.log` is earlier development revision, not the final source proof. No old RF, gamepad or TASK003 campaign rerun. No keys/configuration, binaries, or private identifiers committed.

Historical host commands are recorded in logs (reproduction only after disposition, not instructions to rerun now). GCC14.2.0/OpenSSL3.5.5 runtime, C++11, Linux ASan/UBSan. Current work stops before local I1 provisioning/build. See [held runbook](evidence/I1_I3_HELD_RUNBOOK.md).
