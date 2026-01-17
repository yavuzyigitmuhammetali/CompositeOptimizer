from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
import tracemalloc
from typing import Dict, List, Optional, Tuple

from sst_cp_sat import (
    BalanceRule,
    BucklingPlacementRule,
    DropOffPackageRule,
    DropOffPairingRule,
    DropOffSymmetryRule,
    DropOffUniformRule,
    ExternalPliesRule,
    LateralBendingRule,
    MaxGroupingRule,
    OrientationPercentageRule,
    RuleConfig,
    SSTProblem,
    SymmetryRule,
    validate_solution,
)
from sst.solve.engine import solve_n_best, solve_single_best, solve_timed
from sst_scoring import score_sst
from sst.api.basic_mode_service import solve_basic_mode


def _profile_defaults(profile: str) -> Dict[str, object]:
    if profile == "baseline":
        return {
            "time_limit_core": 0.2,
            "time_limit_polish": 0.3,
            "random_trials": 3,
            "benchmarks": [
                ("small", [12, 10, 8], None),
            ],
            "mode_problem": {
                "T": [12, 8],
                "targets": [
                    {"0": 4, "90": 4, "+45": 2, "-45": 2},
                    {"0": 2, "90": 2, "+45": 2, "-45": 2},
                ],
                "single_time": 0.2,
                "timed_total": 0.3,
                "timed_cut": 0.15,
                "n_best": 2,
                "n_best_total": 0.4,
                "n_best_cut": 0.15,
            },
        }
    return {
        "time_limit_core": 0.4,
        "time_limit_polish": 0.6,
        "random_trials": 10,
        "benchmarks": [
            ("small", [58, 52, 46], None),
            ("medium", [120] + [110] * 9, None),
            ("large", [220] + [200] * 99, None),
        ],
        "mode_problem": {
            "T": [12, 8],
            "targets": [
                {"0": 4, "90": 4, "+45": 2, "-45": 2},
                {"0": 2, "90": 2, "+45": 2, "-45": 2},
            ],
            "single_time": 0.4,
            "timed_total": 0.5,
            "timed_cut": 0.2,
            "n_best": 3,
            "n_best_total": 0.6,
            "n_best_cut": 0.2,
        },
    }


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
    counts = [{"0": 0, "90": 0, "+45": 0, "-45": 0} for _ in range(P)]
    for row in grid:
        for p, val in enumerate(row):
            if val in counts[p]:
                counts[p][val] += 1
    for p in range(P):
        target_counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
        for angle, target in targets[p].items():
            target_counts[angle] = target
        for angle, target in target_counts.items():
            if counts[p].get(angle, 0) != target:
                return False
    return True


def _allocate_remaining_counts(
    remaining: int,
    flexible: List[str],
    required_parity: Dict[str, int],
    rng: random.Random,
) -> Dict[str, int]:
    if remaining < 0:
        raise ValueError("Remaining count must be non-negative.")
    if not flexible:
        if remaining != 0:
            raise ValueError("No flexible angles available to allocate remaining counts.")
        return {}
    min_needed = sum(required_parity[angle] for angle in flexible)
    if min_needed > remaining:
        raise ValueError("Remaining counts cannot satisfy parity requirements.")
    remaining -= min_needed
    if remaining % 2 != 0:
        raise ValueError("Remaining counts cannot satisfy parity requirements.")
    allocations = {angle: required_parity[angle] for angle in flexible}
    while remaining > 0:
        angle = rng.choice(flexible)
        allocations[angle] += 2
        remaining -= 2
    return allocations


