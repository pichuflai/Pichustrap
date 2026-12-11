# Build report — PICHUSTRAP 5.0.0-dev.29

## Delivered
- Optimization History 2.0 service and GUI entry point from Performance and Backup Manager workflow.
- Records successful profile applications from Quick Switch, LOW-END AUTO, and 2 GB RAM MODE only after `apply_profile()` returns successfully.
- Stores bounded before/after FFlags and selected PICHUSTRAP graphics settings, timestamps, profile identity, app version, SHA-256 fingerprints, and managed backup filename only. Raw config paths and unrelated config data are not stored.
- Local JSON history: maximum 100 events, 2 MiB file limit, schema validation, atomic replacement, 0600 file / 0700 state directory, owner/regular-file/hardlink/symlink checks, and an inter-process lock.
- Imported MangoHud CSV A/B verdicts are persisted as measured evidence and linked to matching profile events where names/IDs match. Regression counts only include explicit `worse_in_measured_metrics` verdicts.
- JSON/CSV export and rollback UI. Rollback refuses events without a managed backup, re-verifies backup integrity, checks Sober is stopped, asks for confirmation, and uses the existing `restore_backup()` safety path.

## Validation performed
- `python -m unittest discover -s tests -q`: **310 tests passed**.
- `python -m compileall -q .`: passed.
- CLI `--help`: passed.
- GUI import and Xvfb instantiate/update/destroy smoke test: passed.
- Version consistency (`__version__`, updater `CURRENT_VERSION`, package metadata): passed at `5.0.0-dev.29`.
- Safety scan for `shell=True`, `os.system`, `pkill`, `killall` in Python source/tests: no matches.
- ZIP integrity: checked separately after archive creation.

## Not tested / limitations
- No real Sober/Roblox gameplay or device test was performed.
- No FPS improvement is claimed; the history stores actual configuration changes and only treats imported CSV comparison results as measured evidence.
- No AppImage was built in this development step.
