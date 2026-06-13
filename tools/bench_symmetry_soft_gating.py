from __future__ import annotations

import argparse
import json
import math
import os
import platform
import statistics
import sys
import time
from datetime import datetime
from typing import Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from sst_cp_sat import (  # noqa: E402
    BalanceRule,
    CouplingRule,
    InterlaminarShearRule,
    MaxGroupingRule,
    RuleConfig,
    SSTProblem,
    SymmetryRule,
)
from sst.model.types import ANGLE_STRINGS  # noqa: E402
from sst.solve.engine import solve_timed  # noqa: E402


def _complete_targets(
    T: List[int], targets: Optional[List[Dict[str, int]]]
) -> List[Dict[str, int]]:
    if targets is None:
        targets = [{} for _ in T]
    if len(targets) != len(T):
        raise ValueError("targets length must match panel count")
    completed: List[Dict[str, int]] = []
    for p, t in enumerate(T):
        counts = {angle: 0 for angle in ANGLE_STRINGS}
        for key, val in targets[p].items():
            counts[str(key)] = int(val)
        remaining = t - sum(counts.values())
        if remaining < 0:
            raise ValueError(f"Panel {p} targets exceed T={t}.")
        counts["0"] += remaining
        completed.append(counts)
    return completed


def _build_rules() -> List[object]:
    return [
        SymmetryRule(RuleConfig(enabled=True, mode="SOFT", weight=3)),
        BalanceRule(RuleConfig(enabled=True, mode="SOFT", weight=2)),
        MaxGroupingRule(RuleConfig(enabled=True, mode="HARD", params={"max_group": 4})),
        CouplingRule(RuleConfig(enabled=True, mode="SOFT", weight=2)),
        InterlaminarShearRule(RuleConfig(enabled=True, mode="SOFT", weight=2)),
    ]


def _percentile(values: List[float], pct: float) -> Optional[float]:
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    values_sorted = sorted(values)
    k = (len(values_sorted) - 1) * pct
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return values_sorted[int(k)]
    d0 = values_sorted[int(f)] * (c - k)
    d1 = values_sorted[int(c)] * (k - f)
    return d0 + d1


def _run_case(
    case: Dict[str, object],
    *,
    runs: int,
    workers: int,
    seed: int,
) -> Dict[str, object]:
    T = case["T"]
    targets = _complete_targets(T, case.get("targets"))
    locks = case.get("locks") or {}
    time_budget_s = float(case["time_budget_s"])
    slice_time_s = float(case.get("slice_time_s", 0.2))
    per_attempt_cut_s = float(case.get("per_attempt_cut_s", time_budget_s))

    run_records = []
    for run_idx in range(runs):
        problem = SSTProblem(
            T=T,
            targets=targets,
            locks=locks,
            rules=_build_rules(),
            num_search_workers=workers,
            random_seed=seed + run_idx,
        )
        start = time.perf_counter()
        result = solve_timed(
            problem,
            total_time_budget_s=time_budget_s,
            per_attempt_cut_time_s=per_attempt_cut_s,
            slice_time_s=slice_time_s,
            num_search_workers=workers,
            base_seed=seed + run_idx,
            deterministic=(workers == 1),
        )
        elapsed = time.perf_counter() - start
        best_solution = result.best_solution
        run_records.append(
            {
                "run": run_idx,
                "status": result.status,
                "elapsed_s": elapsed,
                "best_objective": None
                if best_solution is None
                else best_solution.objective_value,
                "solutions_found": len(result.solutions_pool),
            }
        )

    times = [record["elapsed_s"] for record in run_records]
    objectives = [
        record["best_objective"]
        for record in run_records
        if record["best_objective"] is not None
    ]
    solutions = [record["solutions_found"] for record in run_records]
    summary = {
        "runs": runs,
        "median_time_s": statistics.median(times) if times else None,
        "p95_time_s": _percentile(times, 0.95),
        "best_objective_min": min(objectives) if objectives else None,
        "best_objective_median": statistics.median(objectives) if objectives else None,
        "solutions_median": statistics.median(solutions) if solutions else None,
        "solutions_max": max(solutions) if solutions else None,
    }
    return {
        "case": case["name"],
        "workers": workers,
        "time_budget_s": time_budget_s,
        "slice_time_s": slice_time_s,
        "per_attempt_cut_s": per_attempt_cut_s,
        "runs": run_records,
        "summary": summary,
    }


