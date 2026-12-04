# Focused R-F01–R-F03 residual source/host closure — EXACT RELEASE HELD
Normative SA review #7416333979, Task §§11–15 at main 1c69eda9af9e03964385b61a3bf82682d088f07d. Exact implementation parent eeaa9729117254819b56b7ac06ebf97b79f07f9d, tree bdd62eb49fb2679bee552f639c1d1d1a133162b0. D01–D07 SA HOST ACCEPTED. Single scoped correction, existing draft PR #4. No new CR/PR, target build, device action, real release or receipt.
## Exact candidate identities
3a47ca7a18f3c7bfb1d756930e53c0dc34550f06 experiments/flight_virtual_bench/include/obs_generation.h
a18bd96b78105e308a75d31a9dbed332562fcb9f experiments/flight_virtual_bench/src/target.cpp (source integration only, target compilation NOT_RUN)
f05114bbba61293a5bc6b09a42e4c249a476812e experiments/flight_virtual_bench/test/obs_cr/test_obs_generation.cpp
3cefd18c40389167223781bbba8049e9c40f9d8e experiments/flight_virtual_bench/test/obs_cr/OBS_RF01_GENERATION.log
d8dfcaae2402e7ecb92f97656947ef715e811504 experiments/flight_virtual_bench/test/obs_cr/test_obs_generation_emitted.py
c8cc6168a200ff5c1d39efa1fb32e2f687232b13 experiments/flight_virtual_bench/test/obs_cr/test_obs_anchor_residual.py
c2d635cc3c3987f5dc9e137d315350e4ed9f90c6 experiments/flight_virtual_bench/test/obs_cr/obs_display.py
73cac14d954d58197d05242fc9b18b21b17b812b experiments/flight_virtual_bench/test/obs_cr/obs_runtime.py
811b0d4c0800209e43eba433c903e918025e906a experiments/flight_virtual_bench/test/obs_cr/obs_semantic.py
9d35a99b5d4c94add739ce187390388bee008e25 experiments/flight_virtual_bench/test/obs_cr/obs_anchors.py
6623563f34b626bae29c7575b514e965ec83592a experiments/flight_virtual_bench/test/obs_cr/test_obs_campaign.py
a098bfb655dc9167e906abf99ae22bd09644e601 experiments/flight_virtual_bench/test/obs_cr/test_obs_held_plan.py
bd4ada710759bcef1f09910fe2337f6d850b7fdd experiments/flight_virtual_bench/test/obs_cr/obs_transactions.py
24c51979dc49e8264b39734783f2c632963145b4 experiments/flight_virtual_bench/test/obs_cr/obs_operator.py
a20ad43d24db5bc4429bb664439b2a422537a778 experiments/flight_virtual_bench/test/obs_cr/test_obs_transaction_residual.py
635c8543bda1aa70f8df738ccbc8123f0e7a8999 experiments/flight_virtual_bench/test/obs_cr/obs3_offline.py
a4661de3d0a36607f25370b8140e63d64ebcf244 experiments/flight_virtual_bench/test/obs_cr/test_obs_admission_residual.py
ac58397f1a76e7ac13efc76a9fa91fd4f9131b8a experiments/flight_virtual_bench/test/obs_cr/obs3_admission.py
a27464899dc24857aa94c55edeaf491a0107d82a experiments/flight_virtual_bench/test/obs_cr/obs3_production.py
f1b2dbc9d6959169e25bf1b65f2da2ef87c80f02 experiments/flight_virtual_bench/test/obs_cr/test_obs3_production.py
All 19 remaining file blobs matched the exact locally tested/evidence snapshot. Actual target wrapper change: log generation provenance only after successful Tx::receive, fault on metadata logging failure; shared observer tested linked below. No frozen kernel, codec, HMAC, private config, capture transaction or threshold edits. Existing host closure expanded to 33 TX / 26 RX paths and 46 host paths.
## R-F01 (D08/D10)
TX accepted READY/STATE generation changes emit bounded FC_OBS_TX_GEN with actual accepted first80 prefix, boot and local ms, no second authentication; wrong MAC/HMAC/replay not credited by adapter. Native shared observer fixture links actual frozen codec/kernel and Tx/Rx/Inbox, not target.cpp. RX phase-local local state is authority; TX accepted generation may lag RX and must reconcile with independent STATE and packet order, no cross-device clock arithmetic. Same-ms dump ambiguity is limited to adjacent actual generation observations, old-gen STOP retained. Exact per-role/boot capture IDs, start/close ACK and session lifecycle, explicit reset-side volatile loss; peer remains bound. Frozen verifier, all-slot denominator and 0/4/5 rules unchanged. Focused raw mutations on start/close TX/RX, missing authority, ID reuse, reset identity and volatile loss 8/8.
## R-F02 (D08/D09/D11)
One first-intent absolute command deadline, actual positive returned bytes archived BEFORE timeout/identity/parser checks; unknown extent explicit on backend exception, no invented raw bytes. Timeline V2 records intent, attempt, positive/zero result, unknown extent, observed ACK and deadline/abort. Reopening independent raw span/digest, intent/extent/ACK and lifecycle checks, terminal evidence never qualifies. Boundary exactly allowed, late full/partial write preserved, late ACK rejected, silent/zero timeout and tamper tests. Live Monitor.render in shared poll path, latest-only bounded queue/daemon I/O, rate 200ms, separate read-only file viewer, stale >=450ms UNKNOWN, sink/render failure recorded without stopping serial service; no prompts overwritten. Production launch stays HELD; no actual serial or OS USB operations. One final full exact held_plan synthetic campaign, archive reopen and fake live sink PASS. Previous absent-exposure INCONCLUSIVE retained at accepted parent scope; not rerun.
## R-F03 (admission)
Inspect actual compile roots and ignored inventory for candidate lib/include/src/test and frozen upstream include/src, deny untracked shadows, aliases (symlink/reparse/hardlink), extra INI/override, nonempty libdeps. Gate logs constrained to exact ignored experiment evidence/local/OBS3_QUAL/ paths, original SHA256. Reject unsupported tool overrides. LocalContext.observe binds owner-supplied offline policy and observed Python/Git/PlatformIO package/PATH pins, exact SDK/compiler/package/symbol checks retained, pinned sanitized subprocess environment. Missing/changed offline policy denies admission. OS egress deny for full process tree and SDK read-only/no-install/update are external Owner-enforced prerequisites, not a firewall/ACL that Python can independently create or attest. Actual corrected-head admission collection and policy evidence not yet available; accepted historical Owner preflight preserved and not rerun for outer echo. No actual install, SDK update or build. Existing external release, exclusive canonical ledger, one-use receipt/role lease and TX collection before RX architecture unchanged. See gate proposal; no real manifest PASS, approval, receipt or admission digest.
## Actual execution, completed separate invocations
Host GCC14.2.0, OpenSSL3.5.5, Python3.13.5, exact API source snapshot (direct git DNS failure exit128, no checkout fabricated).
- Native: g++ -std=c++11 -Wall -Wextra -Werror -pedantic -O0 -DFCL_HOST -Iinclude /mnt/data/obs_r61/src/*.cpp test/obs_cr/test_obs_generation.cpp -lcrypto -pthread -o generation; ./generation. Compile and run exit0, actual grammar log OBS_RF01_GENERATION.log. Linked dependency pins retained from parent: fc_session.h 5d866360dce4b886380118965cde2996bb350e9a, fc_session.cpp 779827a4aff763f91020779412c61940c29eae78, fc_link.cpp f1b4a28c0ceca3d9e02b374f01d5f8ed84067a4b, fc_crypto.cpp 807deb14b6cdd40c75ee23003c6ac7e7f9fc74dd, gp_protocol.cpp 722400d7c10c090066aa4107857bd64334ec20c8, fc_safety.cpp bc6100fc5269e0bd35c71832e772ac9367c4d551. No re-execution of R1/R6.1/B1 native suites.
- python -B test_obs_generation_emitted.py: 2/2, exit0 (parser grammar unchanged by subsequent lifecycle fix).
- python -B test_obs_anchor_residual.py: final 8/8, 11.714s, exit0.
- python -B test_obs_transaction_residual.py: 11/11, 0.036s, exit0; later parser lifecycle correction does not change transaction fixture paths.
- python -B -m unittest, selected eight SourceTests named in rf03_final.log, OfflineTests, production CollectorTests/SdkTests/OfflineDriverTests, test_obs3_admission, test_obs3_preflight, verbose: 42/42, 4.572s, exit0. Exact selected tests listed in original log; no claim of other production suites rerun.
- python -B -m unittest test_obs_runtime test_obs_r1_runtime test_obs_monitor_archive -v: 26/26, 0.022s, exit0 on final parser.
- python -B -m unittest test_obs_held_plan.Tests.test_exact_held_plan -v: 1/1, 15.626s, exit0 on final source, one full exact recipe after corrections. Total 90 Python cases across separate focused invocations, not a single 90-case run, plus native shared observer execution.
## Original log identities (raw bytes delivered separately)
rf01_native.log b279e6d295aa1934b63b1c5a3a7aaaa0034199229a00fb854f554cce0b862d05
rf01_emitted.log 92ff12f351804b32161dd228de75b27fd3c5c54efdd8956ca37d1910334b530c
rf01_release.log e99f72e1f1f1aee406823449a754386847bdfda46251ee73009f35dba0f650d2
rf02_final.log 9a088554beb4ade1d0a7de4b91a4d06350a7eead67b81c4c78be0a95bc3772aa
rf03_final.log f5918f82152d7f86b0271ea83e35cac1ecf1b6bc0b2bbd0b3550e2900e635252
rf_runtime_final.log 6a8350576714936e9208188b85df32e951214d51a5308607bf6a87245ed866f1
rf_full_campaign.log 97b3b0eeb977ff5866b6bba17c229e9f1b2569ee03e612e2ec55cc24a120305b
Retained earlier revisions/counterexamples:
rf01_initial.log 067e7062ddbfb8653bea4f4c06e3d4630109b48b6deea8a1dba28127fcac7807
rf01_focused.log 61b822f88b17b6479880242384caea48c41bfd4d73b538b318aedb9bab845d94 (mutation fixture removed whole record but retained zero-length chunk; corrected fixture)
rf01_final.log 11434077d82b77b6e46d892bd5d7c48a9c1573add5f77a3600b49341ca3911cb (earlier focused pass, superseded)
rf01_parser_stop.log 4a0bcad6ecd054bb26503adc52c3680e8f09da8649dd61302bc81fbf3408cfdb (new lifecycle check applied string parser to already-normalized ms integer; corrected source)
rf02_initial.log 119af10b58d45c090f27d10cbedfbb613f1b4ca4d6bf0c32b8f642efc36b4422 (earlier ten cases, superseded)
rf03_initial.log 53828cc241247127bd05590f4e77e5237ef7533e7d80f16e6b500dcee503d3b8 (symlink fixture Git dirty due slash ignore; corrected ignore and verified clean)
rf_runtime_regression.log 68897fae8648ba0313317e1991c72dfc9308e3a9fe10e65431ab1cdef2322e97 (earlier parser regression)
No automatic unchanged retry or manufactured PASS.
## Retention and disposition
D01–D07 HOST ACCEPTED by SA #7416333979 at prior exact scope. R1 qualification raw f504446fa9345ff91a32e4985fd8b1f00beecb7c85227d88304d575dc539543f and receipt 2d1d73c8c7e7e5fd91ed2b953378e926936a02e6b8f2b98c4494471059161dd6; R6.1 raw a80de0238cf9070f972b039c9187fe40d85696ebfe29f77c4e51bad2414f83a3 (8213 assertions); B1 combined raw d9ac1fe359fea7fbfec0b99c73d786ca8d178db62d57243d319ad604272f2e16 (201 exact wires, two STOP, 11284 simulated calls). Historical source/test pins per OBS_R61_LINKED_RESULT.md and OBS_B123_FINAL_HOST_QUALIFICATION.md, unchanged capture/codec/kernel/adapter cpp and frozen verifier b6adfc1bd955c629068bf572100ac3ea3154c811. Owner preflight raw 1515 bytes 64937b679e80c0878bc2ffb8b87e589d0201812aa65bab0ce2766f240c0ac195 accepted at eeaa972, no false claim about outer exit. D08–D11 residual qualification evidence submitted for SA independent review, not self-approved. B4 target/physical NOT_RUN, I2-F01/F02 and risk later. OBS1/2 exact release HELD; OBS3 build, COM, reset, flash/readback/restore/reprovision, servo/PCB/2S and merge HELD. No Owner build GO request.
