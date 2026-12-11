# Pichustrap 5.0.0-dev.19 — Mod package provenance and update comparison

- Community ZIP imports now retain declared catalog, publisher, mod ID, version and verified archive SHA-256 provenance.
- Catalog comparison identifies imported/current hashes, newer strict-SemVer versions, same-version hash changes, unknown comparisons and packages not previously imported.
- Added a read-only `COMPARE LIBRARY` action to the community catalog browser.
- Previous package versions remain separate in the local library; no package is replaced, installed, or removed by comparison.
- Trust and game compatibility remain explicitly unverified. HTTPS and SHA-256 do not authenticate publishers or prove package safety.
