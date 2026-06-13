from __future__ import annotations

import argparse
import json
import math
import os
import random
import subprocess
import sys
import time
import tracemalloc
from typing import Dict, List, Optional, Tuple

ROOT_DIR = os.path.dirname(os.path.dirname(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from sst_cp_sat import (  # noqa: E402
    BalanceRule,
    BucklingPlacementRule,
    DropOffPackageRule,
    DropOffPairingRule,
    DropOffSymmetryRule,
    DropOffUniformRule,
    ExternalPliesRule,
    GeneralDisorientationRule,
    LateralBendingRule,
    MaxGroupingRule,
    NoSurfaceDropRule,
    OrientationPercentageRule,
    RuleConfig,
    SSTProblem,
    SymmetryRule,
    validate_solution,
)
from sst.solve.engine import solve_n_best, solve_single_best, solve_timed  # noqa: E402
from sst_scoring import score_sst  # noqa: E402
from sst.scoring.dropoff import drop_quality_metrics  # noqa: E402
from sst.api.basic_mode_service import solve_basic_mode  # noqa: E402
from sst.scoring.compliance import disorientation_ok, surface_plies_ok  # noqa: E402


def _profile_defaults(profile: str) -> Dict[str, object]:
    if profile == "baseline":
        return {
            "time_limit_feasible": 0.2,
            "time_limit_core": 0.2,
            "time_limit_polish": 0.3,
            "max_benchmark_seconds": 5.0,
            "random_trials": 3,
            "random_time_limit": 0.2,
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
    if profile == "full":
        return {
            "time_limit_feasible": 60.0,
            "time_limit_core": 1.0,
            "time_limit_polish": 1.5,
            "max_benchmark_seconds": 90.0,
            "random_trials": 6,
            "random_time_limit": 1.0,
            "benchmarks": [
                ("small", [58, 52, 46], None),
                ("medium", [80] + [70] * 4, None),
            ],
            "mode_problem": {
                "T": [12],
                "targets": [
                    {"0": 2, "90": 2, "+45": 4, "-45": 4},
                ],
                "single_time": 5.0,
                "timed_total": 12.0,
                "timed_cut": 5.0,
                "n_best": 2,
                "n_best_total": 15.0,
                "n_best_cut": 5.0,
            },
        }
    if profile == "extreme":
        return {
            "time_limit_feasible": 600.0,
            "time_limit_core": 60.0,
            "time_limit_polish": 120.0,
            "max_benchmark_seconds": 1800.0,
            "random_trials": 6,
            "random_time_limit": 2.0,
            "benchmarks": [
                ("small", [58, 52, 46], None),
                ("medium", [120] + [110] * 9, None),
                ("large", [220] + [200] * 99, None),
            ],
            "mode_problem": {
                "T": [12],
                "targets": [
                    {"0": 2, "90": 2, "+45": 4, "-45": 4},
                ],
                "single_time": 10.0,
                "timed_total": 20.0,
                "timed_cut": 8.0,
                "n_best": 3,
                "n_best_total": 25.0,
                "n_best_cut": 8.0,
            },
        }
    raise ValueError(f"Unknown profile: {profile}")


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
        active_rows = [r for r in range(R) if grid[r][p] != "DROP"]
        if len(active_rows) < 2:
            return False
        a = grid[active_rows[0]][p]
        b = grid[active_rows[1]][p]
        if not ((a == "+45" and b == "-45") or (a == "-45" and b == "+45")):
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
            raise ValueError(
                "No flexible angles available to allocate remaining counts."
            )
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
        ExternalPliesRule(
            RuleConfig(
                mode="HARD",
                params={"n_surface_plies": 2, "allowed_orders": ["+45/-45", "-45/+45"]},
            )
        ),
        OrientationPercentageRule(
            RuleConfig(
                mode="HARD",
                params={
                    "min_pct": 0.08,
                    "max_pct": 0.67,
                    "special_max_pct": {"0": 0.8},
                },
            )
        ),
    ]
    if include_adjacency:
        rules = [
            SymmetryRule(RuleConfig(mode="HARD")),
            BalanceRule(RuleConfig(mode="HARD")),
            MaxGroupingRule(RuleConfig(mode="HARD", params={"max_group": 3})),
            ExternalPliesRule(
                RuleConfig(
                    mode="HARD",
                    params={
                        "n_surface_plies": 2,
                        "both_surfaces": True,
                        "allowed_orders": ["+45/-45", "-45/+45"],
                    },
                )
            ),
            NoSurfaceDropRule(
                RuleConfig(mode="HARD", params={"n_surface": 2, "profile": "linear"})
            ),
            GeneralDisorientationRule(
                RuleConfig(mode="SOFT", weight=200, params={"max_delta_deg": 45})
            ),
            OrientationPercentageRule(
                RuleConfig(
                    mode="HARD",
                    params={
                        "min_pct": 0.08,
                        "max_pct": 0.67,
                        "special_max_pct": {"0": 0.8},
                    },
                )
            ),
        ]
    return rules


def _has_hard_rule(rules: List[object], rule_type: object) -> bool:
    for rule in rules:
        if (
            isinstance(rule, rule_type)
            and rule.config.enabled
            and rule.config.mode.upper() == "HARD"
        ):
            return True
    return False


def _pct_to_fraction(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    if value > 1.0:
        return value / 100.0
    return float(value)


def _normalize_angle_key(value: object) -> Optional[str]:
    if isinstance(value, (int, float)):
        if value == 0:
            return "0"
        if value == 90:
            return "90"
        if value == 45:
            return "pm"
        if value == -45:
            return "pm"
        if value in (0, 1, 2, 3):
            if value == 0:
                return "0"
            if value == 1:
                return "90"
            return "pm"
    text = str(value).strip().upper()
    if text in ("0", "0°"):
        return "0"
    if text in ("90", "90°"):
        return "90"
    if text == "45":
        return "pm"
    if text in (
        "+/-45",
        "+/-45°",
        "±45",
        "±45°",
        "+45/-45",
        "-45/+45",
        "45+(-45)",
        "(45+(-45))",
        "PM45",
        "+45",
        "-45",
        "+45°",
        "-45°",
        "45°",
    ):
        return "pm"
    return None


def _orientation_bounds_for_panel(
    T: int, rules: List[object], *, symmetry_hard: bool, balance_hard: bool
) -> Dict[str, Tuple[int, int]]:
    min_pct = None
    max_pct = None
    special_max: Dict[str, float] = {}
    for rule in rules:
        if not isinstance(rule, OrientationPercentageRule):
            continue
        if not rule.config.enabled or rule.config.mode.upper() != "HARD":
            continue
        params = rule.config.params or {}
        min_pct = _pct_to_fraction(params.get("min_pct"))
        max_pct = _pct_to_fraction(params.get("max_pct"))
        special_raw = params.get("special_max_pct", {}) or {}
        for key, value in special_raw.items():
            angle_key = _normalize_angle_key(key)
            if angle_key is None:
                continue
            value_pct = _pct_to_fraction(value)
            if value_pct is None:
                continue
            prev = special_max.get(angle_key)
            if prev is None or value_pct < prev:
                special_max[angle_key] = value_pct
        break

    bounds: Dict[str, Tuple[int, int]] = {}
    for group in ("0", "90", "pm"):
        min_count = int(math.ceil(min_pct * T)) if min_pct is not None else 0
        max_pct_group = special_max.get(group, max_pct)
        max_count = (
            int(math.floor(max_pct_group * T)) if max_pct_group is not None else T
        )
        if symmetry_hard:
            if group in ("0", "90"):
                if min_count % 2 != 0:
                    min_count += 1
                if max_count % 2 != 0:
                    max_count -= 1
            elif balance_hard:
                if min_count % 4 != 0:
                    min_count += 4 - (min_count % 4)
                max_count -= max_count % 4
            else:
                if min_count % 2 != 0:
                    min_count += 1
                if max_count % 2 != 0:
                    max_count -= 1
        if max_count < min_count:
            raise ValueError("Orientation percentage bounds infeasible.")
        if group in ("0", "90"):
            bounds[group] = (min_count // 2, max_count // 2)
        elif balance_hard:
            bounds[group] = (min_count // 4, max_count // 4)
        else:
            bounds[group] = (min_count // 2, max_count // 2)
    return bounds


def _solve_checkpoint_counts(
    checkpoints: List[int],
    bounds_by_checkpoint: Dict[int, Dict[str, Tuple[int, int]]],
) -> Optional[List[Tuple[int, int, int, int]]]:
    memo = set()

    def dfs(
        idx: int,
        prev0: int,
        prev90: int,
        prevpm: int,
        prev_single: Optional[str],
    ) -> Optional[List[Tuple[int, int, int, int]]]:
        key = (idx, prev0, prev90, prevpm, prev_single)
        if key in memo:
            return None
        if idx >= len(checkpoints):
            return []
        k = checkpoints[idx]
        prev_k = checkpoints[idx - 1] if idx > 0 else 0
        bounds = bounds_by_checkpoint[k]
        min0 = max(prev0, bounds["0"][0])
        max0 = bounds["0"][1]
        min90 = max(prev90, bounds["90"][0])
        max90 = bounds["90"][1]
        minpm = max(prevpm, bounds["pm"][0])
        maxpm = bounds["pm"][1]
        if idx == 0:
            minpm = max(minpm, 1)
        if max0 < min0 or max90 < min90 or maxpm < minpm:
            memo.add(key)
            return None
        seg_len = k - prev_k
        for pm in range(maxpm, minpm - 1, -1):
            for c0 in range(max0, min0 - 1, -1):
                c90 = k - c0 - 2 * pm
                if c90 < min90 or c90 > max90:
                    continue
                d0 = c0 - prev0
                d90 = c90 - prev90
                dpm = pm - prevpm
                if d0 < 0 or d90 < 0 or dpm < 0:
                    continue
                if d0 + d90 + 2 * dpm != seg_len:
                    continue
                next_single = None
                if seg_len == 1:
                    if dpm != 0:
                        continue
                    if d0 == 1 and d90 == 0:
                        next_single = "0"
                    elif d90 == 1 and d0 == 0:
                        next_single = "90"
                    else:
                        continue
                    if prev_single is not None and next_single == prev_single:
                        continue
                res = dfs(idx + 1, c0, c90, pm, next_single)
                if res is not None:
                    return [(k, c0, c90, pm)] + res
        memo.add(key)
        return None

    return dfs(0, 0, 0, 0, None)


def _max_run(seq: List[str]) -> int:
    if not seq:
        return 0
    run = 1
    max_run = 1
    for idx in range(1, len(seq)):
        if seq[idx] == seq[idx - 1]:
            run += 1
        else:
            run = 1
        if run > max_run:
            max_run = run
    return max_run


def _build_segment(
    counts: Dict[str, int],
    last_symbol: Optional[str],
    last_run: int,
    *,
    force_pair: bool,
) -> Optional[Tuple[List[str], Optional[str], int]]:
    segment: List[str] = []

    def append(sym: str) -> None:
        nonlocal last_symbol, last_run
        if sym == last_symbol:
            last_run += 1
        else:
            last_symbol = sym
            last_run = 1
        segment.append(sym)
        counts[sym] -= 1

    if force_pair:
        if counts.get("+45", 0) <= 0 or counts.get("-45", 0) <= 0:
            return None
        if last_symbol == "+45":
            first, second = "-45", "+45"
        elif last_symbol == "-45":
            first, second = "+45", "-45"
        else:
            first, second = "+45", "-45"
        append(first)
        append(second)

    remaining = sum(counts.values())
    order = ["+45", "-45", "0", "90"]
    while remaining > 0:
        candidates = []
        for sym in order:
            if counts.get(sym, 0) <= 0:
                continue
            if sym == last_symbol and last_run >= 3:
                continue
            candidates.append(sym)
        if not candidates:
            candidates = [sym for sym in order if counts.get(sym, 0) > 0]
        candidates.sort(key=lambda s: (-counts[s], order.index(s)))
        append(candidates[0])
        remaining -= 1
    return segment, last_symbol, last_run


def _fix_trailing_run_within_segment(
    seq: List[str],
    segment_start: int,
) -> List[str]:
    if len(seq) < 2 or seq[-1] != seq[-2]:
        return seq
    for i in range(max(segment_start, 2), len(seq) - 1):
        if seq[i] == seq[-1]:
            continue
        seq[i], seq[-1] = seq[-1], seq[i]
        if seq[-1] != seq[-2] and _max_run(seq) <= 3:
            return seq
        seq[i], seq[-1] = seq[-1], seq[i]
    return seq


def _generate_feasible_targets(
    T: List[int], rules: List[object]
) -> Tuple[Optional[List[Dict[str, int]]], Optional[List[List[str]]]]:
    if not T:
        return None, None
    if any(t % 2 != 0 for t in T):
        return None, None
    if not _has_hard_rule(rules, SymmetryRule):
        return None, None
    if not _has_hard_rule(rules, BalanceRule):
        return None, None
    R_full = max(T)
    if R_full % 2 != 0:
        return None, None
    R_model = R_full // 2
    checkpoints = sorted({t // 2 for t in T if t > 0})
    bounds_by_checkpoint: Dict[int, Dict[str, Tuple[int, int]]] = {}
    try:
        for t in T:
            k = t // 2
            bounds_by_checkpoint[k] = _orientation_bounds_for_panel(
                t,
                rules,
                symmetry_hard=True,
                balance_hard=True,
            )
    except ValueError:
        return None, None

    counts_by_checkpoint = _solve_checkpoint_counts(checkpoints, bounds_by_checkpoint)
    if counts_by_checkpoint is None:
        return None, None

    sequence: List[str] = []
    last_symbol: Optional[str] = None
    last_run = 0
    prev_k = 0
    prev0 = 0
    prev90 = 0
    prevpm = 0
    segment_start = 0
    for idx, (k, c0, c90, cpm) in enumerate(counts_by_checkpoint):
        seg_len = k - prev_k
        d0 = c0 - prev0
        d90 = c90 - prev90
        dpm = cpm - prevpm
        if d0 < 0 or d90 < 0 or dpm < 0:
            return None, None
        if d0 + d90 + 2 * dpm != seg_len:
            return None, None
        counts = {"0": d0, "90": d90, "+45": dpm, "-45": dpm}
        force_pair = idx == 0
        built = _build_segment(counts, last_symbol, last_run, force_pair=force_pair)
        if built is None:
            return None, None
        segment, last_symbol, last_run = built
        sequence.extend(segment)
        prev_k = k
        prev0 = c0
        prev90 = c90
        prevpm = cpm
        segment_start = len(sequence) - len(segment)

    if len(sequence) != R_model:
        return None, None
    sequence = _fix_trailing_run_within_segment(sequence, segment_start)

    P = len(T)
    k_values = [t // 2 for t in T]
    row_map = [r if r < R_model else R_full - 1 - r for r in range(R_full)]
    grid: List[List[str]] = []
    for r_full in range(R_full):
        r_model = row_map[r_full]
        angle = sequence[r_model]
        row = []
        for p in range(P):
            row.append(angle if r_model < k_values[p] else "DROP")
        grid.append(row)
    targets: List[Dict[str, int]] = []
    for p in range(P):
        counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
        for r in range(R_full):
            val = grid[r][p]
            if val in counts:
                counts[val] += 1
        targets.append(counts)
    return targets, grid


def _compliance_summary(
    grid: List[List[str]],
    T: List[int],
    targets: Optional[List[Dict[str, int]]],
    *,
    enforce_surface_plies: bool,
    enforce_disorientation: bool,
) -> Dict[str, bool]:
    if not grid:
        return {
            "validation_ok": False,
            "symmetry": False,
            "balance": False,
            "max_group_le_3": False,
            "external_plies": False,
            "surface_plies": False if enforce_surface_plies else True,
            "disorientation_ok": False if enforce_disorientation else True,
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
        "surface_plies": surface_plies_ok(
            grid,
            n_surface=2,
            both_surfaces=True,
            require_no_drop=True,
            allowed_orders={"+45/-45", "-45/+45"},
        )
        if enforce_surface_plies
        else True,
        "disorientation_ok": disorientation_ok(grid, max_delta=45)
        if enforce_disorientation
        else True,
        "drop_monotonic": _drop_monotonic(grid),
        "targets_exact": _counts_match_targets(grid, targets),
    }


def _cap_time_limits(
    time_limit_feasible: Optional[float],
    time_limit_core: Optional[float],
    time_limit_polish: Optional[float],
    max_seconds: Optional[float],
) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    if max_seconds is None:
        return time_limit_feasible, time_limit_core, time_limit_polish
    feasible = time_limit_feasible or 0.0
    core = time_limit_core or 0.0
    polish = time_limit_polish or 0.0
    total = feasible + core + polish
    if total <= 0.0:
        return time_limit_feasible, time_limit_core, time_limit_polish
    if total <= max_seconds:
        return time_limit_feasible, time_limit_core, time_limit_polish
    scale = max_seconds / total
    return feasible * scale, core * scale, polish * scale


def _solve_case(
    name: str,
    T: List[int],
    targets: Optional[List[Dict[str, int]]],
    rules: List[object],
    time_limit_feasible: Optional[float],
    time_limit_core: Optional[float],
    time_limit_polish: Optional[float],
    seed: int,
    workers: int,
    rng: random.Random,
    *,
    enforce_surface_plies: bool,
    enforce_disorientation: bool,
) -> Dict[str, object]:
    tracemalloc.start()
    start = time.perf_counter()
    symmetry_hard = any(
        isinstance(rule, SymmetryRule)
        and rule.config.enabled
        and rule.config.mode.upper() == "HARD"
        for rule in rules
    )
    hint = None
    if targets is None:
        auto_targets, hint_grid = _generate_feasible_targets(T, rules)
        if auto_targets is not None:
            targets = auto_targets
            if hint_grid is not None:
                hint = {"grid": hint_grid}
    targets = _normalize_targets(T, targets, rng, symmetry_hard=symmetry_hard)
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=workers,
        random_seed=seed,
    )
    if time_limit_feasible is None:
        time_limit_feasible = time_limit_core
    sol = problem.solve_staged(
        time_limits={
            "feasible": time_limit_feasible,
            "optimize_core": time_limit_core,
            "polish": time_limit_polish,
        },
        hints=hint,
        collect_stage_stats=True,
    )
    elapsed = time.perf_counter() - start
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    hard_surface = _has_hard_rule(rules, ExternalPliesRule) or _has_hard_rule(
        rules, NoSurfaceDropRule
    )
    hard_disorient = _has_hard_rule(rules, GeneralDisorientationRule)
    enforce_surface_plies = enforce_surface_plies and hard_surface
    enforce_disorientation = enforce_disorientation and hard_disorient

    compliance = _compliance_summary(
        sol.grid,
        T,
        targets,
        enforce_surface_plies=enforce_surface_plies,
        enforce_disorientation=enforce_disorientation,
    )
    if sol.grid:
        metrics = score_sst(sol.grid, T=T, band_k=None)
        metrics_summary = {
            "total_0_90": metrics.total_0_90,
            "coupling_bad": metrics.coupling_bad,
            "drop_event_excess": metrics.drop_event_excess,
            "same_angle_adj_total": metrics.same_angle_adj_total,
        }
        drop_quality = drop_quality_metrics(sol.grid)
        totals = drop_quality.get("totals", {})
        metrics_summary.update(
            {
                "drop_adjacent_pairs": totals.get("adjacent_drop_pairs", 0),
                "drop_max_consecutive": totals.get("max_consecutive", 0),
                "drop_surface_count": totals.get("surface_drop_count", 0),
                "drop_valley_count": totals.get("valley_count", 0),
                "drop_valley_depth_total": totals.get("valley_depth_total", 0),
            }
        )
        validation_errors = validate_solution(T, sol.grid, targets=targets)
    else:
        metrics_summary = {
            "total_0_90": -1,
            "coupling_bad": -1,
            "drop_event_excess": -1,
            "same_angle_adj_total": -1,
            "drop_adjacent_pairs": -1,
            "drop_max_consecutive": -1,
            "drop_surface_count": -1,
            "drop_valley_count": -1,
            "drop_valley_depth_total": -1,
        }
        drop_quality = {"per_boundary": [], "totals": {}}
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
        "drop_quality": drop_quality,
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
        DropOffUniformRule(
            RuleConfig(mode="SOFT", weight=1, params={"window": 3, "k": 1})
        ),
        DropOffPackageRule(
            RuleConfig(mode="SOFT", weight=1, params={"window": 2, "k": 1})
        ),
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
        time_limit_core,
        time_limit_polish,
        seed,
        workers,
        rng,
        enforce_surface_plies=False,
        enforce_disorientation=False,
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
        time_limit_core,
        time_limit_polish,
        seed,
        workers,
        rng,
        enforce_surface_plies=False,
        enforce_disorientation=False,
    )
    return {"dropoff_quality": drop_result, "placement_preferences": placement_result}


def _surface_rules_benchmark(seed: int) -> Dict[str, object]:
    P = 10
    R = 60
    T = [R] * P

    def _targets_for_t(t: int) -> Dict[str, int]:
        quarter = t // 4
        return {
            "0": quarter,
            "90": quarter,
            "+45": quarter,
            "-45": t - 3 * quarter,
        }

    targets = [_targets_for_t(R) for _ in T]

    def _build_rules(ext_weight: int, drop_weight: int):
        return [
            ExternalPliesRule(
                RuleConfig(
                    mode="SOFT",
                    weight=ext_weight,
                    params={
                        "allowed_orders": ["+45/-45", "-45/+45"],
                        "n_surface_plies": 2,
                    },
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

    def _run_case(workers: int, deterministic: bool) -> Dict[str, object]:
        phase1_budget = 0.8
        phase2_budget = 3.2

        phase1_problem = SSTProblem(
            T=T,
            targets=targets,
            rules=_build_rules(0, 0),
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

        phase2_problem = SSTProblem(
            T=T,
            targets=targets,
            rules=_build_rules(5, 3),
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
        best = phase2.best_solution
        report = best.rule_report if best else {}
        return {
            "workers": workers,
            "deterministic": deterministic,
            "phase1_status": phase1.status,
            "phase1_elapsed_s": phase1.elapsed_s,
            "feasible_found": feasible_found,
            "first_solution_s": first_solution_s,
            "phase2_status": phase2.status,
            "phase2_elapsed_s": phase2.elapsed_s,
            "best_objective": best.objective_value if best else None,
            "solutions": len(phase2.solutions_pool),
            "rule_report": {
                "ExternalPlies": report.get("ExternalPlies"),
                "NoSurfaceDrop": report.get("NoSurfaceDrop"),
            },
        }

    return {
        "instance": {"P": len(T), "R": max(T), "T": T},
        "deterministic": _run_case(workers=1, deterministic=True),
        "speed": _run_case(workers=8, deterministic=False),
    }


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
            raise ValueError(f"Odd T={T} invalid under hard symmetry when R={r_full}.")
        if plus % 2 != 0:
            plus -= 1
            minus -= 1
            zero += 1
            ninety += 1
        if T % 2 == 0 and zero % 2 != 0:
            zero -= 1
            ninety += 1
    return {"0": zero, "90": ninety, "+45": plus, "-45": minus}


def _mode_problem(
    seed: int,
    T: List[int],
    targets: List[Dict[str, int]],
    *,
    include_adjacency: bool,
):
    rules = _build_rules(include_adjacency=include_adjacency)
    if include_adjacency:
        auto_targets, _ = _generate_feasible_targets(T, rules)
        if auto_targets is not None:
            targets = auto_targets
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
        "pool_objectives": [rec.objective_value for rec in result.solutions_pool],
    }


def _run_mode_smoke(
    seed: int, mode_config: Dict[str, object], *, include_adjacency: bool
) -> Dict[str, object]:
    problem, T, targets = _mode_problem(
        seed,
        mode_config["T"],
        mode_config["targets"],
        include_adjacency=include_adjacency,
    )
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


def _run_random_pass_rate(
    trials: int,
    seed: int,
    *,
    include_adjacency: bool,
    time_limit_s: float,
) -> Tuple[int, int]:
    rng = random.Random(seed)
    passes = 0
    for idx in range(trials):
        if include_adjacency:
            T = rng.choice([12, 16])
            rules = _build_rules(include_adjacency=True)
            auto_targets, hint_grid = _generate_feasible_targets([T], rules)
            if auto_targets is not None:
                targets = auto_targets
            elif T == 12:
                targets = [{"0": 2, "90": 2, "+45": 4, "-45": 4}]
            else:
                targets = [{"0": 4, "90": 4, "+45": 4, "-45": 4}]
        else:
            T = 10 + 2 * (idx % 3)
            targets = [
                _random_targets(
                    T,
                    rng,
                    symmetry_hard=False,
                    r_full=None,
                )
            ]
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
        hints = (
            {"grid": hint_grid} if include_adjacency and hint_grid is not None else None
        )
        sol = problem.solve(stage="polish", time_limit_s=time_limit_s, hints=hints)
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
    *,
    include_adjacency: bool,
) -> Dict[str, object]:
    if include_adjacency:
        T = [12]
        targets = [{"0": 2, "90": 2, "+45": 4, "-45": 4}]
    else:
        T = [8]
        targets = [{"0": 2, "90": 2, "+45": 2, "-45": 2}]
    rules = _build_rules(include_adjacency=include_adjacency)
    hint_grid = None
    if include_adjacency:
        auto_targets, hint_grid = _generate_feasible_targets(T, rules)
        if auto_targets is not None:
            targets = auto_targets

    single_problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=seed,
    )
    hints = {"grid": hint_grid} if hint_grid is not None else None
    sol_a = single_problem.solve(
        stage="polish", time_limit_s=time_limit_polish, hints=hints
    )
    sol_b = single_problem.solve(
        stage="polish", time_limit_s=time_limit_polish, hints=hints
    )
    single_feasible = sol_a.status in ("OPTIMAL", "FEASIBLE") and sol_b.status in (
        "OPTIMAL",
        "FEASIBLE",
    )
    single_ok = sol_a.grid == sol_b.grid and single_feasible
    single_valid = (
        single_feasible
        and validate_solution(T, sol_a.grid, targets=targets) == []
        and validate_solution(T, sol_b.grid, targets=targets) == []
    )
    single_skipped = False
    skip_reason = None
    if not single_feasible:
        single_skipped = True
        skip_reason = "determinism instance infeasible or unsolved"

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
        sol_c = multi_problem.solve(
            stage="polish", time_limit_s=time_limit_polish, hints=hints
        )
        sol_d = multi_problem.solve(
            stage="polish", time_limit_s=time_limit_polish, hints=hints
        )
        enforce_surface = include_adjacency and (
            _has_hard_rule(rules, ExternalPliesRule)
            or _has_hard_rule(rules, NoSurfaceDropRule)
        )
        enforce_disorient = include_adjacency and _has_hard_rule(
            rules, GeneralDisorientationRule
        )
        comp_c = _compliance_summary(
            sol_c.grid,
            T,
            targets,
            enforce_surface_plies=enforce_surface,
            enforce_disorientation=enforce_disorient,
        )
        comp_d = _compliance_summary(
            sol_d.grid,
            T,
            targets,
            enforce_surface_plies=enforce_surface,
            enforce_disorientation=enforce_disorient,
        )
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
            "skipped": single_skipped,
            "skip_reason": skip_reason,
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
        "drop_off": payload.get("solver", {}).get("drop_off"),
    }


def _dropoff_strategy_benchmark(seed: int) -> Dict[str, object]:
    panels = [10, 8, 6, 4, 2]
    angles = ["0", "90", "+45", "-45"]
    full_stack = (angles * ((max(panels) + 3) // 4))[: max(panels)]

    def _targets_for_t(t: int) -> Dict[str, int]:
        counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
        for val in full_stack[:t]:
            counts[val] += 1
        return counts

    request_base = {
        "panels": [
            {
                "name": f"P{idx + 1}",
                "count0": _targets_for_t(t)["0"],
                "count90": _targets_for_t(t)["90"],
                "count45": _targets_for_t(t)["+45"],
                "countm45": _targets_for_t(t)["-45"],
            }
            for idx, t in enumerate(panels)
        ],
        "rules": [],
        "solve": {
            "mode": "single_best",
            "time_limit_s": 0.5,
            "slice_time_s": 0.1,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": seed,
        },
    }

    strategies = ["FAST", "SAWTOOTH", "SAWTOOTH_ANGLE", "SAWTOOTH_CROSS"]
    results: Dict[str, object] = {}
    for strategy_id in strategies:
        request = dict(request_base)
        request["drop_off"] = {
            "enabled": True,
            "strategy_id": strategy_id,
            "weight": 10,
            "params": {"surface_guard_rows": 2},
        }
        start = time.perf_counter()
        response = solve_basic_mode(request).to_dict()
        elapsed = time.perf_counter() - start
        solutions = response.get("solutions", [])
        sol = solutions[0] if solutions else {}
        metrics = sol.get("metrics", {}).get("drop_quality", {})
        rule_report = sol.get("rule_report", {}).get("DropOffStrategy", {})
        notes = sol.get("notes", {})
        results[strategy_id] = {
            "status": response.get("status"),
            "elapsed_s": elapsed,
            "objective": sol.get("objective_value"),
            "drop_quality": metrics.get("totals", {}),
            "terms": {
                "package_terms": rule_report.get("package_terms", 0),
                "surface_terms": rule_report.get("surface_terms", 0),
                "sawtooth_terms": rule_report.get("sawtooth_terms", 0),
                "angle_sawtooth_terms": rule_report.get("angle_sawtooth_terms", 0),
            },
            "base_weight": {
                "raw": rule_report.get("base_weight_raw"),
                "effective": rule_report.get("base_weight_effective"),
            },
            "notes": notes,
            "warnings": response.get("warnings", []),
        }
    return results


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Boeing-grade quality gate checks."
    )
    parser.add_argument(
        "--profile",
        choices=("baseline", "full", "extreme"),
        default="baseline",
        help="Quality gate profile: baseline (fast), full (nightly), or extreme (weekly).",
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
    parser.add_argument(
        "--max-benchmark-seconds",
        type=float,
        default=None,
        help="Cap time spent per benchmark (seconds).",
    )
    args = parser.parse_args()

    profile_cfg = _profile_defaults(args.profile)
    time_limit_core = (
        args.time_limit_core
        if args.time_limit_core is not None
        else profile_cfg["time_limit_core"]
    )
    time_limit_feasible = (
        time_limit_core
        if args.time_limit_core is not None
        else profile_cfg.get("time_limit_feasible", time_limit_core)
    )
    time_limit_polish = (
        args.time_limit_polish
        if args.time_limit_polish is not None
        else profile_cfg["time_limit_polish"]
    )
    max_benchmark_seconds = (
        args.max_benchmark_seconds
        if args.max_benchmark_seconds is not None
        else profile_cfg.get("max_benchmark_seconds")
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
    print(
        f"- {integration['label']}: {integration['status']} ({integration['elapsed_s']:.2f}s)"
    )
    if integration["status"] == "FAIL" and integration["tail"]:
        print(integration["tail"])

    robustness = _run_pytest(f"robustness{gap_filter}{slow_filter}", "robustness")
    print(
        f"- {robustness['label']}: {robustness['status']} ({robustness['elapsed_s']:.2f}s)"
    )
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
    include_adjacency = args.profile in ("full", "extreme")
    determinism = _determinism_summary(
        seed=args.seed,
        workers=args.workers,
        time_limit_polish=time_limit_polish,
        include_adjacency=include_adjacency,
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
    if single.get("skipped"):
        print(f"- single_worker: SKIP ({single.get('skip_reason')})")

    print("Benchmarks")
    scenarios = profile_cfg["benchmarks"]
    rules = _build_rules(include_adjacency=include_adjacency)
    benchmark_fail = False
    benchmark_results = []
    rng = random.Random(args.seed)
    for name, T, targets in scenarios:
        cap_feasible, cap_core, cap_polish = _cap_time_limits(
            time_limit_feasible,
            time_limit_core,
            time_limit_polish,
            max_benchmark_seconds,
        )
        result = _solve_case(
            name,
            T,
            targets,
            rules,
            cap_feasible,
            cap_core,
            cap_polish,
            args.seed,
            args.workers,
            rng,
            enforce_surface_plies=include_adjacency,
            enforce_disorientation=include_adjacency,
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
            f"ext={compliance['external_plies']} "
            f"surf={compliance['surface_plies']} "
            f"disorient={compliance['disorientation_ok']} "
            f"drop={compliance['drop_monotonic']}"
        )
        print(
            "  "
            f"0/90={result['metrics']['total_0_90']} "
            f"coupling_bad={result['metrics']['coupling_bad']} "
            f"drop_excess={result['metrics']['drop_event_excess']} "
            f"same_angle={result['metrics']['same_angle_adj_total']}"
        )

    passes, total = _run_random_pass_rate(
        trials=profile_cfg["random_trials"],
        seed=args.seed,
        include_adjacency=include_adjacency,
        time_limit_s=profile_cfg.get("random_time_limit", 0.2),
    )
    min_passes = 1 if include_adjacency else 0
    random_fail = passes < min_passes
    pass_rate = passes / total if total else 0.0
    print(f"Random pass rate: {passes}/{total} ({pass_rate:.2%})")

    print("Solve Modes")
    mode_summary = _run_mode_smoke(
        args.seed, profile_cfg["mode_problem"], include_adjacency=include_adjacency
    )
    mode_fail = False
    if include_adjacency:
        for label in ("single_best", "timed", "n_best"):
            entry = mode_summary[label]
            pool_len = len(entry["pool_objectives"])
            if entry["status"] not in ("OPTIMAL", "FEASIBLE") or pool_len < 1:
                mode_fail = True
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

    print("Surface Rules Benchmark")
    surface_benchmark = _surface_rules_benchmark(seed=args.seed)
    det = surface_benchmark["deterministic"]
    spd = surface_benchmark["speed"]
    print(
        f"- deterministic: phase1={det['phase1_status']} "
        f"phase2={det['phase2_status']} "
        f"elapsed={det['phase2_elapsed_s']:.2f}s obj={det['best_objective']}"
    )
    print(
        f"- speed: phase1={spd['phase1_status']} "
        f"phase2={spd['phase2_status']} "
        f"elapsed={spd['phase2_elapsed_s']:.2f}s obj={spd['best_objective']}"
    )

    print("Drop-Off Strategy Benchmark")
    dropoff_benchmark = _dropoff_strategy_benchmark(seed=args.seed)
    for strategy_id, result in dropoff_benchmark.items():
        totals = result.get("drop_quality") or {}
        valleys = totals.get("valley_count", "N/A")
        angle_valleys = (
            totals.get("angle_valleys", {}).get("totals", {}).get("valley_count", "N/A")
        )
        print(
            f"- {strategy_id}: status={result['status']} "
            f"elapsed={result['elapsed_s']:.2f}s "
            f"obj={result.get('objective')} "
            f"valleys={valleys} angle_valleys={angle_valleys}"
        )

    summary = {
        "env": {
            "seed": args.seed,
            "workers": args.workers,
            "time_limit_feasible": time_limit_feasible,
            "time_limit_core": time_limit_core,
            "time_limit_polish": time_limit_polish,
            "max_benchmark_seconds": max_benchmark_seconds,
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
            "min_required": min_passes,
        },
        "solve_modes": mode_summary,
        "basic_mode_api": api_summary,
        "rule_exercises": rule_exercises,
        "surface_rules_benchmark": surface_benchmark,
        "dropoff_strategy_benchmark": dropoff_benchmark,
    }

    os.makedirs("artifacts/quality_gate", exist_ok=True)
    summary_path = os.path.join(
        "artifacts", "quality_gate", "quality_gate_summary.json"
    )
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    surface_path = os.path.join(
        "artifacts", "quality_gate", "surface_rules_benchmark.json"
    )
    with open(surface_path, "w", encoding="utf-8") as handle:
        json.dump(surface_benchmark, handle, indent=2)
    print(f"JSON artifact: {summary_path}")

    determinism_failed = (
        not determinism["single_worker"].get("skipped")
        and not determinism["single_worker"]["stable"]
    )
    overall_fail = (
        unit["status"] == "FAIL"
        or integration["status"] == "FAIL"
        or robustness["status"] == "FAIL"
        or slow["status"] == "FAIL"
        or gap["status"] == "FAIL"
        or benchmark_fail
        or determinism_failed
        or mode_fail
        or random_fail
    )
    return 1 if overall_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