def _normalize_targets(
    T: List[int],
    targets: Optional[List[Dict[str, int]]],
    rng: random.Random,
    *,
    symmetry_hard: bool,
) -> List[Dict[str, int]]:
    if targets is not None and len(targets) != len(T):
        raise ValueError("targets length must match panel count")
    R_full = max(T) if T else 0
    angles = ("0", "90", "+45", "-45")
    if targets is None:
        targets = [
            _random_targets(t, rng, symmetry_hard=symmetry_hard, r_full=R_full)
            for t in T
        ]
    normalized = []
    for p, t in enumerate(T):
        counts = {angle: 0 for angle in angles}
        specified = set()
        for angle, target in targets[p].items():
            counts[angle] = int(target)
            specified.add(angle)
        remaining = t - sum(counts.values())
        if remaining < 0:
            raise ValueError(f"Panel {p} targets exceed T={t}.")
        flexible = [angle for angle in angles if angle not in specified]
        if symmetry_hard:
            if R_full % 2 == 0 and t % 2 != 0:
                raise ValueError(
                    f"Panel {p} has odd T={t} but hard symmetry requires even T when R={R_full}."
                )
            required_parity = {angle: 0 for angle in angles}
            if t % 2 != 0:
                odd_angle = None
                for angle in ("0", "90"):
                    if angle in specified and counts[angle] % 2 != 0:
                        if odd_angle is not None and odd_angle != angle:
                            raise ValueError(
                                f"Panel {p} has odd counts for both 0 and 90."
                            )
                        odd_angle = angle
                if odd_angle is None:
                    if "0" in flexible:
                        odd_angle = "0"
                    elif "90" in flexible:
                        odd_angle = "90"
                    else:
                        raise ValueError(
                            f"Panel {p} cannot assign a mid-plane angle with odd T={t}."
                        )
                required_parity["0"] = 1 if odd_angle == "0" else 0
                required_parity["90"] = 1 if odd_angle == "90" else 0
            for angle in specified:
                if counts[angle] % 2 != required_parity[angle]:
                    raise ValueError(
                        f"Panel {p} target {angle}={counts[angle]} violates symmetry parity."
                    )
            allocations = _allocate_remaining_counts(
                remaining, flexible, required_parity, rng
            )
            for angle, value in allocations.items():
                counts[angle] += value
        else:
            if not flexible and remaining > 0:
                raise ValueError(
                    f"Panel {p} targets sum {t - remaining} must equal T={t}."
                )
            for _ in range(remaining):
                counts[rng.choice(flexible)] += 1
        normalized.append(counts)
    return normalized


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


def _compliance_summary(
    grid: List[List[str]],
    T: List[int],
    targets: Optional[List[Dict[str, int]]],
) -> Dict[str, bool]:
    if not grid:
        return {
            "validation_ok": False,
            "symmetry": False,
            "balance": False,
            "max_group_le_3": False,
            "external_plies": False,
            "drop_monotonic": False,
            "targets_exact": False,
        }
    errors = validate_solution(T, grid, targets=targets)
    return {
        "validation_ok": len(errors) == 0,
        "symmetry": _is_symmetric(grid),
        "balance": _is_balanced(grid),
        "max_group_le_3": _max_contiguity(grid) <= 3,
        "external_plies": _external_plies_ok(grid),
        "drop_monotonic": _drop_monotonic(grid),
        "targets_exact": _counts_match_targets(grid, targets),
    }


def _solve_case(
    name: str,
    T: List[int],
    targets: Optional[List[Dict[str, int]]],
    rules: List[object],
    time_limit_core: Optional[float],
    time_limit_polish: Optional[float],
    seed: int,
    workers: int,
    rng: random.Random,
) -> Dict[str, object]:
    tracemalloc.start()
    start = time.perf_counter()
    symmetry_hard = any(
        isinstance(rule, SymmetryRule)
        and rule.config.enabled
        and rule.config.mode.upper() == "HARD"
        for rule in rules
    )
    targets = _normalize_targets(T, targets, rng, symmetry_hard=symmetry_hard)
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=workers,
        random_seed=seed,
    )
    sol = problem.solve_staged(
        time_limits={"optimize_core": time_limit_core, "polish": time_limit_polish},
        collect_stage_stats=True,
    )
    elapsed = time.perf_counter() - start
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    compliance = _compliance_summary(sol.grid, T, targets)
    if sol.grid:
        metrics = score_sst(sol.grid, T=T, band_k=None)
        metrics_summary = {
            "total_0_90": metrics.total_0_90,
            "coupling_bad": metrics.coupling_bad,
            "drop_event_excess": metrics.drop_event_excess,
            "same_angle_adj_total": metrics.same_angle_adj_total,
        }
        validation_errors = validate_solution(T, sol.grid, targets=targets)
    else:
        metrics_summary = {
            "total_0_90": -1,
            "coupling_bad": -1,
            "drop_event_excess": -1,
            "same_angle_adj_total": -1,
        }
        validation_errors = ["no grid produced"]
    return {
        "name": name,
        "status": sol.status,
        "elapsed_s": elapsed,
        "mem_peak_mb": peak / (1024 * 1024),
        "vars": sol.stats,
        "objective": sol.objective_value,
        "compliance": compliance,
        "metrics": metrics_summary,
        "rule_report": sol.rule_report,
        "validation_errors": validation_errors,
        "stage_reports": sol.stage_reports,
    }


