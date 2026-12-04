# CR-FCL-OBS1 — exact test matrix (planned unless marked actual)
All new tests focus changed diagnostic integration, no historic campaign rerun. Test-only fixtures offline; never synthesize live pilot/replay. Every actual target/bench gate remains NOT_RUN/HELD.

| ID | Role | Required focused evidence / criterion | Status |
|---|---|---|---|
| H01 | host | Raw chunk exact coverage/hash, role and host clock; missing/modified bytes rejected | actual fixture PASS |
| H02 | host | Terminal phase cursor, no out-of-order or retry | actual fixture PASS |
| H03 | host | RX ACTIVE and ARMED_IDLE age+elapsed449/450, duplicate timestamp no refresh, wrap/reverse; UNKNOWN distinct from zero | actual fixture PASS |
| H04 | host | Counter partition, boot mismatch, overflow/drop, tick10000/10001us | actual fixture PASS |
| H05 | host | Private old pair/authenticated/kind/reason/boot/window; absent exposure INCONCLUSIVE, accepted old frame STOP | actual fixture PASS |
| H06 | host | Both reset directions peer bound, reject end/dump before reset, peer interruption | actual fixture PASS |
| H07 | host | No observation -> UNKNOWN, launcher HELD exit2 | actual fixture PASS |
| D01 | RX/TX | Unchanged codec open/valid, wrong peer/key/shape never authenticated; classification mutually exclusive after open; exact per-kind count and unexamined tally | planned |
| D02 | RX | Current-pair STOP old gen/seq allowed as before, priority before ordinary; no freshness credit; wrong nonce/session STOP rejected; exact baseline decision parity | planned |
| D03 | RX/TX | Valid stale pair/session/gen, duplicate/reverse, phase window/epoch/queue cases; accepted counters and reason; no admission side effects; compare old/new outputs/freshness using focused native fixtures | planned |
| D04 | RX/TX | Closed diagnostics bounded actual arrivals, no response or provision; missing exposure INCONCLUSIVE; no duplicate auth on normal path | planned |
| D05 | RX | Boot, pre-READY, READY, end/fault snapshots from actual state, zero/disabled outside healthy fresh ACTIVE, boot identity reset, no phase inference | planned |
| D06 | RX | Instrument every kernel-call path: tick, batch overflow/STOP/ordinary, fault/transport/restore, provision/invalidate/clear, telemetry/expire; fresh clock wrap/reversal, over10ms fail-closed, no recursive fault | planned |
| D07 | RX/TX | Bounded ring/logger, UART full/partial/zero progress, overflow/drop/saturation, ordered snapshot IDs, preserve STOP safety, no callback crypto/log, no secret output | planned |
| D08 | host | Actual OBS1 raw grammar, chunks/commands, boot boundaries, status/trace exact identity, duplicate and malformed records, phase counter conservation, role-specific build pins | planned |
| D09 | host | Full phase engine with fake serial transport, wrong port/identity, unexpected reboot, command allowlist, timeouts, no retries, both peer-live reset paths and loss of volatile reset-side trace; replay no-exposure HOLD | planned |
| D10 | host | Formal all-slot denominator incl skipped/invalid/boundary, exact 80-byte CONTROL prefix including nonce/gen/session/seq/payload, RX actual acceptance/STOP; tag not logged; STATE independent, no live-seq requirement | planned |
| D11 | host | Ordered neutral>=500ms, B1>=1000ms+release, intersample gap<=100ms, B4 STOP <=50ms, stale<=500ms and pause>=2s, recovery/new gesture, mock fault/restore/clear, no auto-motion | planned |
| B01 | affected role(s) | One new build each only after separate build GO; receipt, key/config reuse, SDK pins, binary manifest and image_info, range fit | HELD |
| B02 | final candidates | Focused no-actuator call-site, indirect limitations and boot-chain/security/OTA documentary closure, explicit risk acceptance | HELD |
| P01 | bench | Exact role/build/protocol/sdk/key-ready and USB-only, zero boot/pre-READY, calibration, explicit handshake; no auto-arm | HELD |
| P02 | bench | Normal >=10s at20Hz, >=95% exact unique RX accepted matching CONTROL/all scheduled slots, both steer directions, throttle/release, zero overflow/unexpected fault, actual RX kernel max<=10ms | HELD |
| P03 | bench | Active B4 STOP <=50ms RX-local + actual zero, no auto-motion; neutral recovery + full new ARM; pause>=2s, stale<=500ms RX-local, explicit rearm | HELD |
| P04 | bench | Mock fault while active, FAULT_LATCHED zero, restore/clear, DISARMED zero, full new gesture | HELD |
| P05 | bench | Reset TX once while RX remains bound, stale zero, TX boot/closed, passive authenticated old STATE rejection if exposed; new explicit handshake and new nonce/session; no auto-arm | HELD |
| P06 | bench | Reset RX once while TX remains bound, TX UNKNOWN/normal sends suppressed, RX boot/pre-READY actual zero; passive authenticated old CONTROL rejection if exposed; explicit new handshake and no auto-arm | HELD |
| P07 | bench | All lifecycle, raw/chunk/command and identity hashes, actual rejected-frame exposure both directions (missing=INCONCLUSIVE), safe end/dump and receipt; FC-IF-002 final SA | HELD |

Actual host test command: python -B test_obs_host.py (seven cases, multiple negative subchecks); python -B obs_host.py exit2 expected. No target build or old test execution. These fixtures do not implement D01-D11 or P01-P07; D08-D11 must pass on final parser/runner before release. No acceptance relaxation or hardware run under source proposal.
