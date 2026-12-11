# Build report — Pichustrap 5.0.0-dev.23

## Scope
Tkinter worker lifecycle and safe application shutdown.

## Changes
- `s4mi_fflags/gui.py`: tracks launcher, doctor, network, benchmark, refresh, Game Center and Update Center busy states as shutdown blockers. Initializes previously lazy flags at startup.
- `tests/test_ui_contract.py`: verifies shutdown checks the worker lifecycle flags.

## Validation
Pending execution in this build report; see final delivery summary for exact results.

## Limitations
- Workers are not force-cancelled; the GUI asks the user to wait.
- This does not guarantee recovery from power loss or OS termination.
- No real Sober/Roblox test or AppImage build is implied.
