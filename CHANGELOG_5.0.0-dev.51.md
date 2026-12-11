# PICHUSTRAP 5.0.0-dev.51 — Adaptive Engine: Defensive Validation Hardening

- Hardened imported metric validation so malformed `direction` values (including lists and dictionaries) are ignored safely instead of raising an unhashable-type exception.
- Guarded numeric normalization against `OverflowError` for extremely large imported integers in metrics and `display_hz` context values.
- Added regression coverage for malformed directions, oversized metric values, and oversized context values.
- Preserved exact-context matching, read-only behavior, and the rule that imported metrics never change hardware recommendations.

No user profiles, Roblox settings, Fast Flags, Sober permissions, drivers, services, or system configuration are modified.
