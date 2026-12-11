# Contributing to PICHUSTRAP

Thanks for your interest in contributing!

## Before making changes
- Open an issue to describe larger changes before starting work.
- Keep changes focused and explain the user-visible impact.
- Do not add undocumented, retired, or unallowlisted Roblox Fast Flags as working optimizations.
- Hardware detection must remain advisory: users can manually choose any profile on any hardware.
- Do not add injection, process-memory manipulation, anti-cheat bypasses, privilege escalation, kernel/sysctl tweaks, or unsafe system changes.
- Do not claim FPS gains without repeatable measurements and documented test conditions.

## Development setup

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
python -m unittest discover -s tests -v
```

## Pull requests
- Describe the problem and the approach.
- Include tests for behavior changes.
- Update documentation and changelog when appropriate.
- State which Linux distribution and Python version you tested.
- Never include personal data, credentials, tokens, or private configuration backups.
