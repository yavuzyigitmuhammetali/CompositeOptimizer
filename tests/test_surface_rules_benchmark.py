import json
import os
from pathlib import Path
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


def _build_instance():
    P = 10
    R = 60
    T = [R] * P
    targets = [_targets_for_t(R) for _ in T]
    return T, targets


def _build_rules(*, ext_weight, drop_weight):
    return [
        ExternalPliesRule(
            RuleConfig(
                mode="SOFT",
                weight=ext_weight,
                params={"allowed_orders": ["+45/-45", "-45/+45"], "n_surface_plies": 2},
            )
        ),
        NoSurfaceDropRule(
            RuleConfig(
                mode="SOFT",
                weight=drop_weight,
                params={"n_surface": 2, "profile": "linear"},
            )
        ),
    ]


def test_surface_rules_benchmark_runtime(tmp_path: Path):
    T, targets = _build_instance()
    phase1_budget = 1.2
    phase2_budget = 4.0
    seed = 1
    workers = 1
    deterministic = True

    phase1_rules = _build_rules(ext_weight=0, drop_weight=0)
    phase1_problem = SSTProblem(
        T=T,
        targets=targets,
        rules=phase1_rules,
        num_search_workers=workers,
        random_seed=seed,
    )
    phase1 = solve_timed(
        phase1_problem,
        total_time_budget_s=phase1_budget,
        per_attempt_cut_time_s=phase1_budget,
        slice_time_s=0.2,
        num_search_workers=workers,
        base_seed=seed,
        deterministic=deterministic,
    )
    feasible_found = bool(phase1.best_solution) or len(phase1.solutions_pool) > 0
    first_solution_s = (
        min(rec.time_s for rec in phase1.solutions_pool)
        if phase1.solutions_pool
        else None
    )
    assert feasible_found

    phase2_rules = _build_rules(ext_weight=5, drop_weight=3)
    phase2_problem = SSTProblem(
        T=T,
        targets=targets,
        rules=phase2_rules,
        num_search_workers=workers,
        random_seed=seed,
    )
    phase2 = solve_timed(
        phase2_problem,
        total_time_budget_s=phase2_budget,
        per_attempt_cut_time_s=phase2_budget,
        slice_time_s=0.5,
        num_search_workers=workers,
        base_seed=seed,
        deterministic=deterministic,
    )
    assert phase2.best_solution is not None
    assert phase2.status in ("FEASIBLE", "OPTIMAL")
    assert (phase1.elapsed_s + phase2.elapsed_s) < 16.0

    summary = {
        "instance": {"P": len(T), "R": max(T), "T": T},
        "phase1": {
            "status": phase1.status,
            "elapsed_s": phase1.elapsed_s,
            "feasible_found": feasible_found,
            "first_solution_s": first_solution_s,
            "pool_size": len(phase1.solutions_pool),
        },
        "phase2": {
            "status": phase2.status,
            "elapsed_s": phase2.elapsed_s,
            "best_objective": phase2.best_solution.objective_value
            if phase2.best_solution
            else None,
            "pool_size": len(phase2.solutions_pool),
            "rule_report": phase2.best_solution.rule_report
            if phase2.best_solution
            else {},
        },
    }
    # Keep tests hermetic by default (no writes into the tracked `artifacts/` tree).
    out_path = tmp_path / "surface_rules_benchmark.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Optional: allow local perf artifact updates when explicitly requested.
    if os.environ.get("SST_WRITE_BENCH_ARTIFACTS") == "1":
        artifacts_path = Path("artifacts") / "perf" / "surface_rules_benchmark.json"
        artifacts_path.parent.mkdir(parents=True, exist_ok=True)
        artifacts_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
