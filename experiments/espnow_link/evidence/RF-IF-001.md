# RF-IF-001 — Experimental ESP-NOW bench handoff
**Status:** PHYSICAL_LINK_PASS (SA Section 16) / FINAL_EVIDENCE_SUBMITTED_WITH_DOCUMENTARY_GAPS / SA_FINAL_REVIEW_REQUIRED.
**Not** a production pilot interface or flight safety approval. Task remains open; no merge or new implementation.
- Task: TASK-001, AI-SW; approved design 5f133d4e63fd2aa14085600e6742a847f151ea4e; ADR-019 0cac45ae57ab9534911f239d3a526e7497de9681.
- Actual tested runtime/source: 1076bfbc9fb20f05560339d9010205ac4b130207; evidence-only import d33f069281d4cb0d55550294e0656693e9800e98; latest main 3f7d272bf048307fe454d0d26fffb9a50830539f. [SA physical review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7314326837).
- TX ESP32-D0WD-V3 rev v3.1 WROOM-32, 4 MiB 3.3V, profile esp32dev, observed COM5; RX Seeed XIAO ESP32-C3 rev v0.4 embedded XMC 4 MiB, profile seeed_xiao_esp32c3, observed COM3. Ports are observations, not universal assignments.
- Arduino 2.0.17 / ESP-IDF v4.4.7-dirty observed on both roles, Espressif32 6.9.0. RX and TX firmware hashes retained in status.json. Role banners, RADIO_READY, peer_configured=1, channel_ok=1 and encrypted=1 in all four captured runs.
- Wi-Fi STA, channel 6, encrypted unicast via private PMK/LMK, no router or AP; fixed 16-byte LINK_TEST_V1 synthetic DATA/ACK; 50 ms period, no retries; application ACK distinct from MAC success; new explicit run ID after reset of both roles. Diagnostic watchdog 450 ms. No joystick readings, ARM/STOP, servo, ADC/PWM, PCB, battery or flight command protocol.

## Measured evidence
| Gate | Result | Conditions / limits |
|---|---|---|
| RF0 | SA accepted hardware/preflash/runtime identity, backup exception | Owner USB-only/no actuators, antenna fitted reported; actual RF distance UNKNOWN; original R3.3 receipt/log outstanding. |
| RF1 | PASS on Owner Windows, test_contract, 5.62 s | Prior evidence; no rerun. |
| RF2 | Both target builds PASS, runtime exact SHA/roles match | Prior hash evidence; no rebuild/readback. |
| RF3 | RF5_REBOOT F39BFFE5, 10/10; p95 13 ms; original RF3 F7506A11 also 10/10, p95 7 ms | SA functional equivalent admitted; no rerun; actual distance not documented. |
| RF4 | 1200/1200 scheduled ACK and RX, 0% loss; RTT 3/5/9/40 ms min/p50/p95/max, max RX gap 77 ms | Nominal 60 s + bounded 500 ms drain; no in-run LINK_LOST; one terminal loss after seq1200, 450 ms. |
| RF5 | 230 scheduled, 150 intentional skips; 80/80 attempted ACK; 450/450/450 ms loss detection | Last valid seq20/90/160, fresh seq71/141/211; terminal loss separately recorded; 50-slot nominal 2.5 s pauses. |
| RF6 | 50/50 wrong-version rejected seq21-70, zero invalid ACK, 40/40 valid ACK | Reject reason 3 and last_valid_ms=4065 unchanged; fresh seq71; channel mismatch NOT_RUN, wrong peer/run/duplicate HOST_ONLY. |

Offline raw TX_SLOT/RX_DATA/RX_REJECT vs CSV, final summary vs JSON, ordered coverage 1530/1530, matched sets 1330/1330, RTT arithmetic/nearest-rank p50/p95, max gaps, transitions and RF6 rejection fields independently reconciled by AI-SW from the recovered ZIP; SA previously reconciled same ZIP. No hardware rerun. The separate original RF3 capture has 10/10 and retains its original PENDING_TRACE_REVIEW label; not used to override SA functional equivalent ruling.

## Reproducibility and boundaries
Archive manifest records SHA256 3e140968d5714406b006adfa9cf79be80765006e18a1605bf1f58ced9eba1855; all 30 source entries CRC-clean and Git blob identity 30/30. See physical_20261201/, deployment/, status.json, README.md. RF5/RF6 intentional silence/negative sends are not spontaneous RF packet loss. Local timestamps only, no cross-clock one-way latency. Actual antenna fitted/USB-only readiness reported; actual distance 0.5–1m requirement not independently documented and is submitted to SA disposition, not asserted. No independent flash readback, restore, actual range/interference test or flight certification. Preserve R2 consumed STOP and all historical authorization limits. R3.3 original receipts/write log unavailable at this submission; historical reports and prior SA records preserved, no reconstructed raw evidence.

## Next receiver
SA final exact-head review and disposition of documentary gaps; Owner merge only after acceptance. TASK-002 candidate scope is actual joystick/button readings with verified GPIO/ADC1 mapping, calibration and encrypted TX->C3 serial display only, subject to separate scoped approval; no actuator/power changes. RF-IF-001 cannot be used to authorize new hardware writes or flight.
