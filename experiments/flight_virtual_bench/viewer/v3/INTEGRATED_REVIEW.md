# TASK-005 — Integrated AI-SW correction and readiness receipt

ROLE AI-SW | Design/25 approved 5bd4e20b695d8646ef1460efcca1dd61b5de974d | Task 32b4a6ccf93f4d6183268914edc0ff6cf62c7bce | PR #6 draft | no merge.

## Findings and disposition
- Timing: eliminated synthetic activation integration tick and early first PWM frame. Integer accumulator 333/1000; old held command integrated before next latch. Step quantization 3–4ms, not electrical timing.
- Model admission: distinct sample watermark survives STOP within boot; independent age horizon, scheduler gap and boot/session/generation invalidate commands and delay history. No stale restart. Unchanged R1 parser and Observation imported. Replay requalifies observations; cannot reconstruct missing wire frames or exact original live scheduling.
- Motion: pre-PWM target, held angle and modeled angle distinct. Rate limit/travel clamp flags distinct, peak finite-difference demand (includes steering/throttle changes) visible. Phase continuous when effective inputs change. Real response remains unmeasured.
- GUI: rigid rotation of all vertices/horn, explicit axes/buttons, RX link with TX health inferred from RX only, target/error/speed, reference/assumed/measured labels. Non-ACTIVE fresh RX-only profile apply; separate profile ZIP and preserved residual angle. No serial write.
- Evidence: source SHA256, schema revision, explicit scheduler-gap event, bounded rows. Instantaneous rate/travel flags at logged rows do not establish no internal transient limit.

## Executed evidence
Local Python 3.13.5, Tk 8.6 via Xvfb. Git checkout unavailable (DNS); reconstructed local V3 source from GitHub connector and verified exact Git blob identities. Parent R1 imports copied as exact relevant sections only, not full repo: parser/Stream section 4521 chars FNV1a 8505dbb6 (parent blob 8d50a891c4cf197e1890161f0009c51513553622); V2 constants/Observation section 2576 chars FNV1a c7cfd75b (parent blob 34e8ed72cbb7c2e4e5d2f3c733b36a65df096269). No changes to parent files.
- model.py f9a370554d7b8c546503e416dc20fd27f8b3504b / SHA256 a4441f21ac97c11878d719d3cd0ef36007d28e8c81d8bbece38fd2bfa022ec99
- app.py 79a6b6908e02c0e22d778b9b0970a2932e250de4 / SHA256 7793fced16333c31a9ee0a09a60589658310c5a20d23782438e7468f2e4c61cc
- test_v3.py 1c3dc120636c705f2415b32dd31e6484946e1500
- gui_smoke.py 9b3752728a9ae9e907192f29b8e0c705a6a4c52e
- gui_tuning_smoke.py a2cb578d7e9fc97fd21a3803f38a500869d8370e

PASS: python -B test_v3.py (18/18 in 0.084s). PASS: xvfb-run -a python -B gui_smoke.py (2 open/close cycles, fake serial write forbidden, valid ZIPs, ACTIVE/STOP counts 8/8 and 8/9). PASS: xvfb-run -a python -B gui_tuning_smoke.py (ACTIVE rejected, STOP applied, two valid profile ZIPs, upper 16/18deg, one PROFILE_APPLIED). PASS: two actual R1 offline replays from Owner archive SHA256 676f8c74db3846a77f3ceca0c3410424753ecf0271cb805a8b1b5d9ebd8c0b59 (58722 bytes). No raw device log uploaded to GitHub.

## Actual R1 replay (same fixed-amplitude profile, only waveform differs)
Both: 2079 rows, 2051 samples, 1111 observed ACTIVE, 1097 enabled model sample rows, 14 conservatively withheld, 940 non-ACTIVE samples including 66 STOP, zero non-ACTIVE/STOP pulses, 12 UNKNOWN/STALE events with no pulse, one session, no truncation/errors, ZIP CRC valid.
| Metric | V2 | V3 triangle | V3 sine |
|---|---|---|---|
| PWM L min–max us | 1320–1720 | 1348–1700 | 1347–1701 |
| PWM R min–max us | 1321–1719 | 1338–1671 | 1329–1676 |
| RMS model tracking error L/R deg | N/A | 6.5149 / 6.2191 | 7.7828 / 7.4418 |
| Peak requested target speed L/R deg/s | N/A | 2285.44 / 2104.49 | 2830.45 / 2835.95 |
| Max observed modeled rate L/R deg/s | N/A | 381.48 / 322.23 | 493.73 / 426.71 |
| Rate/travel limited logged rows | N/A | 0 | 0 |
V2 ranges taken from same V3 admitted sample subset; V2 has no dynamic tracking estimate. Triangle lower RMS under this model/profile only. Peaks include abrupt input changes; not measured servo capability. Triangle ZIP SHA256 b53bb86afdddcd359db374bb729e21e74abca3765ab485667872bee38397c44f; sine ec3eb49c9bc413d4841d596036513a7c8138ac7fa4017cef5a9596c2906b3a84. Commands: python -B app.py --replay OWNER_ZIP --out OUTPUT --wave triangle (or sine). Defaults identical, fixed mode.

## Remaining risk / SA change request
CR-V3-001: ACTIVE steering or variable amplitude step can cause target discontinuities; recorded peaks exceed reference 750deg/s. Plant is rate limited, no instantaneous modeled angle jump. Design/25 explicitly says activation-only smoothing; do not add an ACTIVE slew/filter policy without SA review. Proposed evaluate phase-preserving bounded amplitude/steering slew and latency trade-off; never delay STOP/disable, never modify R1.
NOT_RUN: actual Windows COM live, actual Windows responsiveness, real servo characterization, physical linkage, PCB/2S/flight. GUI fake test is not USB timing proof. No firmware build, flash, or historical firmware rerun. No copied ESP-FLUTTER source/assets. Reference-only research pinned 7ea77d8eaf7b1db67f2c018e3623eaa8998d3809; direct phase integration, triangle/sine, fixed amplitude frequency control, asymmetric/differential mixing, trim/profile/PWM principles; reference refresh/endpoints not imported. Model uses Design/25 assumptions.
Disposition: HOST_SIMULATION_PASS for exercised tests; functional live and SA review pending; real servo, PCB, 2S, flight and merge HELD.
