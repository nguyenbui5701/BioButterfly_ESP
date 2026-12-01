# G1 Owner build and evidence-collection STOP — TASK-002
Owner-supplied summary and console excerpts, not independent reruns or complete original transcripts. Build SHA 26505f1257cdd552a0bbcb717e370e480ce7449c.
```
BUILD_SHA=26505f1257cdd552a0bbcb717e370e480ce7449c
G0=SA_APPROVED_WITH_DOCUMENTARY_EXCEPTION; OWNER_LOCAL_BENCH_CONFIRMED=YES
PRIVATE_CONFIG_MATCH=YES; NO_REPROVISION=YES
NO_UPLOAD=YES; TASK001_REBUILD=NO; PORTABLE_MOCK_RERUN=NO
STEP=pio_version EXIT=0
STEP=gcc_version EXIT=0
STEP=native EXIT=0
STEP=gp_tx EXIT=0
STEP=gp_rx EXIT=0
STEP=packages_native EXIT=1
```
Package output: Resolving native dependencies... Platform native @ 1.2.1 (required: native @ 1.2.1). Traceback from platformio/package/commands/list.py print_dependency_tree -> click.echo -> file.write(out) -> encodings/cp1252.py encode: UnicodeEncodeError: 'charmap' codec can't encode characters in position 0-2: character maps to <undefined>. This is evidence-output encoding failure, not a compiler failure. Preserve original STOP logs. No package version upgrade or build/test retry. Set PYTHONUTF8=1 and PYTHONIOENCODING=utf-8 for collection-only subprocesses; Windows recovery not yet executed.

| Role | Image | Bytes | Owner-reported SHA256 |
|---|---|---:|---|
| TX | firmware.bin | 777856 | 0B8CF4E177A4B5CBA274F573BCC85FE5B7A87BE27EDB632E87979D6B08C1FFFD |
| TX | partitions.bin | 3072 | 148B959CBFF1C38AA8E1D5C0BA9D612C54997B945E56A63F41223EEF650653A1 |
| TX | bootloader.bin | 17536 | 3D234A7471F67B013686DABD4DEE7C1FA915C9928463616A94BC9297ACF1ABF8 |
| RX | firmware.bin | 750336 | 9CA1F1B0ED8EF7588C90EC39AF612AAAC3434E5E8F90ADFDDDF2FDE7D21A9CF8 |
| RX | partitions.bin | 3072 | 148B959CBFF1C38AA8E1D5C0BA9D612C54997B945E56A63F41223EEF650653A1 |
| RX | bootloader.bin | 12464 | 551199F81B3CC7D8DEE7F7EC71679C499780A94AED306C39FDA6351587918F01 |
TX generated partitions and bootloader hashes match historical TASK-001 approved four-image manifest. RX generated partitions hash same as TX; this does not prove installed layout or boot/OTA selection. Actual old local artifacts and decoded tables pending; minimal installed read-only evidence may be required for both roles. At candidate app offset 0x10000, sector-aligned ranges TX [0x10000,0xCE000), RX [0x10000,0xC8000), assuming verified app capacity and selected boot slot. No write permission, no commands executed on hardware. Full Unity/build/package logs pending. No private config/keys/backup bytes/digest committed.
