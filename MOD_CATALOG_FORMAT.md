# Community Mod Catalog — schema v1

Catalog files are JSON documents with `schema_version: 1`, a catalog `name`,
a `publisher`, and a non-empty `mods` array (maximum 500 entries).

Each entry requires:
- `id`, `name`, `version`, `author`, `category`
- `download_url` (HTTPS only; no credentials, fragments, alternate ports, localhost, or non-public IPs)
- `sha256` (64 hexadecimal characters)
- `size_bytes` (1 byte through 200 MiB)

Optional fields: `description` and `game_version`.

Supported categories: `Cursors`, `Sounds`, `Fonts`, `Textures / Images`,
`Models / Meshes`, `General / Unclassified`.

**Trust model:** all records are unverified. HTTPS protects transport to the
selected host and SHA-256 can detect a mismatch against the catalog, but neither
proves publisher identity, benign content, or Roblox/Sober compatibility.
A declared `game_version` is shown as `declared_unverified`, never as verified.

Pichustrap validates and searches catalog metadata locally. From the catalog
browser, the user may explicitly choose **Download and Import** for one entry.
The downloader restricts every request/redirect to HTTPS and public IPs, pins
the connection to the validated address, limits redirects to five and package
size to 200 MiB, and checks exact byte count plus SHA-256 before publishing the
ZIP without overwriting an existing file. The ZIP is then passed through the
existing hardened local package importer.

This flow only adds the package to Pichustrap's local library. It never executes
scripts or installs/activates a mod in Sober/Roblox. A successful hash check only
shows that the bytes match the catalog's claim; it does not authenticate the
author or prove the package is safe. Review the package contents before choosing
the separate install action.
