import json
import os
import time

import pytest

from sst.solve.engine import solve_timed
from sst_cp_sat import ExternalPliesRule, NoSurfaceDropRule, RuleConfig, SSTProblem


pytestmark = pytest.mark.slow


def _targets_for_t(t):
    quarter = t // 4
    return {
        "0": quarter,
        "90": quarter,
        "+45": quarter,
        "-45": t - 3 * quarter,
    }


def test_surface_rules_benchmark_runtime():
    T = [80, 76, 72, 68, 64, 60, 56, 52, 48, 44]
    targets = [_targets_for_t(t) for t in T]
    rules = [
        ExternalPliesRule(
            RuleConfig(
                mode="SOFT",
                weight=5,
                params={"allowed_orders": ["+45/-45", "-45/+45"], "n_surface_plies": 2},
            )
        ),
        NoSurfaceDropRule(
            RuleConfig(mode="SOFT", weight=3, params={"n_surface": 2, "profile": "linear"})
        ),
    ]
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=8,
        random_seed=1,
    )
    start = time.perf_counter()
    result = solve_timed(
        problem,
        total_time_budget_s=4.0,
        per_attempt_cut_time_s=2.0,
        slice_time_s=0.5,
        num_search_workers=8,
        base_seed=1,
        deterministic=False,
    )
    elapsed = time.perf_counter() - start
    assert elapsed < 10.0

    summary = {
        "P": len(T),
        "R": max(T),
        "time_budget_s": 4.0,
        "elapsed_s": elapsed,
        "status": result.status,
        "best_objective": result.best_solution.objective_value
        if result.best_solution
        else None,
        "pool_size": len(result.solutions_pool),
        "rule_report": result.best_solution.rule_report if result.best_solution else {},
    }
    os.makedirs("artifacts/perf", exist_ok=True)
    with open(
        os.path.join("artifacts", "perf", "surface_rules_benchmark.json"),
        "w",
        encoding="utf-8",
    ) as handle:
        json.dump(summary, handle, indent=2)
