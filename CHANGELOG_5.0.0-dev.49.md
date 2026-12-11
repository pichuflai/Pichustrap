# PICHUSTRAP 5.0.0-dev.49 — Data Validation & Telemetry Stability Fixes

- **`mod_updates.py`**: Fixed `TypeError` crash when a catalog entry has an unhashable `sha256` (e.g., list or dict), guarded against non-dict catalog entries, validated `packages` as a list/tuple, and required non-empty catalog `publisher`/`name` strings.
- **`hardware_intelligence.py`**: Fixed `assess_capability` accepting `bool` (`True`/`False`) and `inf` for `ram_total_mb` or `cpu_count`, added non-dict `info` validation, and fixed `classify_gpu` iterating string characters or counting `[None]` as a GPU device.
- **`resource_advisor.py`**: Fixed `recommend_profile` and `hardware_assessment` accepting `bool`, `NaN`, or `Inf` telemetry (which previously triggered `2gb` mode on `False`, `OverflowError`/`ValueError` on `int(inf)`/`int(nan)`, or crashed on malformed `temperatures`/`gpu` fields).
- **`performance_intelligence.py`**: Prevented `None`/non-string context fields and profile names from being coerced into `"None"`, and rejected negative FPS/frametime values.
- **`profile_laboratory.py`**: Prevented `None`/non-string context fields from passing context validation as `"None"`, and reused validated `sample_counts` instead of raw `int(...)` conversion on `sample_count`.
- **`smart_optimizer.py`**: Added `math.isfinite` validation in `_number` and guarded `temperatures`/`gpu` type checks against malformed inputs.
- **`gui.py`**: Hardened `open_performance_intelligence` metric formatting and `refresh_advisor` GPU/GPU-details rendering against malformed or missing fields.
- Added unit tests covering all fixed edge cases across 6 test modules, and advanced package/project version to `5.0.0-dev.49`.

No Roblox settings, Fast Flags, Sober permissions, profiles, or user configuration are changed.
