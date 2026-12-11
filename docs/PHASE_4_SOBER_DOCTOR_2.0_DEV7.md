# Phase 4 — Sober Doctor 2.0 (dev.7)

## Goal
Expand diagnostics without turning the Doctor into an automatic repair tool.

## New check
Sober Doctor queries Flatpak's effective permission report for `org.vinegarhq.Sober` using `flatpak info --show-permissions`.

- `devices=dri` present: informational success that the effective permission output includes direct-rendering device access.
- `devices` is present but `dri` is absent: warning that direct GPU device access may be restricted.
- The permission report is unavailable or incomplete: unknown; no GPU failure is inferred.
- Only device and socket permission names are summarized.

## Safety
The check is read-only. It does not run `flatpak override`, change permissions, restart Sober, alter VSync, choose a renderer, install drivers, or terminate processes.

## Validation boundary
Unit tests use controlled Flatpak command outputs. A real Sober installation is still needed to verify the exact permission report on each distribution. The presence of `devices=dri` does not prove that Roblox is using hardware acceleration or identify the renderer in use.
