# CompositeOptimizer

## How To Run Quality Gate Locally
- `pytest -q` includes gap tests that are expected to fail until Boeing gaps are implemented.
- Baseline (exclude gaps, fast): `python -m pytest -q -m "not gap and not slow"`
- Full run (includes gaps): `python -m pytest -q`
- Baseline selector: `python -m pytest -q -m "not gap"`
- Slow tests only: `python -m pytest -q -m slow`
- Quality gate baseline: `python tools/quality_gate.py --skip-gap`

## Determinism Notes
- For Boeing QA runs, prefer `num_search_workers=1` with a fixed seed for reproducible stacks.
- Multi-worker runs may return different but still valid solutions; use the quality gate determinism summary to confirm metrics stability.
