# G2 installed-layout preflight — 2026-12-02
ROLE AI-SW. Owner console excerpts, MAC redacted. Exact new build SHA 26505f1257cdd552a0bbcb717e370e480ce7449c; no rebuild or deployment. Prior G1 exit-zero and generated support-file equality retained; full original G1 logs pending. Main 5c36727fbb42ea20745628df418134b43ff138ed, reviewed G0 admission unchanged.
## Observed TX
Command (from experiment directory):
```powershell
python -m esptool --chip esp32 --port COM5 --baud 57600 --before no_reset --after no_reset verify_flash --flash_mode dio --flash_freq 40m --flash_size 4MB 0x1000 .pio/build/gp_tx/bootloader.bin 0x8000 .pio/build/gp_tx/partitions.bin
```
Selected owner output:
```text
esptool.py v4.8.1
Serial port COM5
Chip is ESP32-D0WD-V3 (revision v3.1)
Crystal is 40MHz
Uploading stub...
Running stub...
Stub running...
Configuring flash size...
SHA digest in image updated
Verifying 0x4480 (17536) bytes @ 0x00001000 in flash against .pio/build/gp_tx/bootloader.bin...
-- verify OK (digest matched)
Verifying 0xc00 (3072) bytes @ 0x00008000 in flash against .pio/build/gp_tx/partitions.bin...
-- verify OK (digest matched)
Staying in bootloader.
```
TX verify 2/2 with explicit flash-header parameters; do not infer unmodified raw bootloader byte equality. TX partition digest match supports actual app0 capacity 1280KiB at 0x10000. Selected boot slot still pending.
```powershell
python -m esptool --chip esp32 --port COM5 --baud 57600 --before no_reset --after no_reset read_flash 0xE000 0x2000 local/tx_otadata.bin
```
Owner console: esptool.py v4.8.1, COM5, ESP32-D0WD-V3 v3.1, stub running; Read 8192 bytes at 0x0000e000 in 1.5 seconds (45.0 kbit/s)...; Staying in bootloader. OTA file not supplied or decoded, no boot-slot assertion.
## Observed RX STOP
```powershell
$esp = "D:\PlatformIO\packages\tool-esptoolpy\esptool.py"
python $esp --chip esp32c3 --port COM3 --baud 115200 --before no_reset --after no_reset verify_flash 0x0 .pio/build/gp_rx/bootloader.bin 0x8000 .pio/build/gp_rx/partitions.bin
```
Selected owner output:
```text
esptool.py v4.5.1
Serial port COM3
Chip is ESP32-C3 (revision v0.4)
Features: WiFi, BLE
Crystal is 40MHz
Uploading stub...
Running stub...
Stub running...
Configuring flash size...
Verifying 0x30b0 (12464) bytes @ 0x00000000 in flash against .pio/build/gp_rx/bootloader.bin...
-- verify FAILED (digest mismatch)
Verifying 0xc00 (3072) bytes @ 0x00008000 in flash against .pio/build/gp_rx/partitions.bin...
-- verify FAILED (digest mismatch)

A fatal error occurred: Verify failed.
```
Numeric process exits not provided; digest results explicitly reported. RX read of OTA data NOT_RUN. No write_flash/erase command observed, no authorization consumed, no independent flash-unchanged proof. Stub RAM upload is not a persistent firmware write. Do not repeat verification, rebuild or flash.
## G2-CR-001 — proposed focused read-only disposition (NOT authorization)
RX mismatch does not establish corruption or incompatible app layout; old/new generated files matched, but TASK-001 RX was app-only. Actual bootloader may differ in image header/configuration; header parameters were not supplied to RX verify. That cannot by itself explain a separate partition digest mismatch. Root cause UNCONFIRMED. Request SA focused approval for single read_flash of RX 0x8000 length 0x1000 to new private file, decode actual table with existing pinned gen_esp32part.py, verify checksum/entries and actual app/OTA partition bounds. Only if valid and needed, read actual table-declared OTA metadata (not assumed 0xE000) and sufficient boot-chain evidence (e.g. bounded bootloader inspection/boot logs already available); no reads of NVS or application payloads, no full dump. If actual layout incompatible or evidence insufficient, submit scoped RX deployment CR; no implicit four-image migration. TX only analyze already-read 8192-byte OTA file, no additional TX hardware check unless SA requires. Confirm existing G1 logs separately; no test reruns. New dual-device write GO remains mandatory. Candidate TX range [0x10000,0xCE000) conditional on slot; RX [0x10000,0xC8000) not admitted. Preserve old firmware and original logs privately; no MAC, config, keys, backups or raw binary committed.
