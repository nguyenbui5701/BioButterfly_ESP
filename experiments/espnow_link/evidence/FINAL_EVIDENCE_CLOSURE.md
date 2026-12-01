# TASK-001 — final evidence submission 2026-12-01
ROLE=AI-SW. Approved design 5f133d4e63fd2aa14085600e6742a847f151ea4e; ADR-019 0cac45ae57ab9534911f239d3a526e7497de9681. Latest main 3f7d272bf048307fe454d0d26fffb9a50830539f; task Section 16. SA decision https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7314326837. Runtime SHA 1076bfbc9fb20f05560339d9010205ac4b130207. Starting PR head f06a9c855cfad1adcd4edc1ed6c932dd9cb51c07, archive import d33f069281d4cb0d55550294e0656693e9800e98. Only documentation/evidence under experiments/espnow_link; no source, config or firmware changes; no rebuild, flash, reprovision, restore, RF rerun, authorization creation, merge or Task/Design edits.

**PHYSICAL_LINK_PASS / FINAL_EVIDENCE_SUBMITTED_WITH_DOCUMENTARY_GAPS / SA_DISPOSITION_PENDING / NO_HARDWARE_RERUN.** Not SA approval or formal LINK_TEST_PASS yet.

## Inventory
- physical_20261201/ — all 30 archive entries, CRC PASS, original content byte-preserved, Git blob identity 30/30, archive manifest original ZIP SHA and per-file SHA256/size/Git blob SHA. Original ZIP not committed; normalized entry paths only. No real MAC/keys/binary/backup information identified in source archive.
- physical_20261201/RF3_original_capture.log — recovered original RF3 mixed serial log normalized LF; prior source label PENDING_TRACE_REVIEW retained.
- physical_20261201/host_console.sanitized.log — full recovered console normalized to UTF-8 LF; readiness prompts preserved, not treated as independent measured distance evidence.
- deployment/RX_upload_20261201_194549.sanitized.log — actual RX upload complete log, MAC redacted; original UTF-16 normalized. auxiliary_manifest.json binds original and published digests.
- deployment/DEPLOYMENT_HISTORY.md — prior STOP/approval decisions with immutable source links, R3.3 historical user-report summary and explicit missing originals; not a receipt.
- status.json, README.md, RF-IF-001.md — current provenance and handoff; S04 original logs and historical checkpoint retained unchanged.

## Offline reconciliation (AI-SW, recovered source bytes)
RF4 1200/1200; RF5 230 slots / 80 valid; RF5_REBOOT 10/10; RF6 90 slots / 40 valid + 50 rejects. All four exact ordered TX slot sets total 1530; matched sets equal RX valid sets total 1330. TX/RX/reject raw trace dictionaries exactly match corresponding CSV rows; final raw summary dictionaries match JSON; per-run JSON equals consolidated, preparation equals summary preparation. Recomputed RTT arithmetic, nearest rank min/p50/p95/max, RX max gap and all loss delays match. RF6 reject sequences 21–70, reason 3, last_valid_ms 4065 constant. Separate original RF3 trace 10/10 (original label retained; SA accepts reboot mode s as equivalent). No physical tests or new evidence fabricated. Archive's terminal losses preserved separately; RF5/RF6 intentional exclusions reported, no denominator manipulation.

## Documentary gaps submitted to SA
1. Original full R3.3 explicit GO text, actual one-use consumed receipt, full TX write log and header/sector verification output not retrieved. Historical Owner GO and execution 4/4/exit 0/consumed 1/1 are reported in prior user-message context; not independently verified or recreated. R2 consumed STOP is SA-recorded; preserve originals. Earlier R1/R2/R3 raw STOP/connection receipts unavailable here; references and status retained. No retroactive authorization.
2. USB-only/no actuator and antenna fitted readiness Owner-reported, actual bench distance UNKNOWN in retrieved source. Do not assume 0.5–1 m. SA must disposition.
3. Original full S04 build transcripts and actual GCC/Core version remain unavailable; previous RF1/RF2 evidence accepted by SA, runtime observed. Backup restoration/readback NOT_RUN, no new request.

Request final SA exact-head review or documentary exception; no hardware rerun. No new task/merge/cleanup before SA disposition and owner approval. RF-IF-001 is experimental only.
