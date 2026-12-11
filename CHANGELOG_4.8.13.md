# PICHUSTRAP 4.8.13 — Sober VSync controls

- Added Sober Doctor actions to disable or restore VSync-related Mesa presentation environment overrides for the Sober Flatpak only.
- OpenGL override: `vblank_mode=0`.
- Vulkan request: `MESA_VK_WSI_PRESENT_MODE=immediate` (driver/backend support varies).
- Uses per-user Flatpak overrides and removes only the two variables managed by this feature.
- Requires Sober/Roblox to be closed; prompts before changing anything.
- Does not alter Linux Mint's global display, compositor, or driver settings.
- No FPS gain is guaranteed; tearing may occur.
