# TASK-004 - TX/RX Integration & Virtual Bench

AI-SW. Base `57dd5747c0ecca6fcc81db48263f0b64568d71da`. Approved Design/23 `cbc4815f7788dc5be244b7375ec954ba7d53602c` (blob `b76383f2d8086831a3d3140555afb334c863f7fc`), Owner approval `5a4b6dc24a3aa350dea622e14a68eb2c3e4fd8e1`. Branch `feature/task-004-sw-tx-rx-virtual-bench`. I0/I1 implementation scope only; I2/I3 HELD.

**CURRENT: I0_R1_HOST_ACCEPTED / I1_R1_CONSUMED_STOP / I1_R2_SOURCE_GO / NEW_BUILD_OWNER_GO_PENDING / I2_I3_HELD.** R2 [focused evidence](evidence/r2/RESULT.md), [historical linker STOP](evidence/r2/I1_R1_STOP_RETAINED.md). Prior R1 instructions below are historical, consumed; DO NOT rerun. R2 target build requires separate explicit Owner GO. Original I0 STOP retained in exact historical evidence, corrected by focused R1 under SA #7381037739. See [R1 result](evidence/r1/RESULT.md) and [actual host log](evidence/r1/host.log). Target remains uncompiled until one guarded local build on exact source. No hardware or key through chat; no automatic retry. Old runbook describes the historical STOP and remains preserved.

## Source
- `fc_link`: 96-byte wire schema, explicit endian access, direction, peer/HMAC and inner frozen decoder validation. Host OpenSSL and candidate SDK mbedTLS backend; no embedded default key.
- `fc_session`: explicit local handshake, bounded nonce/session history, frozen RX supervisor, enqueue-time stamps, STOP pre-scan, exact accepted input records, STATE and TX freshness, scheduler/one-in-flight helpers. Bounded history32 per boot is a fail-closed fixture implementation choice, not wire change.
- `target.cpp`: candidate ESP-NOW adapter and TX actual board input/virtual RX, bounded nonblocking logs and traces, explicit local commands. Not compiled against pinned target SDK. Frozen `.cpp` wrappers refer directly to old modules, not copies.
- `test/monitor.py`: offline RX/TX display parser (no serial). `test/i3_held.py`: offline selected-window exact trace parser only, hardware launch deliberately unavailable.

## Evidence
[FC-IF-002 preliminary](evidence/FC-IF-002_PRELIMINARY.md), [status](evidence/i0_status.json), [wire log](evidence/wire.log), [final session log](evidence/session_final.log), [failed supplemental log](evidence/extra.log), [monitor log](evidence/monitor.log), [offline trace log](evidence/i3_offline.log). `session.log` is earlier development revision, not the final source proof. No old RF, gamepad or TASK003 campaign rerun. No keys/configuration, binaries, or private identifiers committed.

Historical host commands are recorded in logs (reproduction only after disposition, not instructions to rerun now). GCC14.2.0/OpenSSL3.5.5 runtime, C++11, Linux ASan/UBSan. R1 host evidence is complete; I1 requires the separate local guarded build and actual artifact review. See [held runbook](evidence/I1_I3_HELD_RUNBOOK.md).
