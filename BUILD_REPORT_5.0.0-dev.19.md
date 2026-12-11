# Build report — Pichustrap 5.0.0-dev.19

## Implemented
- Community package provenance stored with imported package manifests: declared catalog, publisher, mod ID, version and the archive SHA-256 verified at import time.
- Read-only comparison between a validated catalog snapshot and packages in the local library.
- Strict SemVer ordering only; unknown/opaque versions are not guessed.
- Same-version hash changes are flagged for review.
- Previous imported ZIPs remain separate; comparison never installs, replaces or removes packages.

## Automated validation
- `python -m unittest discover -s tests -q`: 255 tests passed.
- `python -m compileall -q .`: passed.
- `python -m s4mi_fflags.cli --help`: passed.
- Safety scan for `shell=True`, `os.system`, `pkill`, `killall`: no matches.

## Not tested / limitations
- No real Sober/Roblox installation or live game test was performed.
- No desktop GUI smoke test is claimed unless an X display test is recorded separately.
- Community publisher identity and mod compatibility remain unverified.
- No automatic update installation or rollback operation was added; old package archives are preserved in the library.
- AppImage was not generated or tested in this build.
