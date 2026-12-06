# OBS-R1 consolidated continuation — PARTIAL / OBS3 HELD

Parent: ebd21156a31491e66441c2653f506d2cac8c2e9c
SA: #7410643702. Scope remains TASK-004 §§11–13; no new CR or PR.

## Corrections delivered
- F01: truthful end/fault/restore acknowledgement after actual service result; terminal fault retains actual state and refuses false ACK. Service observer records kernel transitions and safe timestamps, including fault path. Integrated native differential/deadline fixture prepared against the immutable adapter and frozen kernel/codec; not executed here.
- F02: per-phase admission, current boot/session safe-close invalidation on new begin/ready/active/nonclosed status, equal-ms monitor freshness protection, private STOP archive preservation. Semantic layer integrates historical capture/reconcile/safety/gesture functions and requires phase-local evidence and both reboot directions. Passive absence remains INCONCLUSIVE. Strict runner rejects missing mandatory evidence; full positive continuous path is NOT_RUN, not completed. Monitor changes are partial.
- F03: bounded 16x320 logger, atomic status group, deferred admission, zero/partial UART handling and loss accounting. Isolated native fake UART test executed PASS; target timing, scheduling and complete diagnostic accounting remain unqualified.
- F04: source-bound host-only differential command and held fake-process guard; exact production receipt/build admission not authorized. Real CLI always HELD; fake processes only.

## Actual D01–D11 results
| Gate | Result | Evidence / gap |
|---|---|---|
| D01 | PARTIAL | Existing auth fixtures retained; integrated differential NOT_RUN |
| D02 | PARTIAL | STOP fixture prepared; actual adapter parity NOT_RUN |
| D03 | PARTIAL | Session/queue differential prepared; integrated execution blocked |
| D04 | PARTIAL | Passive-prefix focused regression; integrated authentication NOT_RUN |
| D05 | PARTIAL | Truthful source changes and boot regression; integrated kernel snapshot test NOT_RUN |
| D06 | PARTIAL | Previously accepted service-clock component retained; actual adapter all-path qualification NOT_RUN |
| D07 | PARTIAL | New isolated native logger test PASS; integrated timing/accounting NOT_RUN |
| D08 | PARTIAL | 11 affected regression + 7 new host fixtures PASS; complete semantic integration not qualified |
| D09 | PARTIAL | Negative strict phase/final-close/boot tests; complete positive continuous fake campaign NOT_RUN |
| D10 | NOT_RUN | Formal reconciliation integrated in source; no full trace qualification |
| D11 | NOT_RUN | Ordered gesture and safety checks integrated in source; no full campaign qualification |

No full D gate promoted. 1 new isolated native executable PASS, 23 Python tests PASS (11 affected regressions + 7 new runtime + 5 fake guard). See OBS_R1_FOCUSED.log, including development compile STOP before source correction. Prior unchanged components and evidence not rerun. No actual firmware build, physical I/O, private key access, merge or automatic campaign retry.

## Owner host-only evidence fallback
Direct clone/ls-remote blocked by DNS; connector fetched API blobs but could not materialize a complete local snapshot. On a clean isolated worktree of the exact HEAD in PR submission, with baseline Git object 291211fc53dced0ddf6be13ce5130a0954c5f4d3 present, Python 3.9+, g++ and OpenSSL host development library:
```
python -B experiments/flight_virtual_bench/test/obs_cr/qualify_obs_r1.py --head <exact submission HEAD> --out ../obs_r1_evidence
```
The script verifies frozen pins and actual Git blob identities; compiles baseline and candidate native adapters only, compares transcripts and runs focused candidate fixtures. No device APIs or target toolchain. Stops on first failure. Output directory must be new and outside repo. Return qualification.log and receipt.json. Script is syntax-checked only here; no claim that the integrated suite compiles or passes. Even exit 0 is focused evidence collection, not complete D01–D11 acceptance.

## Held runner and OBS3
Run only fake transport with strict=True for phase-local qualification; preserve raw evidence on STOP; do not reuse evidence across sessions. Full positive sequence (normal/STOP/mock fault/rearm/TX reset/RX reset/rebind/final safe close) remains a blocker. Complete monitor and positive semantic validation still required. OBS3 guard remains fake-only and denies real processes, with one-use consumption and stop on first role failure. Do not invoke target firmware builds. Separate exact source admission and Owner build GO remain mandatory after all D01–D11 PASS. I2/I3/merge held.
