# PICHUSTRAP 5.0.0-dev.32 — Adaptive Optimization Engine

- Added an explainable adaptive planning service that combines the hardware tier and conservative profile recommendation with the user's performance goal (FPS, stability, or visual quality).
- Shows candidate profiles for review; it never applies configuration changes automatically or predicts FPS.
- Constrained hardware receives a conservative LOW starting point for an FPS-focused goal; unknown/low-confidence hardware falls back to BALANCED.
- Optional measured evidence is surfaced only for an exact game, scene, resolution, and display-Hz context. No cross-hardware extrapolation or causal claims are made.
- Integrated the read-only candidate plan into Hardware Advisor.
- Added six focused tests covering constrained hardware, unknown hardware, goals, exact-context evidence, invalid goals, and input validation.
