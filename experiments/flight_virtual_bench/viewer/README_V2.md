# Virtual Butterfly App V2 (host only)

Uses the exact deployed FCF-V1 VCO1 build ed5fa54cd0ce288271bbfa07cab655c532048e54 and unchanged V1 Stream parser. Keep virtual_butterfly.py, virtual_butterfly_v2.py and pwm_preview.py in one folder. No firmware update or calibration needed. Python 3.10, Tkinter and existing pyserial; no network or new dependencies at runtime.

```powershell
python -B virtual_butterfly_v2.py --port COM3 --out D:\Vibecode\biobutterfly\Butterfly_Logs
```

Select the actual RX COM. Close V1 first so only one reader owns the port. V2 does not transmit serial commands or assert DTR/RTS. Reopens the selected port after disconnect; unknown/stale/wrong-build data never drives animation. Link and ARM mode are RX-reported, not inferred from TX activity. ARM progress is an advisory estimate from observed samples, not a continuous physical gesture measurement or ARM authority. Keep both sticks neutral, release all buttons, hold B1 alone about 2 s, release; RX must report ARMED_IDLE before operating LY/RX. B4 STOP.

Each session has a unique local folder; CSV is flushed periodically and a ZIP with summary.json and observations.csv is generated on normal window close (path printed in terminal). Recording is bounded at 100000 rows, errors/limit visible and viewer continues. No synthetic joystick values for unknown input. CSV samples are coherent fresh host observations, not all RF CONTROL packets or a physical timing/throughput qualification. Events with no sample contain blank telemetry fields. Closing by killing the process may leave only partial CSV. Share the ZIP if desired; no private keys or MACs included.

Focused regression: `python -B test_virtual_butterfly_v2.py`. No prior firmware tests/builds rerun. Servo, PCB, 2S and merge remain held. Windows/physical V2 operation still requires actual observation.

## PWM preview (host-only)

Reference parameters from Design/04: SDS1601 neutral 1520 us, refresh 333 Hz, advertised 800–2200 us. This UI-only model uses an illustrative amplitude up to 200 us and wing-flap frequency 1–4 Hz; mirrored left/right commands and steering attenuation are unvalidated simulation assumptions, not the real mechanical envelope, servo polarity, electrical duty or hardware authorization. The graph depicts one reference carrier period (3003 us) with simulated high time and duty, not measured pulse timing. Only fresh valid ACTIVE effective outputs produce simulated pulses; STOP, disabled and unknown produce no pulse. No PWM GPIO, servo driver, firmware changes or physical output. CSV appends sim_pwm_state, sim_left_us, sim_right_us, sim_flap_hz for observed samples only. These values are host-model results, not RX measurements. Focused new tests: python -B test_pwm_preview.py.

## R1 lifecycle diagnostics (viewer only)
Reason labels distinguish RX STOP from WATCHDOG_TIMEOUT. CSV adds observed lifecycle events (first observation, boot change, session closed/bound/replaced, STOP reason and recovered); event rows do not claim an unobserved RF packet or physical B4 press. The default firmware identity remains the deployed ed5fa54. Only after a separately accepted R1 firmware deployment, use --expected-build followed by its exact deployed 40-character commit. No automatic build acceptance. The viewer remains read-only, with no ARM/reset/calibration command. STOP recovery guidance reflects RX's state; no fabricated joystick values during STOP.