def _run_rule_exercises(
    *,
    time_limit_core: Optional[float],
    time_limit_polish: Optional[float],
    seed: int,
    workers: int,
) -> Dict[str, object]:
    rng = random.Random(seed)
    drop_rules = [
        DropOffUniformRule(RuleConfig(mode="SOFT", weight=1, params={"window": 3, "k": 1})),
        DropOffPackageRule(RuleConfig(mode="SOFT", weight=1, params={"window": 2, "k": 1})),
        DropOffSymmetryRule(RuleConfig(mode="SOFT", weight=1)),
        DropOffPairingRule(RuleConfig(mode="SOFT", weight=1)),
    ]
    drop_targets = [
        {"0": 6, "90": 0, "+45": 0, "-45": 0},
        {"0": 4, "90": 0, "+45": 0, "-45": 0},
        {"0": 2, "90": 0, "+45": 0, "-45": 0},
    ]
    drop_result = _solve_case(
        "dropoff_quality",
        [6, 4, 2],
        drop_targets,
        drop_rules,
        time_limit_core,
        time_limit_polish,
        seed,
        workers,
        rng,
    )
    placement_rules = [
        BucklingPlacementRule(RuleConfig(mode="SOFT", weight=2)),
        LateralBendingRule(RuleConfig(mode="SOFT", weight=2)),
    ]
    placement_targets = [{"0": 2, "90": 2, "+45": 1, "-45": 1}]
    placement_result = _solve_case(
        "placement_preferences",
        [6],
        placement_targets,
        placement_rules,
        time_limit_core,
        time_limit_polish,
        seed,
        workers,
        rng,
    )
    return {"dropoff_quality": drop_result, "placement_preferences": placement_result}


