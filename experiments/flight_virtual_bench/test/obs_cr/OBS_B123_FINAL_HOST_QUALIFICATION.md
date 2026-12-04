# B1–B3 final focused host qualification — LOCAL PREFLIGHT HELD
Parent d30fa98e14c1fa007e37cb88f9ae13098e439cf9, tree b7c77b310b946a6e490d736ada10928de8cf20a1. Normative SA #7413958910 and Task §14. No new CR or PR; no build/device authority. Supersedes only the outstanding host qualification in OBS_B123_CONSOLIDATED_RESULT.md, not historical evidence or STOPs.
## Changed files and exact tested identities
f844783465df8db1f4d481eca325ce97b63eee67 obs_bound_runner.py
b8c29159c13b57cd37e88068ffe8002dc0e46e4f obs_operator.py
743ef18246966d53f53be53e16301d642f4a03af obs_witness.py
c869e9022b03d298ef346ab45c85401eb04359d4 test_obs_witness.py
70bce8f12648a2bebf532ebd7f4e733b0a558cbb obs3_admission.py
0106028931c5b5a835cacc945284d03dbf3f6501 obs3_production.py
4ec314216b7daec15d363c6c885d5ecda489d7d9 test_obs3_production.py
e2a03fc09101323385bd1002e6a92d84f87c7193 test_obs_held_plan.py
c985773b384786b53b5eba23adafb004193e01bc test_obs_capture_load.cpp
7b2a169c7f804d44e744ebe9d1095edf0c539e86 OBS_B123_CAPTURE_LOAD_FINAL.log
No change to target.cpp, capture shared path, build_meta.py, frozen verifier, codec/kernel, thresholds or private configuration since parent.
## B1 combined native load
Native host g++ C++11, FCL_HOST, OpenSSL, pthread, existing exact linked five cpp files and headers from parent, test_obs_capture_load.cpp. Compile exit0, execution exit0, exact actual console log OBS_B123_CAPTURE_LOAD_FINAL.log. 201 captured TX scheduled slots/201 trace rows, 202 RX rows (one uncredited leading pre-TX frame), all 201 exact full-wire matches, 2 STOP. Actual linked Tx/Rx, Inbox, HMAC, kernel, Slots, SendGate, CaptureWindow, Trace, Logger. Callback inserted after empty start/close snapshots, held in-flight STOP after TX end; late callback after close is classified closed, no new acceptance/STOP. Wrap, queue/accounting, 5 status groups, 51 live groups, 351 zero-progress, 348 partial writes, 675 deferrals, 11284 kernel service calls max_us1000 on synthetic clock. Combined load uses shared production components in native owner-like harness, NOT the entire target.cpp compiled or real UART timing. No threshold changed. Prior actual grammar, 0/4/5 strict boundary cases and capture counter mutations retained.
## B2 exact held recipe and deadlines
Added wait_peer_witness (bounded actual observed MAC emission on current boot/session/generation plus fresh matching ACTIVE state), RX safe boot evidence before phase transition, operator/observation deadline after poll, linear poll-prefix audit including admission/handshake/capture/boot deadlines, same-port raw byte ordering in witness verifier. Causal cross-device evidence still requires distinct host observations, no cross-device clock arithmetic. Exact held_plan executed with synthetic command/response and human schedule, TX same-handle and RX reenumeration, full ten stages and reopened raw archive; positive SEMANTIC_FIXTURE_PASS, absence INCONCLUSIVE, no real port/USB/RF. Other reset-mode combinations tested in retained operator fixture. Human schedule is synthetic, not cycle-accurate target simulation. Initial STOP: RX banner preceded safe state; fixed actual wait. Second STOP: fixture exposed unsolicited future reboot banner before reset; causal fake backend correction only. Third run INCONCLUSIVE due peer-local anchor observed before new boot; fixture schedule separated raw polls without weakening exposure proof. All retained. Archive audit traverses events/polls once rather than rescanning every prefix; previous aggregate timeout not relabeled PASS.
## Actual affected test runs, separate completed exits
- python -B -m unittest test_obs_held_plan.Tests.test_exact_held_plan -v: 1/1, 14.720s, exit0; positive full exact recipe.
- python -B -m unittest test_obs_held_plan.Tests.test_exact_held_plan_no_exposure -v: 1/1, 15.153s, exit0; negative no exposure.
- python -B -m unittest test_obs_held_plan.Tests.test_poll_prefix_deadline test_obs_held_plan.Tests.test_rx_banner_without_safe_boot -v: 2/2, 0.020s, exit0.
- python -B test_obs_witness.py: 12/12, 0.002s, exit0.
- python -B -m unittest test_obs_operator -v: 11/11, 27.824s, exit0.
- python -B -m unittest test_obs_bound_runner -v: 12/12, 11.594s, exit0.
- python -B -m unittest test_obs_runtime test_obs_r1_runtime test_obs_monitor_archive -v: 26/26, 0.020s, exit0.
- python -B -m unittest test_obs_campaign -v: 19/19, 31.292s, exit0.
- python -B -m unittest test_obs3_production test_obs3_admission test_obs3_preflight test_obs_capture_emitted -v: 39/39, 1.452s, exit0 (21 production + 18 others). Later changed only production collector and its tests; 24/24, 1.338s, exit0 on final production blobs, replaces 21 earlier production cases, unchanged 18 retained. Totals 126 test cases across these focused suites, not a single aggregate execution, not historical test count. Exact final tests pinned above; unchanged dependencies from parent.
## B3 read-only collector
Split local review from actual admission. Optional gatefile for read-only; if absent, NOT_SUPPLIED_RELEASE_HELD. Review verifies actual checkout, frozen132, SDK, prior consumed receipt/config/artifacts; candidate private bytes optional only if both unstaged, reports candidate_private_staged false; no copy/key generation. Partial or mismatched staging denied; production observe() still requires exact D gate manifest and staged identity. No real gate manifest or receipt issued. External local authorization remains independent. Actual Owner checkout, SDK and prior identity preflight NOT_RUN here; actual local command required. Collector success exit2 is intentionally HELD, exit1 STOP. No actual hardware or target build, no SDK install/update.
## Original local log SHA256 (raw retained in host evidence archive)
capture_load_final.log d9ac1fe359fea7fbfec0b99c73d786ca8d178db62d57243d319ad604272f2e16
held_positive_final.log ada22c294d5e0dc47f9c9d8c7e1c1a7407e4c16e9a1e48b4156daf82b89e252b
held_absent_final.log 1cf08afc39df1adc095fc7f5ae8f08f85e3373e03f1139bce995b2cc34c5d681
held_deadline.log 397fe33afee559a557c38c8d6e3bfdf6b3849d5f164ed1079864a044fd10bbeb
witness_final.log 640f9fc9f906407a400132dd50ddd9eb62e4ff8d147dd3e87fb2e1e7199e97e9
operator_regression_final.log 649be0c8fae64088c3348cb710c4116c0695ff47ddbe903450446567d256d654
bound_regression_final.log befeeef789bd932227555222d433d36bc232bd75688c580e8890e4048df4ae87
runtime_regression_final.log 944b49a190952874d6923be5ae59b5aaf1b660ca049b7691e63b3ac1a225fd46
campaign_affected_final.log 9c73f2ab37ca230bfa46258a642fa1c796f0c3e1b7cf911f4bf734abfee5bbd6
guard_regression_final.log 0f149376ba5332ab2a73c58b376ddf3f7592dc0314899fb4f7ccdd08f78954ee
production_preflight_final.log 998a7b0a1ad41ca565f33898b6f0b5f286c824a9591c8625d2341285c6f037eb
held_initial.log 1d2693a3363d10b86399f3525ec57287228d8dcbc8aad817f8899546481663ac
held_boot_fix.log 64b5cc6fb9ff8d91eb8beda1e29bd8ed9564617ce90460bdbd54cd0ca883085c
held_causality_fix.log 4d92e567ca908e0607e12956c0d58f286872405c3f6af83e1571c6245b3000e7
held_exposure_diagnostic.log 0e2f751e9dc0a4a97310b18a626f151d237910b83ca82969eb80d5bf03e14ce2
held_final.log 7c36dc212a3f27b966ea19c34993baaf6d825887ac49c347cde99b597b354d3b
## Gate disposition for SA (not SA approval)
D01–D06 historical HOST ACCEPTED, unchanged actual linked evidence; no repeated historical suite.
D07 shared actual dual-adapter capture load and prior sustained logger, actual host evidence available. D08 actual serializer/parser plus final raw semantic 19/19 and poll/audit negative tests. D09 exact held recipe + operator/bound runner positive/negative, synthetic only. D10 actual native full-wire capture matches, final strict 0/4/5 boundary and raw counter fixtures. D11 actual STOP and ordered gesture semantic/held recipe tests, not real pilot. Host evidence assembled for D07–D11 for SA assessment, no unilateral gate approval. B1/B2 source/host qualification candidate; B3 source/fixture qualification candidate, actual local collector pending. B4 target compilation, real memory/UART/service/RF, I2-F01/F02, physical risk and all physical gates NOT_RUN/HELD. No new build GO requested.
