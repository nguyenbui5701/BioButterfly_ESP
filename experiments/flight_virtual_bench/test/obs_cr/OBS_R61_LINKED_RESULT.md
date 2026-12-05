# OBS-R6.1 actual linked native evidence and scope disposition
Parent 69e90dd096aa7e556d881d1117222414a91d15ad. Existing Task §§12–13 on main and SA #7410643702: source/host GO; no new intermediate checkpoint; D01–D11 actual evidence before recommending OBS3. No target or frozen source edits in this delta.
Network git ls-remote failed DNS (exit128: Could not resolve host: github.com). Exact API snapshot transferred to local isolated files; all 12 actual compile dependency Git blobs verified before execution (5 cpp, 7 headers). Host Linux GCC14.2.0 and OpenSSL3.5.5. Actual Inbox, codec/open/seal/HMAC, Rx/Tx, frozen Supervisor linked, no substituted logic, public deterministic test key only. Clock simulated, not ESP32 latency.
Initial syntax-only and linked fixture execution exit0 (6076 assertions); expanded fixture adds actual observer/boot/pre-READY/end/window and suppression after authentication before kernel admission, final compile and run exit0 (8213 assertions, not 8213 separate tests). No production code changes or old suite reruns. Initial and final log files retained; only final fixture committed.
Initial fixture blob b37f65bc31227e3dbffcccd4a36cdb386cc90911; SHA256 2f29e5a4e8b9d8a7009af5dc982da87996a18eedcb68ac4cbb19cb7f51d3c0f0.
Final fixture blob c74c173e76f70e90ad6ed07dbc256b36b40662ab; SHA256 fbb3dab22b10aee8b487bce27741aeb88a8e1bcf6dbba60253f4ad3fdb1c6c45.
Initial log SHA256 a4bb392d531cd67054dd1fcdde348e9044bc970cfeaaa5550a7b0c91651f8141; final log SHA256 a80de0238cf9070f972b039c9187fe40d85696ebfe29f77c4e51bad2414f83a3.
Exact source dependency identities:
206d5dd397bc5ce9c1ea313f22227520c995613a experiments/flight_virtual_bench/include/fc_session.h
d23e2d9297a38a9e439d5b3bfba5707ff66841db experiments/flight_virtual_bench/include/obs_auth.h
1499cbd8c3bf9805e4781160a85787a4e99f91e6 experiments/flight_virtual_bench/include/obs_ingress.h
d36f1fc5e8ae43929a70afccca59f420569b5c9e experiments/flight_virtual_bench/include/obs_service.h
def6794c76d8c20c5950b10a34b75198e22d6c8e experiments/flight_virtual_bench/include/fc_link.h
779827a4aff763f91020779412c61940c29eae78 experiments/flight_virtual_bench/src/fc_session.cpp
f1b4a28c0ceca3d9e02b374f01d5f8ed84067a4b experiments/flight_virtual_bench/src/fc_link.cpp
807deb14b6cdd40c75ee23003c6ac7e7f9fc74dd experiments/flight_virtual_bench/src/fc_crypto.cpp
5790b6d8ac7d491854e6dde23ba9ff3189390db1 experiments/gamepad_input/include/gp_protocol.h
722400d7c10c090066aa4107857bd64334ec20c8 experiments/gamepad_input/src/gp_protocol.cpp
a2631d2bf22db4d39238dbc90cd8b9290156fc42 experiments/flight_command_safety/include/fc_safety.h
bc6100fc5269e0bd35c71832e772ac9367c4d551 experiments/flight_command_safety/src/fc_safety.cpp
D01: both roles actual open_failed (tag, key, peer, length) and independent ledger after every drain; per-kind decisions reconciled.
D02: ordinary-before-STOP suppression, tail unexamined, wrong pair/session STOP rejection, old gen/seq current STOP accepted without advancing last_seq.
D03: nonce collision across reboot fixtures with same session, epoch/gen/duplicate/reverse and preadmission window; STATE lower generation rejected. Earlier parity remains evidence at identical fc_session.cpp and frozen core; Inbox changed and is exercised here.
D04: closed RX one authenticated frame per drained batch, no response; TX closed STATE reject; pre-ready wrong pair reject without provision. Not a claim of actual RF exposure.
D05: actual boot/session0/gen0; observer matches actual kernel state, zero outside ACTIVE, pre-ready/ready/end; target local snapshot/log path not executed.
D06: terminal safe zero before auth and after auth before batch, exact suppressed/unexamined partitions, end denied; prior exact boundary and per-call suite retained; synthetic clock.
D07: queue overflow actual drop and full batch unexamined, safe FAULT_LATCHED; prior sustained component logger evidence retained. Target wrapper not compiled/executed; worst-case UART/SDK timing still unverified.
D08–D11: R5/R6 actual 66/66 Python host evidence retained (same source). Full phase campaign synthetic, no hardware proof. Remaining consolidated readiness: exact production build guard, full gate review against normative matrix including real transport identity/timeout model, target wrapper feasibility and logger priority. Do not claim all D01–D11 PASS or recommend build until gaps closed. No new scope. Build/COM/reset/flash/merge/keys/servo/PCB/2S remain HELD.
Reproduction from isolated exact checkout (native host only, no PIO or device): g++ -std=c++11 -Wall -Wextra -Werror -pedantic -O0 -g -DFCL_HOST -Iexperiments/flight_virtual_bench/include -Iexperiments/gamepad_input/include -Iexperiments/flight_command_safety/include experiments/flight_virtual_bench/src/fc_session.cpp experiments/flight_virtual_bench/src/fc_link.cpp experiments/flight_virtual_bench/src/fc_crypto.cpp experiments/gamepad_input/src/gp_protocol.cpp experiments/flight_command_safety/src/fc_safety.cpp experiments/flight_virtual_bench/test/obs_cr/test_obs_r61.cpp -lcrypto -pthread -o <isolated-output>/linked_native ; then execute once if compile succeeds. No request for Owner execution; actual local linked run completed.
