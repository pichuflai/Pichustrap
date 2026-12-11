# Pichustrap 5.0.0-dev.4

- Added imported CSV FPS/frametime analysis to Session Tracker.
- Added average FPS, minimum FPS, 1% low (minimum 1,000 samples) and frametime average/P95/P99 metrics.
- Added CSV size and row limits and explicit labels for derived metrics.
- No live FPS capture, VSync changes, FPS cap changes or backend forcing were added.
- Corrected documentation for current MAX FPS behavior.
- Fixed CPU family detection for AMD EPYC models whose names contain the word “Core”.