def _build_cases() -> List[Dict[str, object]]:
    return [
        {
            "name": "small",
            "T": [12, 10, 8],
            "targets": [
                {"+45": 3, "-45": 3, "90": 2},
                {"+45": 2, "-45": 2, "90": 2},
                {"+45": 2, "-45": 2, "90": 1},
            ],
            "time_budget_s": 0.4,
        },
        {
            "name": "medium",
            "T": [24, 20, 16, 12],
            "targets": [
                {"+45": 6, "-45": 6, "90": 4},
                {"+45": 5, "-45": 5, "90": 3},
                {"+45": 4, "-45": 4, "90": 2},
                {"+45": 3, "-45": 3, "90": 2},
            ],
            "time_budget_s": 0.6,
        },
        {
            "name": "large",
            "T": [40, 36, 32, 28, 24],
            "targets": [
                {"+45": 10, "-45": 10, "90": 6},
                {"+45": 9, "-45": 9, "90": 6},
                {"+45": 8, "-45": 8, "90": 5},
                {"+45": 7, "-45": 7, "90": 4},
                {"+45": 6, "-45": 6, "90": 4},
            ],
            "time_budget_s": 0.8,
        },
    ]


def _write_summary(path: str, payload: Dict[str, object]) -> None:
    lines = []
    lines.append("# Soft Symmetry Gating Benchmark Summary")
    lines.append("")
    lines.append(f"Commit: {payload.get('git_commit')}")
    lines.append(f"Timestamp: {payload.get('timestamp')}")
    lines.append(f"Python: {payload.get('python')}")
    lines.append(f"Platform: {payload.get('platform')}")
    lines.append("")
    for entry in payload.get("results", []):
        summary = entry["summary"]
        lines.append(
            f"- case={entry['case']} workers={entry['workers']} "
            f"median={summary['median_time_s']:.4f}s p95={summary['p95_time_s']:.4f}s "
            f"best_obj_min={summary['best_objective_min']} solutions_med={summary['solutions_median']}"
        )
    lines.append("")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark soft symmetry gating impact."
    )
    parser.add_argument("--out", required=True, help="Path to write JSON results")
    parser.add_argument("--summary", help="Optional path for markdown summary")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--workers", default="1,8")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    workers_list = [int(val.strip()) for val in args.workers.split(",") if val.strip()]
    cases = _build_cases()

    results = []
    for case in cases:
        for workers in workers_list:
            results.append(
                _run_case(
                    case,
                    runs=args.runs,
                    workers=workers,
                    seed=args.seed,
                )
            )

    payload = {
        "git_commit": _git_commit(),
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "results": results,
    }

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    summary_path = args.summary
    if summary_path:
        os.makedirs(os.path.dirname(summary_path), exist_ok=True)
        _write_summary(summary_path, payload)


def _git_commit() -> Optional[str]:
    head_path = os.path.join(ROOT, ".git", "HEAD")
    try:
        with open(head_path, "r", encoding="utf-8") as handle:
            ref = handle.read().strip()
        if ref.startswith("ref:"):
            ref_path = ref.split(" ", 1)[1].strip()
            ref_full = os.path.join(ROOT, ".git", ref_path)
            with open(ref_full, "r", encoding="utf-8") as handle:
                return handle.read().strip()
        return ref
    except OSError:
        return None


if __name__ == "__main__":
    main()
