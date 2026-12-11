# PICHUSTRAP 5.0.0-dev.47 — Version display consistency

- Fixed the sidebar's hard-coded `5.0.0-dev.39` label, which became stale as the package advanced.
- The GUI now reads the displayed version from `s4mi_fflags.__version__`, keeping UI metadata aligned with the release package.
- Advanced package and project metadata to `5.0.0-dev.47`.
- Added a UI contract test to prevent the stale literal from returning.

No Roblox settings, Fast Flags, Sober permissions, profiles, or user configuration are changed.
