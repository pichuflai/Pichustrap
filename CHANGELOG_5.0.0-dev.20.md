# Pichustrap 5.0.0-dev.20

## Mod Manager lock hardening

- Reject hard-linked `.mod-manager.lock` files to prevent lock-file aliasing.
- Reject lock files with group/world permissions; the lock must remain private (0600).
- Preserve the existing `flock` serialization and dirfd/no-follow handling.
- Added regression tests for hard links, permissive modes, and private lock creation.

## Scope and limitations

- The lock coordinates Pichustrap instances only; it does not prevent arbitrary same-user processes from changing the overlay.
- Interrupted-install recovery remains a separate outstanding task; this release does not claim to solve it.
- No Sober/Roblox real-session test or AppImage build is claimed.