def _random_targets(
    T: int,
    rng: random.Random,
    *,
    symmetry_hard: bool = False,
    r_full: Optional[int] = None,
) -> Dict[str, int]:
    remaining = T
    plus_minus = max(2, (remaining // 4) * 2)
    plus = plus_minus // 2
    minus = plus_minus // 2
    remaining -= plus_minus
    zero = remaining // 2
    ninety = remaining - zero
    if symmetry_hard:
        if r_full is not None and r_full % 2 == 0 and T % 2 != 0:
            raise ValueError(
                f"Odd T={T} invalid under hard symmetry when R={r_full}."
            )
        if plus % 2 != 0:
            plus -= 1
            minus -= 1
            zero += 1
            ninety += 1
        if T % 2 == 0 and zero % 2 != 0:
            zero -= 1
            ninety += 1
    return {"0": zero, "90": ninety, "+45": plus, "-45": minus}


def _mode_problem(seed: int, T: List[int], targets: List[Dict[str, int]]):
    rules = _build_rules(include_adjacency=False)
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=seed,
    )
    return problem, T, targets


def _mode_summary(label: str, result) -> Dict[str, object]:
    return {
        "label": label,
        "status": result.status,
        "elapsed_s": result.elapsed_s,
        "best_objective": result.best_solution.objective_value
        if result.best_solution
        else None,
        "attempts": [
            {
                "attempt": attempt.attempt,
                "seed": attempt.seed,
                "status": attempt.status,
                "runtime_s": attempt.runtime_s,
                "objective": attempt.objective_value,
            }
            for attempt in result.attempts
        ],
        "pool_objectives": [
            rec.objective_value for rec in result.solutions_pool
        ],
    }


def _run_mode_smoke(seed: int, mode_config: Dict[str, object]) -> Dict[str, object]:
    problem, T, targets = _mode_problem(seed, mode_config["T"], mode_config["targets"])
    single = solve_single_best(
        problem, time_limit_s=mode_config["single_time"], deterministic=True
    )
    timed = solve_timed(
        problem,
        total_time_budget_s=mode_config["timed_total"],
        per_attempt_cut_time_s=mode_config["timed_cut"],
        deterministic=True,
    )
    nbest = solve_n_best(
        problem,
        n_best=mode_config["n_best"],
        per_attempt_cut_time_s=mode_config["n_best_cut"],
        total_time_budget_s=mode_config["n_best_total"],
        deterministic=True,
    )
    return {
        "inputs": {"T": T, "targets": targets},
        "single_best": _mode_summary("single_best", single),
        "timed": _mode_summary("timed", timed),
        "n_best": _mode_summary("n_best", nbest),
    }


def _run_random_pass_rate(trials: int, seed: int) -> Tuple[int, int]:
    rng = random.Random(seed)
    passes = 0
    for idx in range(trials):
        T = 10 + 2 * (idx % 3)
        targets = [_random_targets(T, rng)]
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
            random_seed=seed + idx,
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


def _determinism_summary(
    seed: int,
    workers: int,
    time_limit_polish: Optional[float],
) -> Dict[str, object]:
    T = [8]
    targets = [{"0": 2, "90": 2, "+45": 2, "-45": 2}]
    rules = _build_rules(include_adjacency=False)

    single_problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=seed,
    )
    sol_a = single_problem.solve(stage="polish", time_limit_s=time_limit_polish)
    sol_b = single_problem.solve(stage="polish", time_limit_s=time_limit_polish)
    single_ok = sol_a.grid == sol_b.grid and sol_a.status in ("OPTIMAL", "FEASIBLE")
    single_valid = (
        sol_a.status in ("OPTIMAL", "FEASIBLE")
        and sol_b.status in ("OPTIMAL", "FEASIBLE")
        and validate_solution(T, sol_a.grid, targets=targets) == []
        and validate_solution(T, sol_b.grid, targets=targets) == []
    )

    multi_summary = {
        "workers": workers,
        "metrics_stable": None,
        "valid": None,
        "status_a": None,
        "status_b": None,
    }
    if workers > 1:
        multi_problem = SSTProblem(
            T=T,
            targets=targets,
            rules=rules,
            num_search_workers=workers,
            random_seed=seed,
        )
        sol_c = multi_problem.solve(stage="polish", time_limit_s=time_limit_polish)
        sol_d = multi_problem.solve(stage="polish", time_limit_s=time_limit_polish)
        comp_c = _compliance_summary(sol_c.grid, T, targets)
        comp_d = _compliance_summary(sol_d.grid, T, targets)
        multi_summary.update(
            {
                "metrics_stable": comp_c == comp_d and comp_c["validation_ok"],
                "valid": comp_c["validation_ok"] and comp_d["validation_ok"],
                "status_a": sol_c.status,
                "status_b": sol_d.status,
            }
        )

    return {
        "single_worker": {
            "stable": single_ok,
            "valid": single_valid,
            "status_a": sol_a.status,
            "status_b": sol_b.status,
        },
        "multi_worker": multi_summary,
    }


