# G3 R1 calibration STOP — 2026-12-02
Build 26505f1257cdd552a0bbcb717e370e480ce7449c. Owner reports physically sweeping both sticks in all directions and circles. Uploaded G3_CALIBRATION_R1_OWNER_GO.zip directly inspected; manifest SHA256 and sizes 7/7 match; TX raw 292 bytes matches all six decoded lines; contiguous receive event offsets cover 292/292 bytes. Both historical write-log hashes independently match original uploaded files 2/2. Prior TX recovery raw prefix not included in this ZIP, so G2 supplemental receipt still pending independent raw reconciliation; local R1 prior guard reported PASS. Original evidence unchanged per local result, not independently rehashed in full.
Actual raw lines:
```
CAL_CENTER ok=1 raw=4095,1909,1923,1898
CAL axis=0 label=LX low=0 center=4095 high=4095 complete=0
CAL axis=1 label=LY low=0 center=1909 high=4095 complete=1
CAL axis=2 label=RX low=0 center=1923 high=4095 complete=1
CAL axis=3 label=RY low=0 center=1898 high=4095 complete=1
CAL_RESULT ok=0
```
All four ADC channels observed full raw range 0..4095; three calibration axes pass; LX positive span zero, below required >=200. Prior LX center 1946. LX center at upper rail explains failure, but timing of physical movement relative to center or intermittent hardware/return issue remains unknown. No measured voltage or physical direction mapping established. TX commands only cal center at t=5.562 and cal finish at t=28.562; 23s collection. RX commands none; no start, no packets, no physical button or link tests. Both handles closed. R1 consumed; no repeated attempt authorized by this checkpoint. No info, flash, reset or source edits. Preserve all STOP evidence.
Propose narrow R2 only with explicit disposition: same continuously powered boards and private receipts, no second G2 observation, reopen only for G3, operator confirms both released before cal center, display center and stop if any axis cannot allow >=200 counts on both sides (use prior observed neutral readings as diagnostic context, not substitute or forced calibration); explicit prompt after clean center before sweep; retain original thresholds. No automatic retry. If valid center and sweep PASS, continue one G3 session with unchanged acceptance; if still anomalous, STOP and refer focused hardware diagnosis. No full G3 PASS or Final Review.