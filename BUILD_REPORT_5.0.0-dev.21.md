# Build report — Pichustrap 5.0.0-dev.21

Phase 6 hardens Mod Manager installation recovery. Each installation now writes a durable journal containing destination paths, hashes, temporary names, and inode identities. Recovery distinguishes committed and uncommitted operations: uncommitted assets are removed only when their inode still matches the journal; committed assets are preserved while stale staging is cleaned. Ambiguous or altered recovery state is retained rather than destructively guessed.

Automated validation is recorded in the release handoff. No real Sober/Roblox session, power-loss hardware test, or AppImage runtime test is claimed.
