# 5.0.0-dev.22 — Backup integrity review

- Added read-only backup validation with strict size bound, regular-file and single-link checks, JSON structure validation, and SHA-256 reporting.
- Restore now validates the selected backup before creating a safety copy or changing the active configuration.
- Backup Manager displays a SHA-256 OK marker only for backups that pass validation and includes the digest in the restore confirmation.
- Added tests for valid backups, corrupted JSON, hard-linked backups, and ensuring a rejected restore leaves the active configuration unchanged.

This is local integrity validation, not a cryptographic signature or proof of provenance. It does not protect against a malicious process running as the same user that can modify both backup and configuration files.
