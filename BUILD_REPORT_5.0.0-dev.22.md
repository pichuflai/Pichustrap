# Build report — Pichustrap 5.0.0-dev.22

## Scope
Backup Manager integrity validation and safer restore preflight.

## Changes
- `s4mi_fflags/core.py`: `verify_backup()` validates managed backup location, rejects symlinks/hardlinks/non-regular files, enforces a 16 MiB limit, validates JSON and `fflags`, and reports SHA-256.
- `restore_backup()` calls validation before creating a safety backup or writing the active config.
- `s4mi_fflags/gui.py`: lists only backups that pass validation; restore confirmation displays the verified digest.
- `tests/test_backup_integrity.py`: four new tests.

## Validation
- Unit tests: 266 passed.
- `compileall`: passed.
- CLI help: passed.
- GUI import: passed.
- Xvfb GUI startup and clean shutdown: passed.
- Safety scan for `shell=True`, `os.system`, `pkill`, `killall`: no matches.
- ZIP integrity: to be verified on final archive.

## Limitations
- SHA-256 is calculated at validation time; it is not a signature and does not authenticate who created the backup.
- No physical power-loss test or real Sober/Roblox restore test was performed.
- AppImage was not built or tested.
