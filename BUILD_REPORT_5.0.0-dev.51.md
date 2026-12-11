# Build report — PICHUSTRAP 5.0.0-dev.51

## Base and integrity
- Base archive: `PICHUSTRAP_5.0.0-dev.50_MAX_FPS_BOTTLENECKS.zip`.
- Base SHA-256: `fefd702a3e66dd8e5df12256852c990cb1caedbb0037f3fed132d518c33bc374` (verified with Python hashlib).
- Base ZIP integrity: passed (`ZipFile.testzip()` returned no corrupt member).
- Work was performed on an extracted copy; the original archive was not modified.

## Implemented
- `s4mi_fflags/services/adaptive_engine.py`:
  - `_finite_non_negative_number` now rejects values that cannot safely convert to float due to `OverflowError` / `ValueError`.
  - `_normalize_context_value` applies the same defensive conversion for numeric `display_hz`.
  - Metric `direction` is type-checked before set membership, so malformed unhashable objects are rejected safely.
- `tests/test_adaptive_engine.py`:
  - Added regression tests for list/dict directions and extremely large numeric values in metrics and context.
- Advanced package and project metadata to `5.0.0-dev.51`.

## Validation
- Focused Adaptive Engine tests: **16 passed**.
- Full unittest suite: **409 passed** (`python -m unittest discover -s tests -v`).
- `python -m compileall -q .`: passed.
- CLI help (`python -m s4mi_fflags.cli --help`): passed (exit 0).
- GUI module import: passed; reports `5.0.0-dev.51`.
- GUI startup and clean close under `xvfb-run`: passed (`GUI_START_CLOSE_OK`).
- Security source scan in `s4mi_fflags/` for `shell=True`, `os.system(`, `pkill`, and `killall`: no matches.
- The environment emits a pre-existing `artifact_tool` spreadsheet warmup traceback on Python startup; it did not change exit status or fail tests, compilation, CLI, GUI import, or GUI startup/close.

## Scope and limitations
- The change is limited to defensive validation of imported report data.
- Imported reports remain read-only; they do not alter hardware classification, candidate profiles, or automatic settings.
- No real Roblox benchmark, FPS gain measurement, Lution comparison, AppImage build, or cross-distribution test is claimed.
