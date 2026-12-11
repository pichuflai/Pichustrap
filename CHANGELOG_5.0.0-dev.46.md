# PICHUSTRAP 5.0.0-dev.46 — Profile Intelligence GUI

- Integrated the existing `analyze_profile_intelligence` service into the Performance/Profile System interface.
- Added a read-only Profile Intelligence window for the currently selected profile.
- Displays static findings, severity, affected settings/flags, recommendations, visual trade-offs, and unverified local flags.
- Explicitly discloses that FPS are not measured, hardware is not probed, and no profile/configuration is modified.
- Added a UI contract test for the integration and read-only boundary.
- Corrected the package `__version__` metadata from dev.44 to dev.46 and advanced `pyproject.toml` to dev.46.

No MAX FPS tuning rules, Fast Flags, Sober settings, or profile contents were changed.
