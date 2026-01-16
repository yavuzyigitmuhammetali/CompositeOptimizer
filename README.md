# CompositeOptimizer

## How To Run Quality Gate Locally
- `pytest -q` includes gap tests that are expected to fail until Boeing gaps are implemented.
- Baseline (exclude gaps, fast): `python -m pytest -q -m "not gap and not slow"`
- Full run (includes gaps): `python -m pytest -q`
- Baseline selector: `python -m pytest -q -m "not gap"`
- Slow tests only: `python -m pytest -q -m slow`
- Quality gate baseline: `python tools/quality_gate.py --skip-gap`

## Solve Modes (Engine)
Basic Mode requires exact counts per panel (targets must sum to T for every panel).

```python
from sst.solve import StopToken, solve_n_best, solve_single_best, solve_timed
from sst_cp_sat import RuleConfig, SSTProblem
from sst.rules.same_angle_adjacency import SameAngleAdjacencyRule

targets = [{"0": 1, "90": 1, "+45": 1, "-45": 1}]
rules = [SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))]
problem = SSTProblem(T=[4], targets=targets, rules=rules, num_search_workers=4, random_seed=7)

single = solve_single_best(problem, time_limit_s=5.0, slice_time_s=1.0)
timed = solve_timed(
    problem,
    total_time_budget_s=60.0,
    per_attempt_cut_time_s=10.0,
    slice_time_s=1.0,
    store_non_improving=True,
)
nbest = solve_n_best(
    problem,
    n_best=5,
    per_attempt_cut_time_s=5.0,
    total_time_budget_s=120.0,
    slice_time_s=1.0,
    store_non_improving=True,
)
```

## Determinism Notes
- For Boeing QA runs, prefer `num_search_workers=1` with a fixed seed for reproducible stacks.
- Multi-worker runs may return different but still valid solutions; use the quality gate determinism summary to confirm metrics stability.
