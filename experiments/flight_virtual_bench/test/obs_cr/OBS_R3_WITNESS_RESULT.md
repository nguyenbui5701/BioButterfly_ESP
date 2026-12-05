# OBS-R3 reset witness focused host delta
Parent ffb5ab1baabe9ef9beac0679529f28c63da9e678.
Actual local Python execution:
python -B test_obs_witness.py: 10/10 PASS exit 0 (both reset roles, zero exposure, delayed log, wrong prefix, missing emission/rejection, accepted/STOP counter, wrong phase, early end).
python -B test_obs_runtime.py: 11/11 PASS exit 0
python -B test_obs_r1_runtime.py: 7/7 PASS exit 0
python -B test_obs_monitor_archive.py: 8/8 PASS exit 0
Total 36 tests, 0 failures.
Tested Git blob identities:
b7c4f078da7963e7716b2bda072beb56b07ed8e6 experiments/flight_virtual_bench/test/obs_cr/obs_witness.py
c65844bb6dbba00eed557e86e3c3fbfb86b960c2 experiments/flight_virtual_bench/test/obs_cr/obs_semantic.py
12e916d367a832a384a4a67064f4f87b06cbacc0 experiments/flight_virtual_bench/test/obs_cr/test_obs_witness.py
Raw local console log Git blob hash e767fcae1eda7bfd5278b688b51a5b4b1f8ac67c (local evidence; this file is summary).
Fixtures use indexed synthetic records; emission/rejection lines parsed with current grammar, not full raw journal campaign. No claim of actual radio traffic. Conservative peer-local anchor required for temporal exposure credit; absence INCONCLUSIVE. Host log receipt time alone is not send time. Host buffering may still limit causal certainty; full integration and independent review remain open. Native/target code unchanged; no new D gate promoted, no hardware or firmware build, OBS3 HELD.
