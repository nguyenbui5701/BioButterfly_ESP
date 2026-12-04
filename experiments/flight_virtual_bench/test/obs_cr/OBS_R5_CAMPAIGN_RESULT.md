# OBS-R5 continuous fake campaign — actual focused execution
Parent 39a44da04547115ab8e9baf25226f42c3068c644. Strict FakeRunner through all ten phases, actual index_archive_v2, frozen i3_verify.py, semantic layer and reopen. No mocked verifier return. Synthetic serial only, not a cycle-accurate firmware simulation or radio proof.
Frozen verifier materialized from API, git hash-object b6adfc1bd955c629068bf572100ac3ea3154c811 exactly matches GitHub; clone DNS failure retained as infrastructure limitation. No change to frozen file.
Development STOP preserved: first complete/no-exposure runs raised TypeError: unsupported operand type(s) for -: 'str' and 'str' in obs_witness.py duration=elapsed(stop['data']['ms'],start['data']['ms']); 2 errors, exit1. Original local log SHA256 a572c94be00769865454be2911f7dd0944ffb569f9c756b26aa7ed9f93f5ce41. Explicit source correction normalizes validated ms, not a repeated unchanged attempt.
Final execution python -B test_obs_campaign.py:
test_bad_build ... ok
test_bad_deadline ... ok
test_bad_recalibration ... ok
test_complete ... ok
test_missing_arm_transition ... ok
test_missing_recalibration ... ok
test_no_exposure ... ok
test_peer_emission_missing_from_dump ... ok
test_unconsumed_script ... ok
test_wrong_control_prefix ... ok
test_wrong_reject_counter ... ok
Ran 11 tests in 19.245s
OK / exit 0
Actual positive semantic fixture: 10/10 stages, 201 normal slots, STOP/timeout 3 ARM+2 recovery, mock fault 2 ARM, both reset roles 1 exact qualifying witness each, final archive re-open equality; no-exposure case INCONCLUSIVE; hardware_acceptance false in both. Mutations recompute chunk hashes and offsets. Calibration must be repeated after TX reset, retained peer trace must bind active CONTROL and TX witness prefix/time. Strict runner denies unconsumed script.
Affected regressions: runtime 11, R1 runtime 7, monitor/archive 8, witness 10, order 16 — 52/52 PASS, all exit0. Total 63/63 host tests. Prior native assertions retained unchanged; no native rebuild or historical campaign.
Actual final test log SHA256 81cc7ffe69ab799242bbb96e874737aa59cdfe7de17606230a659f0d3a6fcb63; regression log SHA256 f2503dfdfcb9ef9fcd9328f9785cdae16fb1095a1085b454ed0fdb2ed0ac07ee. Full originals retained locally; this is a summary with literal test names/results.
Exact tested Git blobs:
b4c2d8acee3f5e44947115d728b41704635c7d1c experiments/flight_virtual_bench/test/obs_cr/obs_runtime.py
80fb1ef7da81da4aabab5aa433a938c7f14331f1 experiments/flight_virtual_bench/test/obs_cr/obs_semantic.py
1f6ea080950fb0f7b5e889ad3a117c7143f9fb92 experiments/flight_virtual_bench/test/obs_cr/test_obs_campaign.py
Unchanged dependencies: obs_archive.py cf42483f2be55c01b7d39bc4c1695732dd3a002a, obs_reopen.py fbcd6d9bcf225e8445e3ef590813079f7d09c6a7, obs_order.py 72f3732666cd58b374572b647d74a2d77817ad53, obs_witness.py b7c4f078da7963e7716b2bda072beb56b07ed8e6.
Remaining: D08–D11 now have integrated positive/negative host evidence, not full gate promotion. Synthetic transcripts do not establish timing, actual target logger capacity, real boot causality or actual RF exposure. Fixture is not a cycle-accurate model of every callback/heartbeat/scheduler slot in challenge phases. Real serial port identities and production launcher/source-bound build admission remain held. D01–D07 integrated accounting/backpressure completeness and target observability issues still require closure. I2-F01/F02 and actual physical gates held. No new build, device operation, merge, or authorization.