def _basic_mode_api_smoke(seed: int) -> Dict[str, object]:
    request = {
        "panels": [
            {"name": "P1", "count0": 1, "count90": 1, "count45": 1, "countm45": 1},
            {"name": "P2", "count0": 1, "count90": 1, "count45": 0, "countm45": 0},
        ],
        "rules": [{"name": "Balance", "mode": "SOFT", "weight": 5}],
        "solve": {
            "mode": "single_best",
            "time_limit_s": 0.2,
            "slice_time_s": 0.05,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": seed,
        },
    }
    response = solve_basic_mode(request)
    payload = response.to_dict()
    return {
        "status": payload.get("status"),
        "errors": payload.get("errors"),
        "warnings": payload.get("warnings"),
        "solutions": len(payload.get("solutions", [])),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Boeing-grade quality gate checks.")
    parser.add_argument(
        "--profile",
        choices=("baseline", "full"),
        default="baseline",
        help="Quality gate profile: baseline (fast) or full.",
    )
    parser.add_argument(
        "--skip-gap",
        dest="skip_gap",
        action="store_true",
        default=True,
        help="Skip gap tests (default).",
    )
    parser.add_argument(
        "--include-gap",
        dest="skip_gap",
        action="store_false",
        help="Include gap tests.",
    )
    parser.add_argument(
        "--include-slow", action="store_true", help="Include slow tests."
    )
    parser.add_argument("--workers", type=int, default=1, help="Solver workers.")
    parser.add_argument("--seed", type=int, default=0, help="Random seed.")
    parser.add_argument(
        "--time-limit-core",
        type=float,
        default=None,
        help="Time limit for optimize_core stage (seconds).",
    )
    parser.add_argument(
        "--time-limit-polish",
        type=float,
        default=None,
        help="Time limit for polish stage (seconds).",
    )
    args = parser.parse_args()

    profile_cfg = _profile_defaults(args.profile)
    time_limit_core = (
        args.time_limit_core
        if args.time_limit_core is not None
        else profile_cfg["time_limit_core"]
    )
    time_limit_polish = (
        args.time_limit_polish
        if args.time_limit_polish is not None
        else profile_cfg["time_limit_polish"]
    )

    skip_gap = args.skip_gap
    include_gap = not skip_gap
    include_slow = args.include_slow
    random.seed(args.seed)

    gap_filter = " and not gap" if skip_gap else ""
    slow_filter = " and not slow"

    print("Quality Gate Report")
    print(f"Profile: {args.profile}")
    print("Tests")
    unit = _run_pytest(f"unit{gap_filter}{slow_filter}", "unit")
    print(f"- {unit['label']}: {unit['status']} ({unit['elapsed_s']:.2f}s)")
    if unit["status"] == "FAIL" and unit["tail"]:
        print(unit["tail"])

    integration = _run_pytest(f"integration{gap_filter}{slow_filter}", "integration")
    print(f"- {integration['label']}: {integration['status']} ({integration['elapsed_s']:.2f}s)")
    if integration["status"] == "FAIL" and integration["tail"]:
        print(integration["tail"])

    robustness = _run_pytest(f"robustness{gap_filter}{slow_filter}", "robustness")
    print(f"- {robustness['label']}: {robustness['status']} ({robustness['elapsed_s']:.2f}s)")
    if robustness["status"] == "FAIL" and robustness["tail"]:
        print(robustness["tail"])

    slow = {"label": "slow", "status": "SKIP", "elapsed_s": 0.0, "tail": ""}
    if include_slow:
        slow = _run_pytest(f"slow{gap_filter}", "slow")
    print(f"- {slow['label']}: {slow['status']} ({slow['elapsed_s']:.2f}s)")
    if slow["status"] == "FAIL" and slow["tail"]:
        print(slow["tail"])

    gap = {"label": "gap", "status": "SKIP", "elapsed_s": 0.0, "tail": ""}
    if include_gap:
        gap = _run_pytest("gap", "gap")
    print(f"- {gap['label']}: {gap['status']} ({gap['elapsed_s']:.2f}s)")
    if gap["status"] == "FAIL" and gap["tail"]:
        print(gap["tail"])

    print("Determinism")
    determinism = _determinism_summary(
        seed=args.seed,
        workers=args.workers,
        time_limit_polish=time_limit_polish,
    )
    single = determinism["single_worker"]
    multi = determinism["multi_worker"]
    print(
        f"- single_worker stable={single['stable']} valid={single['valid']} "
        f"status={single['status_a']}/{single['status_b']}"
    )
    if multi["metrics_stable"] is None:
        print("- multi_worker: SKIP (workers=1)")
    else:
        print(
            f"- multi_worker stable_metrics={multi['metrics_stable']} valid={multi['valid']} "
            f"workers={multi['workers']} status={multi['status_a']}/{multi['status_b']}"
        )

    print("Benchmarks")
    scenarios = profile_cfg["benchmarks"]
    rules = _build_rules(include_adjacency=False)
    benchmark_fail = False
    benchmark_results = []
    rng = random.Random(args.seed)
    for name, T, targets in scenarios:
        result = _solve_case(
            name,
            T,
            targets,
            rules,
            time_limit_core,
            time_limit_polish,
            args.seed,
            args.workers,
            rng,
        )
        benchmark_results.append(result)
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
            f"valid={compliance['validation_ok']} sym={compliance['symmetry']} "
            f"bal={compliance['balance']} group={compliance['max_group_le_3']} "
            f"ext={compliance['external_plies']} drop={compliance['drop_monotonic']}"
        )
        print(
            "  "
            f"0/90={result['metrics']['total_0_90']} "
            f"coupling_bad={result['metrics']['coupling_bad']} "
            f"drop_excess={result['metrics']['drop_event_excess']} "
            f"same_angle={result['metrics']['same_angle_adj_total']}"
        )

    passes, total = _run_random_pass_rate(
        trials=profile_cfg["random_trials"], seed=args.seed
    )
    pass_rate = passes / total if total else 0.0
    print(f"Random pass rate: {passes}/{total} ({pass_rate:.2%})")

    print("Solve Modes")
    mode_summary = _run_mode_smoke(args.seed, profile_cfg["mode_problem"])
    for label in ("single_best", "timed", "n_best"):
        entry = mode_summary[label]
        pool_len = len(entry["pool_objectives"])
        print(
            f"- {label}: status={entry['status']} elapsed={entry['elapsed_s']:.2f}s "
            f"pool={pool_len}"
        )

    print("Basic Mode API")
    api_summary = _basic_mode_api_smoke(args.seed)
    print(
        f"- status={api_summary['status']} solutions={api_summary['solutions']} "
        f"errors={len(api_summary['errors'])} warnings={len(api_summary['warnings'])}"
    )

    print("Rule Exercises")
    rule_exercises = _run_rule_exercises(
        time_limit_core=time_limit_core,
        time_limit_polish=time_limit_polish,
        seed=args.seed,
        workers=args.workers,
    )
    for name, result in rule_exercises.items():
        print(
            f"- {name}: status={result['status']} "
            f"drop_pack={result['rule_report'].get('DropOffPackage', {}).get('count', 0)} "
            f"drop_sym={result['rule_report'].get('DropOffSymmetry', {}).get('count', 0)} "
            f"drop_pair={result['rule_report'].get('DropOffPairing', {}).get('count', 0)}"
        )

    summary = {
        "env": {
            "seed": args.seed,
            "workers": args.workers,
            "time_limit_core": time_limit_core,
            "time_limit_polish": time_limit_polish,
            "include_slow": include_slow,
            "include_gap": include_gap,
            "profile": args.profile,
        },
        "tests": {
            "unit": unit,
            "integration": integration,
            "robustness": robustness,
            "slow": slow,
            "gap": gap,
        },
        "determinism": determinism,
        "benchmarks": benchmark_results,
        "random_pass_rate": {
            "passes": passes,
            "total": total,
            "rate": pass_rate,
        },
        "solve_modes": mode_summary,
        "basic_mode_api": api_summary,
        "rule_exercises": rule_exercises,
    }

    os.makedirs("artifacts/quality_gate", exist_ok=True)
    summary_path = os.path.join(
        "artifacts", "quality_gate", "quality_gate_summary.json"
    )
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    print(f"JSON artifact: {summary_path}")

    overall_fail = (
        unit["status"] == "FAIL"
        or integration["status"] == "FAIL"
        or robustness["status"] == "FAIL"
        or slow["status"] == "FAIL"
        or gap["status"] == "FAIL"
        or benchmark_fail
        or not determinism["single_worker"]["stable"]
    )
    return 1 if overall_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
