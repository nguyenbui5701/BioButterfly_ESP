# Historical I1-R1 STOP — immutable disposition

Owner-reported exact stopped HEAD 04558e92f84db163ceee30b16bd33db06eab5b00, manifest CONSUMED_STOP (private config match, independent CSPRNG key created, roles empty, hardware_actions=0), pio_version EXIT 0. Filtered diagnostic supplied in chat (not the complete private build_tx.log):
```text
d:/platformio/packages/toolchain-xtensa-esp32/bin/../lib/gcc/xtensa-esp32-elf/8.4.0/../../../../xtensa-esp32-elf/bin/ld.exe: .pio\build\fcl_tx\src\fc_crypto.cpp.o:(.literal._ZN3fcl9tag_equalEPKhS1_+0x0): undefined reference to `mbedtls_ct_memcmp(void const*, void const*, unsigned int)'
D:\Vibecode\biobutterfly\BioButterfly_ESP_TASK004_I1_R1\experiments\flight_virtual_bench/src/fc_crypto.cpp:20: undefined reference to `mbedtls_ct_memcmp(void const*, void const*, unsigned int)'
collect2.exe: error: ld returned 1 exit status
*** [.pio\build\fcl_tx\firmware.elf] Error 1
========================= [FAILED] Took 20.60 seconds =========================
fcl_tx         FAILED    00:00:20.601
==================== 1 failed, 0 succeeded in 00:00:20.601 ====================
EXIT=1
```
RX NOT_RUN, no admitted binary. [SA source-only disposition](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7382652389). Old private log, receipt, ledger, key/config, partial build not accessible here; preserve in place, never delete, overwrite or reopen old receipt. R2 local read-only admission requires old exact HEAD, consumed STOP and original ledger/role marker, diagnostic, partial crypto object, exact receipt-bound private files and original TASK002 pair; checks protected file hashes locally before/after without sharing hashes. Original I0 STOP and R1 test logs/admission remain byte-identical in Git. This is a historical record, not a successful build.
