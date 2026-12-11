# Security Policy

## Supported version

Please report security issues against the latest published version.

## Reporting a vulnerability

Do not publish exploit details in a public issue. Contact the repository maintainer privately through the contact method configured on the GitHub profile. Include the affected version, impact, and steps to reproduce where safe.

PICHUSTRAP is intended to edit user-owned Sober configuration files with backups. It should not require root privileges. Do not run it with `sudo`.

## Mod Manager filesystem boundary

The Mod Manager uses no-follow directory/file opens and directory-fd-relative operations for package extraction, installation, registry access, staging and package removal. Its `flock` lock serializes Pichustrap instances only. It does not prevent an unrelated process running as the same user from changing the Sober overlay concurrently. Inode checks and staging reduce this race exposure, but the application does not claim complete isolation from arbitrary same-UID processes or kernel-level TOCTOU immunity. If recovery is blocked because a destination path is occupied, staged files are retained and the recovery path is reported rather than overwriting user data.

Uninstall staging uses a durable journal. The next install/uninstall operation for the same overlay reconciles interrupted work against the installed registry. Recovery is not run at application startup or during passive listing. If the journal is corrupt, unexpected files appear in staging, or an original destination is occupied by different content, staging is preserved for manual inspection rather than overwriting user data.
