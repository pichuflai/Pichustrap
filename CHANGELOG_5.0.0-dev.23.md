# 5.0.0-dev.23 — GUI worker lifecycle hardening

- Centralized the list of background operations that must finish before application exit.
- Initialize Game Center and Update Center worker state during startup.
- Refuse window shutdown while worker results are pending consumption by Tk-thread queue pollers.
- Show the names of active operations instead of silently leaving daemon workers behind.
- Added a UI contract test for shutdown coordination.

This does not forcibly cancel running operations. Users must wait for them to complete; process termination or power loss can still interrupt non-transactional tasks.
