# TASK-003 — Flight Command & Safety Kernel (host only)

AI-SW implementation of approved Design/22 (98f8840fc41dee1d3e430c635d41bbb326bbc742), Owner approval b63cfdfbdb171278f34476f41c062929e82916b0, base 15923db00d69ff82ecdcfd698053eb7e9a1ef719. This experiment consumes the frozen TASK-002 GP_INPUT_V1 decoder directly as a read-only fixture. It does not build either ESP32 target, change radio/protocol, connect hardware or expose real actuator output.

## One host command
From the repository root, with Python 3 and matching GCC/gcov available (GCC 14.2 tested):
```powershell
python experiments/flight_command_safety/test/run_host.py
```
The runner uses g++ on PATH (or existing D:\msys64\ucrt64\bin\g++.exe on Windows if needed), checks exact frozen codec Git blob bytes, compiles the new pure C++11 kernel/tests and the read-only decoder for the host, runs C0-C2 once, and records C3 coverage and command exit codes in a new evidence/local/host_* folder. Use an LF-preserving checkout of the pinned upstream files; stop if bytes do not match. GCC/gcov must match. Linux enables ASan/UBSan; Windows keeps warnings/coverage but was not executed here. No dependencies are installed. A failed command stops the runner, retains its log and never retries. Do not use PlatformIO target build or any hardware tool for this task.

## Contract
FC_CMD_V1 is an internal typed command, not a new packet format. throttle=max(0,-LY), steer=-RX; B1 ARM, B4 STOP; LX/RY reserved; B2/B3/LSW/RSW inhibit ARM. All four axes and complete six-bit bitmap retained in validation context. All-zero neutral 500ms, B1 hold1000ms and neutral release, sample gap<=100ms, local watchdog450ms. STOP pre-scan discards the batch; duplicate/reverse STOP still latches without refreshing accepted sequence/time. A trusted host harness explicitly supplies epoch, session, bound peer, local receive ticks and generation. Mock health defaults false; FC_STATE_V1 effective outputs are zero unless healthy ACTIVE. No auto-arm or automatic motion after recovery.

## Evidence and limits
- [FC-IF-001](evidence/FC-IF-001.md): interface, transitions, traceability, limitations and review request.
- [Actual host log](evidence/host.log), [invocation and exit](evidence/invocation.txt), [source identities](evidence/source_identity.json), [coverage](evidence/coverage.json), [development compile preflight diagnostic](evidence/development_compile.log).
- C0-C3 host evidence PASS, 12,000 seeded scenario injections, 128,149 C2 state observations, 747,141 total assertions. Kernel line coverage 91/91, branch edges taken255/312 (81.73%, not full branch coverage). No target/production/flight acceptance. SA review pending; Owner merge only.
