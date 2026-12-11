# PICHUSTRAP 5.0.0-dev.53 — Benchmark Comparisons & Repository Hygiene

- Restored defensive `.gitignore` rules for local environments, credentials, Sober configuration, temporary files, logs, caches, backups and generated exports.
- Added benchmark comparison for consecutive runs only when benchmark method and workload parameters match exactly.
- Comparison reports CPU time, RAM throughput and disk write throughput independently; positive percentages mean improvement for each metric.
- Benchmark comparison explicitly states that synthetic results are not Roblox FPS and do not guarantee in-game gains.
- Integrated the comparison summary into Benchmark Center without adding background polling or persistent telemetry.
- Bumped application and package metadata to `5.0.0-dev.53`.

## Safety and performance

- No automatic profile application, Fast Flag mutation, backend forcing, VSync changes, kernel/governor changes or service disabling.
- Benchmark workload limits remain unchanged.
