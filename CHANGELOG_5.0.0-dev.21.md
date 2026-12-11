# Pichustrap 5.0.0-dev.21

## Durable Mod Manager installation recovery

- Added a private per-install journal under the selected Sober asset overlay.
- Persist each destination path, expected SHA-256, temporary filename, and inode identity before publishing that asset.
- Recover interrupted, uncommitted installations by removing only files that still match the journaled inode.
- Preserve committed installations if journal cleanup is interrupted; the next Mod Manager operation finishes cleanup.
- Refuse ambiguous or tampered recovery state and preserve it for manual inspection instead of deleting unknown files.
- Added regression tests for interruption during publication, before registry commit, and after commit.

## Scope and limitations

- Recovery runs before the next Mod Manager install operation for the same overlay.
- An orphan temporary file created in the tiny interval before its inode is durably journaled may remain; it is not deleted speculatively.
- The lock coordinates Pichustrap instances, not arbitrary same-user processes.
- No Sober/Roblox real-session test or AppImage build is claimed.
