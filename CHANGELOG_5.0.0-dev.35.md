# PICHUSTRAP 5.0.0-dev.35 — MAX FPS Engine: Low-Overhead Scheduling

## Changes
- Added a small, pure refresh policy for the desktop dashboard.
- Reduced automatic dashboard refresh frequency from every 5 seconds to every 15 seconds while idle.
- When Sober is detected running, dashboard refreshes back off to every 45 seconds to reduce Pichustrap's own background inspection work during gameplay.
- Launcher queue polling now waits 1.5 seconds while idle and returns to 150 ms only while a launcher operation is active.
- Malformed or unavailable Sober process data falls back to the conservative idle interval.
- No process termination, priority changes, CPU governor changes, VSync/FPS-cap changes, graphics backend forcing, or new Fast Flags.

## Limitations
- This reduces Pichustrap's polling/refresh frequency; it does not establish a measured FPS increase or zero overhead.
- Session start/stop recognition may be delayed by up to one refresh interval while Sober is running.
- No real Roblox/Sober gameplay benchmark was performed for this release.
