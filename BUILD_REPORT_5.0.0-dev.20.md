# Build report — Pichustrap 5.0.0-dev.20

## Changes

- Hardened the Mod Manager inter-instance lock in `s4mi_fflags/services/mod_manager.py`.
- Lock files must be regular, owned by the current user, have exactly one hard link, and have no group/world permission bits (private mode 0600).
- Added three regression tests in `tests/test_mod_manager.py`.

## Automated validation

- `python -m unittest discover -s tests -q`: 258 tests passed.
- `python -m compileall -q .`: passed.
- CLI `python -m s4mi_fflags.cli --help`: passed.
- Imports of package and Mod Manager/community services: passed.
- Safety scan for `shell=True`, `os.system`, `pkill`, `killall`: no matches.
- Xvfb GUI launch smoke: process remained active for the 12-second observation window; stopped by timeout (not a complete interactive GUI test).

## Not tested / limitations

- No live Sober or Roblox installation/session test.
- No AppImage produced or tested.
- The lock coordinates Pichustrap processes only, not arbitrary same-user processes.
- Interrupted installation recovery is still outstanding; this version does not claim to implement it.
