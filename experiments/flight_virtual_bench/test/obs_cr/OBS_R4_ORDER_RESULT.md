# OBS-R4 focused formal trace/order delta
Parent 7fcc83f19ecae9f3579372124e7a2a27faacc04c. Existing SA GO; host only.
Actual local Python command results:
- python -B test_obs_order.py: 16/16 PASS exit 0 (5 positive phase subcases, 20Hz grid and wrap, compressed slots, boundary denominator, missing/duplicate ARM, local/marker mismatch, no auto motion, wrong event order, mapping mismatch, actual STOP/stale marker mismatch, mock order, unexpected STOP).
- python -B test_obs_runtime.py: 11/11 PASS exit 0
- python -B test_obs_r1_runtime.py: 7/7 PASS exit 0
- python -B test_obs_monitor_archive.py: 8/8 PASS exit 0
- python -B test_obs_witness.py: 10/10 PASS exit 0
Total 52/52. Actual console log Git blob SHA1 02a0b4c085874b8953d54ce132df82a63c12a98c (local; summary here).
Tested source/test Git identities:
72f3732666cd58b374572b647d74a2d77817ad53 experiments/flight_virtual_bench/test/obs_cr/obs_order.py
3aeb129931561e21b26b437a87a1c0cf3ac257d7 experiments/flight_virtual_bench/test/obs_cr/obs_semantic.py
77939a1a5876ac13776bd21a86c5fe3a4f0d708d experiments/flight_virtual_bench/test/obs_cr/test_obs_order.py
Dependencies obs_runtime.py 77a07afd4175ffe79c56a3c844f8077d655fa97b; obs_witness.py b7c4f078da7963e7716b2bda072beb56b07ed8e6. Frozen historical verifier i3_verify.py b6adfc1bd955c629068bf572100ac3ea3154c811 read via GitHub API, not executed in this local snapshot (DNS prevented clone). Supplemental fixtures use normalized matched records and actual local-row parser; full gesture duration and exact prefix reconciliation via frozen verifier remain to be integrated/executed in complete raw campaign. No D10/D11 full PASS; no new D-gate promotion. Conservative capture boundary accounting remains strict; possible real boundary feasibility must be demonstrated, not relaxed. No native/target changes, builds, hardware, new authorization, merge or repeated native suite. OBS3 HELD.
