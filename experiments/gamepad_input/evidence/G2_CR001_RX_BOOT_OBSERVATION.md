# G2-CR-001 RX boot observation — 2026-12-02
Actual SA decision https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7346869808; Task Section 10. Immutable new build 26505f1257cdd552a0bbcb717e370e480ce7449c.
Owner supplied application serial excerpt:
```text
4.4.7-dirty build=1076bfbc9fb20f05560339d9010205ac4b130207
ROLE=RX LINK_TEST_V1 ready=1; start XXXXXXXX s|b|p|n; end; dump
COMMAND_REJECT one run per boot
ROLE=RX LINK_TEST_V1 build=1076bfbc9fb20f05560339d9010205ac4b130207 sdk=v4.4.7-dirty channel_ok=1 encrypted=1
```
Old application readiness and SDK/channel/encryption observed. COMMAND_REJECT is the legacy session guard, not a bootloader error. No actual fresh reset proven by excerpt, no bootloader version/header/security config or loaded app offset in log. Prior bootloader digest mismatch unresolved. No claim of new firmware runtime PASS. No RF test rerun.
Both OTA metadata selections and actual app capacity already checked. RX actual table first data partition at 0x9000, app at 0x10000; bounded bootloader region [0x0,0x8000) does not overlap partition table, NVS or app. Section 10 specifically permits one bounded read if normal boot observation insufficient; use it now for offline image header/segment/checksum/version inspection, no repeated verify. Owner execution only, no direct hardware access by AI. Fresh manual ROM reset, unchanged RX identity, USB-only antenna fitted, COM3, pinned esptool4.5.1 115200, no_reset/no_reset. New local file, no overwrite, stop on failure, no retry. No other hardware reads admitted after this. Prior partition and OTA attempts each consumed 1/1. Proposed bootloader read 0/1 consumed. No flash writes authorized or consumed. Full G1 original logs still unavailable, no rerun. Consolidated G2 review after offline evidence, or narrowly scoped migration CR if still incompatible/ambiguous.
