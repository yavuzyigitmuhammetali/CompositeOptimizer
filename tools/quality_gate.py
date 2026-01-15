from __future__ import annotations

import argparse
import random
import subprocess
import sys
import time
import tracemalloc
from typing import Dict, List, Optional, Tuple

from sst_cp_sat import (
    BalanceRule,
    ExternalPliesRule,
    MaxGroupingRule,
    OrientationPercentageRule,
    RuleConfig,
    SSTProblem,
    SymmetryRule,
)
from sst_scoring import score_sst


def _is_symmetric(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    R = len(grid)
    P = len(grid[0])
    for r in range(R):
        mirror = R - 1 - r
        for p in range(P):
            if grid[r][p] != grid[mirror][p]:
                return False
    return True


def _is_balanced(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    P = len(grid[0])
    counts = [{"+45": 0, "-45": 0} for _ in range(P)]
    for row in grid:
        for p, val in enumerate(row):
            if val in counts[p]:
                counts[p][val] += 1
    for count in counts:
        if count["+45"] != count["-45"]:
            return False
    return True


def _max_contiguity(grid: List[List[str]]) -> int:
    if not grid:
        return 0
    R = len(grid)
    P = len(grid[0])
    max_run = 0
    for p in range(P):
        run = 0
        prev = None
        for r in range(R):
            val = grid[r][p]
            if val == "DROP":
                run = 0
                prev = None
                continue
            if val == prev:
                run += 1
            else:
                run = 1
                prev = val
            if run > max_run:
                max_run = run
    return max_run


def _external_plies_ok(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    R = len(grid)
    P = len(grid[0])
    for p in range(P):
        surface = None
        for r in range(R):
            if grid[r][p] != "DROP":
                surface = grid[r][p]
                break
        if surface not in ("+45", "-45"):
            return False
    return True


def _drop_monotonic(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    R = len(grid)
    P = len(grid[0])
    for r in range(R):
        dropped = False
        for p in range(P):
            if grid[r][p] == "DROP":
                dropped = True
            elif dropped:
                return False
    return True


def _counts_match_targets(
    grid: List[List[str]], targets: Optional[List[Dict[str, int]]]
) -> bool:
    if targets is None:
        return True
    P = len(targets)
    counts = [
        {"0": 0, "90": 0, "+45": 0, "-45": 0} for _ in range(P)
    ]
    for row in grid:
        for p, val in enumerate(row):
            if val in counts[p]:
                counts[p][val] += 1
    for p in range(P):
        for angle, target in targets[p].items():
            if target > 0 and counts[p].get(angle, 0) != target:
                return False
    return True


def _run_pytest(marker_expr: str, label: str) -> Dict[str, object]:
    cmd = [sys.executable, "-m", "pytest", "-q"]
    if marker_expr:
        cmd += ["-m", marker_expr]
    start = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = time.perf_counter() - start
    output = (proc.stdout or "") + (proc.stderr or "")
    tail = "\n".join(output.strip().splitlines()[-4:]) if output else ""
    return {
        "label": label,
        "status": "PASS" if proc.returncode == 0 else "FAIL",
        "elapsed_s": elapsed,
        "tail": tail,
    }


def _build_rules(include_adjacency: bool) -> List[object]:
    rules = [
        SymmetryRule(RuleConfig(mode="HARD")),
        BalanceRule(RuleConfig(mode="HARD")),
        MaxGroupingRule(RuleConfig(mode="HARD", params={"max_group": 3})),
        ExternalPliesRule(RuleConfig(mode="HARD")),
        OrientationPercentageRule(
            RuleConfig(
                mode="HARD",
                params={"min_pct": 0.08, "max_pct": 0.67, "special_max_pct": {"0": 0.8}},
            )
        ),
    ]
    if include_adjacency:
        # Adjacency-heavy rules are intentionally skipped in the quality gate baseline.
        pass
    return rules


def _solve_case(
    name: str,
    T: List[int],
    targets: Optional[List[Dict[str, int]]],
    rules: List[object],
    time_limit_s: float,
    seed: int,
) -> Dict[str, object]:
    tracemalloc.start()
    start = time.perf_counter()
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=seed,
    )
    sol = problem.solve(stage="polish", time_limit_s=time_limit_s)
    elapsed = time.perf_counter() - start
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    if sol.grid:
        metrics = score_sst(sol.grid, T=T, band_k=None)
        compliance = {
            "symmetry": _is_symmetric(sol.grid),
            "balance": _is_balanced(sol.grid),
            "max_group_le_3": _max_contiguity(sol.grid) <= 3,
            "external_plies": _external_plies_ok(sol.grid),
            "drop_monotonic": _drop_monotonic(sol.grid),
            "targets_exact": _counts_match_targets(sol.grid, targets),
        }
        metrics_summary = {
            "total_0_90": metrics.total_0_90,
            "coupling_bad": metrics.coupling_bad,
            "drop_event_excess": metrics.drop_event_excess,
        }
    else:
        compliance = {
            "symmetry": False,
            "balance": False,
            "max_group_le_3": False,
            "external_plies": False,
            "drop_monotonic": False,
            "targets_exact": False,
        }
        metrics_summary = {
            "total_0_90": -1,
            "coupling_bad": -1,
            "drop_event_excess": -1,
        }
    return {
        "name": name,
        "status": sol.status,
        "elapsed_s": elapsed,
        "mem_peak_mb": peak / (1024 * 1024),
        "vars": sol.stats,
        "objective": sol.objective_value,
        "compliance": compliance,
        "metrics": metrics_summary,
    }


def _random_targets(T: int) -> Dict[str, int]:
    remaining = T
    plus_minus = max(2, (remaining // 4) * 2)
    plus = plus_minus // 2
    minus = plus_minus // 2
    remaining -= plus_minus
    zero = remaining // 2
    ninety = remaining - zero
    return {"0": zero, "90": ninety, "+45": plus, "-45": minus}


def _run_random_pass_rate(trials: int) -> Tuple[int, int]:
    passes = 0
    for seed in range(trials):
        T = 10 + 2 * (seed % 3)
        targets = [_random_targets(T)]
        rules = [
            BalanceRule(RuleConfig(mode="HARD")),
            MaxGroupingRule(RuleConfig(mode="HARD", params={"max_group": 3})),
            ExternalPliesRule(RuleConfig(mode="HARD")),
        ]
        problem = SSTProblem(
            T=[T],
            targets=targets,
            rules=rules,
            num_search_workers=1,
            random_seed=seed,
        )
        sol = problem.solve(stage="polish", time_limit_s=0.2)
        if sol.status not in ("OPTIMAL", "FEASIBLE"):
            continue
        if not _counts_match_targets(sol.grid, targets):
            continue
        if not _is_balanced(sol.grid):
            continue
        passes += 1
    return passes, trials


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Boeing-grade quality gate checks.")
    parser.add_argument(
        "--skip-slow", action="store_true", help="Skip slow tests."
    )
    parser.add_argument(
        "--skip-gap", action="store_true", help="Skip gap tests."
    )
    args = parser.parse_args()

    random.seed(0)

    print("Quality Gate Report")
    print("Tests")
    core = _run_pytest("not slow and not gap", "core")
    print(f"- {core['label']}: {core['status']} ({core['elapsed_s']:.2f}s)")
    if core["status"] == "FAIL" and core["tail"]:
        print(core["tail"])

    slow = {"label": "slow", "status": "SKIP", "elapsed_s": 0.0, "tail": ""}
    if not args.skip_slow:
        slow = _run_pytest("slow and not gap", "slow")
    print(f"- {slow['label']}: {slow['status']} ({slow['elapsed_s']:.2f}s)")
    if slow["status"] == "FAIL" and slow["tail"]:
        print(slow["tail"])

    gap = {"label": "gap", "status": "SKIP", "elapsed_s": 0.0, "tail": ""}
    if not args.skip_gap:
        gap = _run_pytest("gap", "gap")
    print(f"- {gap['label']}: {gap['status']} ({gap['elapsed_s']:.2f}s)")
    if gap["status"] == "FAIL" and gap["tail"]:
        print(gap["tail"])

    print("Benchmarks")
    scenarios = [
        ("small", [58, 52, 46], None, 0.5, 1),
        ("medium", [120] + [110] * 9, None, 1.0, 2),
        ("large", [220] + [200] * 99, None, 1.5, 3),
    ]
    rules = _build_rules(include_adjacency=False)
    benchmark_fail = False
    for name, T, targets, limit, seed in scenarios:
        result = _solve_case(name, T, targets, rules, limit, seed)
        status = result["status"]
        compliance = result["compliance"]
        ok = status in ("OPTIMAL", "FEASIBLE") and all(compliance.values())
        if not ok:
            benchmark_fail = True
        print(
            f"- {name}: {status} runtime={result['elapsed_s']:.2f}s "
            f"mem={result['mem_peak_mb']:.1f}MB ok={ok}"
        )
        print(
            "  "
            f"sym={compliance['symmetry']} bal={compliance['balance']} "
            f"group={compliance['max_group_le_3']} ext={compliance['external_plies']} "
            f"drop={compliance['drop_monotonic']}"
        )
        print(
            "  "
            f"0/90={result['metrics']['total_0_90']} "
            f"coupling_bad={result['metrics']['coupling_bad']} "
            f"drop_excess={result['metrics']['drop_event_excess']}"
        )

    passes, total = _run_random_pass_rate(trials=10)
    pass_rate = passes / total if total else 0.0
    print(f"Random pass rate: {passes}/{total} ({pass_rate:.2%})")

    overall_fail = (
        core["status"] == "FAIL"
        or slow["status"] == "FAIL"
        or gap["status"] == "FAIL"
        or benchmark_fail
    )
    return 1 if overall_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
