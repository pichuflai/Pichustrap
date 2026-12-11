# Build report — PICHUSTRAP 5.0.0-dev.34

## Feature
Low-Impact Diagnostics: manual two-second CPU/RAM snapshot, optional GPU/thermal sensor polling disabled in the GUI workflow, explicit non-continuous sampling metadata, and a warning to close Roblox/Sober before measurement.

## Validation
Validation results are recorded after the complete test and packaging pass.

## Limitations
- The diagnostic snapshot is system-wide and is not a per-game benchmark.
- No FPS is captured and no game bottleneck is inferred.
- GPU and thermal values are deliberately omitted in low-impact GUI mode.
- No real Roblox/Sober gameplay test was performed.
- No AppImage was built in this milestone.

- `python -m unittest discover -s tests -q`: **343 tests passed**.
- `python -m compileall -q .`: passed.
- CLI help: passed.
- Package and runtime telemetry imports: passed.
- Two-second low-impact telemetry smoke sample: passed; one CPU delta sample, RAM snapshot available, optional GPU/thermal sensors not queried.
- GUI instantiate/update/destroy under Xvfb: passed.
- Safety scan for `shell=True`, `os.system`, `pkill`, and `killall` in Python sources: no matches.
