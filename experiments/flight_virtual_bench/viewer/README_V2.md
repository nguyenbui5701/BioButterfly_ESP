# Virtual Butterfly App V2 (host only)

Uses the exact deployed FCF-V1 VCO1 build ed5fa54cd0ce288271bbfa07cab655c532048e54 and unchanged V1 Stream parser. Keep both .py viewer files in one folder. No firmware update or calibration needed. Python 3.10, Tkinter and existing pyserial; no network or new dependencies at runtime.

```powershell
python -B virtual_butterfly_v2.py --port COM3 --out D:\Vibecode\biobutterfly\Butterfly_Logs
```

Select the actual RX COM. Close V1 first so only one reader owns the port. V2 does not transmit serial commands or assert DTR/RTS. Reopens the selected port after disconnect; unknown/stale/wrong-build data never drives animation. Link and ARM mode are RX-reported, not inferred from TX activity. ARM progress is an advisory estimate from observed samples, not a continuous physical gesture measurement or ARM authority. Keep both sticks neutral, release all buttons, hold B1 alone about 2 s, release; RX must report ARMED_IDLE before operating LY/RX. B4 STOP.

Each session has a unique local folder; CSV is flushed periodically and a ZIP with summary.json and observations.csv is generated on normal window close (path printed in terminal). Recording is bounded at 100000 rows, errors/limit visible and viewer continues. No synthetic joystick values for unknown input. CSV samples are coherent fresh host observations, not all RF CONTROL packets or a physical timing/throughput qualification. Events with no sample contain blank telemetry fields. Closing by killing the process may leave only partial CSV. Share the ZIP if desired; no private keys or MACs included.

Focused regression: `python -B test_virtual_butterfly_v2.py`. No prior firmware tests/builds rerun. Servo, PCB, 2S and merge remain held. Windows/physical V2 operation still requires actual observation.
