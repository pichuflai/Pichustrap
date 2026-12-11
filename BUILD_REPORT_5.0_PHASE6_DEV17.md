# Build report — Pichustrap 5.0.0-dev.17

Phase 6 adds an opt-in HTTPS package download path from the already validated local community catalog. Each URL and redirect is resolved and restricted to public IP addresses; the HTTPS socket connects to the selected address while retaining hostname-based TLS certificate verification. Redirects are bounded to five and HTTPS downgrade is rejected.

The downloader enforces the catalog's declared size (maximum 200 MiB), checks Content-Length when supplied, verifies the exact received byte count and SHA-256, writes to a same-directory temporary file, and publishes with a no-clobber hard link. Partial files are removed on failure. The GUI requires explicit confirmation, then passes the downloaded ZIP through the existing hardened `import_package` routine. It does not install or execute the package.

Important limitations: catalog metadata and publisher identity remain unverified; a matching hash is not a safety certification. No live external download, GUI smoke test, Sober installation, Roblox session, or AppImage build was performed in this environment.
