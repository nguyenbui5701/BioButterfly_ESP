# G2-CR-002 deployment reconciliation — 2026-12-02
AI-SW; immutable build 26505f1257cdd552a0bbcb717e370e480ce7449c; SA review https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7347748160. Owner supplied runtime_stop_evidence.txt (167374 bytes), rx_write.log (1756 bytes), tx_write.log (1686 bytes); all three originals directly read in full. Original hashes computed privately. MAC fields in raw write logs match prior admitted devices; not published. All original logs and local markers retained; no new hardware execution.
## Guard and receipts
guard_pass.json lists exact immutable build, all three manifest SHA256 matching admitted values, RX/TX receipt IDs, status PASS and "hash/size 3/3, image_info 3/3, independent structure, ELF/config, preservation, owner bench". Detailed guard_phase.log and three image_info logs are listed but not included in supplied content; no independent candidate binary rehash or detailed guard-output verification. Original full G1 logs also missing. Retain documentary guard PASS.
RX GP002-CR002-RX-7347748160 consumed_on_launch true at 2026-12-02T21:11:49+0700; TX GP002-CR002-TX-7347748160 consumed_on_launch true at 2026-12-02T21:12:45+0700; both markers carry exact build. Both one-use receipts closed, no remaining write authorization.
## Actual write evidence (selected verbatim sanitized lines)
RX esptool 4.5.1 COM3 ESP32-C3 rev v0.4:
```
Flash will be erased from 0x00000000 to 0x00003fff...
Flash will be erased from 0x00010000 to 0x000c7fff...
Wrote 12464 bytes (9064 compressed) at 0x00000000 in 0.1 seconds (effective 900.8 kbit/s)...
Hash of data verified.
Wrote 750336 bytes (439520 compressed) at 0x00010000 in 2.5 seconds (effective 2379.4 kbit/s)...
Hash of data verified.
EXIT=0
```
TX esptool 4.8.1 COM5 ESP32-D0WD-V3 rev v3.1:
```
Flash will be erased from 0x00010000 to 0x000cdfff...
Wrote 777856 bytes (488574 compressed) at 0x00010000 in 85.9 seconds (effective 72.5 kbit/s)...
Hash of data verified.
EXIT=0
```
Reported erase ranges, image byte counts, image verification counts, tool versions, ports and exit codes match approved manifest and write-pass markers 3/3 images, 2/2 commands. No out-of-scope erase reported; not independent flash readback or proof of byte preservation outside reported ranges.
## RX runtime exact transcript (from combined export)
```
ROLE=RX GP_INPUT_V1 ready=1 build=26505f1257cdd552a0bbcb717e370e480ce7449c sdk=v4.4.7-dirty channel_ok=1 encrypted=1 axes=4 buttons=6
AXIS index=0 label=LX
AXIS index=1 label=LY
AXIS index=2 label=RX
AXIS index=3 label=RY
BUTTON bit=0 label=B1
BUTTON bit=1 label=B2
BUTTON bit=2 label=B3
BUTTON bit=3 label=B4
BUTTON bit=4 label=LSW
BUTTON bit=5 label=RSW
```
Matches rx_runtime_pass.json. Physical inputs/packet exchange not tested by this transcript.
## TX runtime STOP
Local STOP.json: phase tx-runtime, reason "tx exact runtime banner absent or fault observed". TX runtime file listed 80763 bytes. Combined PowerShell export analyzed in entirety: 5040 identical corrupt lines (control bytes and mojibake), one corrupted banner suffix:
```
ROLE=1ROLE=TXROLE=d=2650480ce7449c sdk=v4.4.7-dirty channel_ok=1 encrypted=1 axes=4 buttons=6
```
Exact required banner count 0; joining available chunks cannot recover missing bytes. Repeated corruption is not explained solely by line fragmentation. Original runner logged replacement-decoded text rather than raw UART; PowerShell export further transformed encoding, so original byte sequence cannot be reconstructed. No root cause proven; do not infer absence of faults or reset from corrupt log. Do not reinterpret suffix as PASS.
## Disposition
G2 both writes PASS documentary, RX runtime PASS, TX runtime STOP. G3 blocked. Prior focused SA request #7348302842 remains open; now offline reconciliation complete, request decision on one bounded non-writing TX application serial observation at COM5/115200 8N1 with no DTR/RTS reset, exclusive port, raw capture, one info LF, contiguous line validation; preserve original STOP/receipts. No flash read/write, retry, reset, rebuild, restore or G3 until authorized. Full detailed guard and image_info logs if needed can be retrieved offline only; no rerun. No source changes.