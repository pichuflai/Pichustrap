# PICHUSTRAP 5.0.0-dev.36 — Adaptive Idle & Failure Backoff

- Added minimized-window refresh backoff (60 seconds) to avoid running passive system inspections while the dashboard is hidden.
- Added bounded exponential backoff after consecutive refresh failures, capped at 120 seconds.
- Kept the existing 15-second idle and 45-second Sober-running intervals.
- Added policy tests for minimized state, invalid counters, and capped failure backoff.
- No runtime monitoring was added; no changes to Roblox/Sober settings, CPU scheduling, VSync, FPS caps, graphics backend, or processes.

This is a reduction in Pichustrap background polling, not a measured FPS improvement. No real gameplay benchmark is claimed.
