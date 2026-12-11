# PICHUSTRAP 5.0.0-dev.45 — Static Profile Intelligence

- Added `profile_intelligence.py`, a read-only static analyzer for Sober profile settings and Fast Flags.
- Detects simultaneous explicit Vulkan/OpenGL preferences, inverted vegetation ranges, incomplete texture overrides, and selected mismatches between graphics mode and quality settings.
- Explains visual trade-offs for texture level, MSAA, and vegetation settings.
- Reports flags outside the conservative local allowlist subset as unverified, not invalid or unsupported.
- Added eight focused tests covering detections, malformed input, non-mutation, and the absence of FPS claims.
- Updated package version to `5.0.0-dev.45`.

The analyzer does not probe hardware, apply profiles, write Sober configuration, force a graphics backend, or predict FPS. GUI/CLI integration is not included in this development increment.
