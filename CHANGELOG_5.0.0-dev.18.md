# Pichustrap 5.0.0-dev.18 — Phase 6: Community source registry

- Added a local registry for up to 50 community catalogs.
- Catalogs are validated before being saved; the registry stores metadata snapshots only.
- Re-importing the same publisher/catalog name updates that source rather than duplicating it.
- Added a GUI manager to browse and remove saved sources.
- Removing a source never removes imported mod packages.
- Registry writes are atomic, private to the current user (0600), size-bounded and reject symlink registry files.
- Persisted catalogs are revalidated when read. Publisher identity, package safety and compatibility remain unverified.
- No background catalog fetching or automatic updates are performed.
