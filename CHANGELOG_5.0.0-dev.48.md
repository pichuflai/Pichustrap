# PICHUSTRAP 5.0.0-dev.48 — Adaptive Engine Report Validation

- Added strict structural and type validation in `s4mi_fflags/services/adaptive_engine.py` when inspecting imported performance reports.
- Verified that `groups` is a `list`, ignored non-dictionary group entries, validated `context` as a dictionary with all four required fields (`game`, `scene`, `resolution`, `display_hz`), and preserved exact context matching.
- Verified that `profiles` is a `list`, ignored malformed profile rows, validated `profile`, `sessions`, `confidence`, and `metrics` types (rejecting booleans, non-finite numbers, negative values, and non-dictionary entries).
- Ensured imported performance reports never mutate original input data and never alter hardware-based profile recommendations.
- Added 9 dedicated unit tests in `tests/test_adaptive_engine.py` covering malformed groups, malformed profiles, incorrect metrics, incomplete/mismatched/exact contexts, empty lists, unexpected types, and input preservation.
- Advanced package metadata (`s4mi_fflags/__init__.py` and `pyproject.toml`) and version contract test to `5.0.0-dev.48`.

No Roblox settings, Fast Flags, Sober permissions, profiles, or user configuration are changed.
