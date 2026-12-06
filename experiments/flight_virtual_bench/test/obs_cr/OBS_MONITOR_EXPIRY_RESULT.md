# RF02-MON-EXPIRY — focused host correction / RELEASE HELD
SA normative #7417611433 and Task §16 at main e84e3dda2bad60cef2a5c40394c10e3d52f6dc34. Exact implementation parent 3eb863fd522eeec5a414300b7f78cbf4af779b55, tree 2ee9d9c634a7e66a88aba26d9caa26857cf12d61. D01–D08 and D10–D11 HOST TECHNICAL ACCEPTED by SA; D09 monitor expiry correction submitted for acceptance. No self-approval or real manifest/receipt/lease.
## Minimal correction
Monitor.render_with_expiry returns existing text and conservative minimum absolute monotonic expiry of all rendered known rows. Each uses original observation anchor + 450ms, or original anchor + (450-reported age)ms for ARMED_IDLE/ACTIVE. No known rows: expiry equals render instant, viewer returns UNKNOWN. Existing view(), feed(), boot(), lifecycle(), parser and transaction behavior unchanged. Monitor.render keeps original string API. Operator display_poll passes rendered and source-derived expiry metadata. Viewer strictly validates complete metadata, nonnegative integer timestamps, render <= now < expiry <= render + 450ms, exact BENCH_ONLY header, bounded bytes; missing/legacy/invalid/future render or impossible expiry rejected. Conservative snapshot becomes UNKNOWN if any displayed known row expires; next render still evaluates individual RX/TX freshness independently. Delayed worker cannot renew deadline. 200ms cadence, latest-only queue, separate worker and file atomic replacement unchanged. No serial or target change.
## Actual focused qualification
Python3.13.5, isolated copy of exact API-pinned local source. Original invocation log OBS_MONITOR_EXPIRY_FOCUSED.log, 1900 bytes, SHA256 a0720bbd1becb87b278281cd61733b2b0ef82321ec42e0d5fdd32950982b4e10; exact argv in log; 9/9 cases, 0.010s, execution exit0. Includes render at 400ms from source0, exact 449999999/450000000ns boundary, 500/849.999999ms counterexample rejected, ARMED_IDLE/ACTIVE reported age430ms, independent RX/TX rows, invalid metadata, slow/stalled publication, actual fake engine poll through raw RX boot parser/monitor/worker/file viewer and 200ms cadence, boot/end/UNKNOWN, bounded mailbox and failing sink. No real serial/OS device API. Test only focused monitor methods; no historical suite, admission suite or full held_plan re-execution. Prior transaction methods unchanged and not rerun.
## Exact tested and retained dependencies
19bbc3cffb4b6de807e6f76b52346ce986924a04 obs_runtime.py
80e9cf2afda1ad2f4d90080947d4630fa94c31dd obs_operator.py
06d524129e2c0cfabca0c917f6a42135791e1fd9 obs_display.py
3f64a0296e469cbcda1bd19c68ca0077c18331be test_obs_transaction_residual.py
834647b01c3b2173ecf64c6faecfd6ccd798f53e OBS_MONITOR_EXPIRY_FOCUSED.log
Unchanged dependency pins (matched exact parent local snapshot):
cf42483f2be55c01b7d39bc4c1695732dd3a002a obs_archive.py
f844783465df8db1f4d481eca325ce97b63eee67 obs_bound_runner.py
bd4ada710759bcef1f09910fe2337f6d850b7fdd obs_transactions.py
fbcd6d9bcf225e8445e3ef590813079f7d09c6a7 obs_reopen.py
811b0d4c0800209e43eba433c903e918025e906a obs_semantic.py
743ef18246966d53f53be53e16301d642f4a03af obs_witness.py
72f3732666cd58b374572b647d74a2d77817ad53 obs_order.py
9d35a99b5d4c94add739ce187390388bee008e25 obs_anchors.py
313e4d61da6a8f7642f6bcba7c11e54600f743c7 test_obs_operator.py
6623563f34b626bae29c7575b514e965ec83592a test_obs_campaign.py
b0c6be2390a982a8fa6b12320db5a049273c6cf1 test_obs_runtime.py
a098bfb655dc9167e906abf99ae22bd09644e601 test_obs_held_plan.py
ac58397f1a76e7ac13efc76a9fa91fd4f9131b8a obs3_admission.py
Frozen verifier ../i2/i3_verify.py b6adfc1bd955c629068bf572100ac3ea3154c811. Source inventory already contains all four modified Python paths; no admission changes. Parent held-plan primary log rf_full_campaign.log 97b3b0eeb977ff5866b6bba17c229e9f1b2569ee03e612e2ec55cc24a120305b, exact test source a098bfb655dc9167e906abf99ae22bd09644e601; transaction original rf02_final.log 9a088554beb4ade1d0a7de4b91a4d06350a7eead67b81c4c78be0a95bc3772aa. Parent proof not claimed as rerun on new source; only Monitor rendering envelope, display_poll and viewer changed; raw grammar/parser, lifecycle, command deadline/ACK/archive semantics, transport, recipe, capture, firmware and guard unchanged.
## Original evidence delivery
Existing original bundle OBS_RF_residual_evidence_3eb863f.zip SHA256 120d50a71ddac488a07190139eb8bb13733012ad1a8f1866db660126308eb957 recomputed from actual original bytes. ZIP CRC clean; 30 unique entries (28 original logs/receipts plus manifest and HELD proposal); exact inventory and 28/28 original per-file bytes/SHA256 match manifest; all 11 gate primary mappings match original log hashes. Existing ZIP delivered unchanged, not recreated; SA independent inspection still pending. Original Owner read-only preflight accepted historical scope; no rerun. New focused original log provided separately and exact Git blob committed. No real gate manifest PASS. D09 proposal retains primary completed exact held-plan invocation plus focused monitor supporting evidence; see updated gate proposal. Actual final corrected-head admission/offline enforcement/private staging remain separately approved future local preparation. OBS3, I2/I3, target build, COM/reset/flash/readback/restore/reprovision, servo/PCB/2S/merge HELD.
