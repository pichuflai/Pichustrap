# Build report — PICHUSTRAP 4.8.13

- Added Sober-only Mesa VSync/presentation controls to Sober Doctor.
- Uses Flatpak per-user overrides; does not alter global desktop settings.
- Includes explicit confirmation and checks that Sober/Roblox are closed.
- Restore action unsets only the two environment variables owned by this feature.
- Validation: `python3 -m compileall -q s4mi_fflags tests` passed.
- Tests: 168 passed (`python3 -m unittest discover -s tests -v`).
- AppImage: source archive only; AppImage was not built in this run.
