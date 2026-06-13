from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from sst_cp_sat import RuleConfig, SSTProblem  # noqa: E402
from sst.rules.same_angle_adjacency import SameAngleAdjacencyRule  # noqa: E402


ANGLES = ["0", "90", "+45", "-45"]
DEFAULT_OUT = os.path.join(
    ROOT, "artifacts", "bench_same_angle_adjacency", "bench_summary.json"
)


def _case_definitions() -> Dict[str, Dict[str, object]]:
    return {
        "small": {"T": [24, 20, 16], "band_k": 4},
        "medium": {"T": [80, 72, 64, 56, 48], "band_k": 6},
        "large": {
            "T": [160, 150, 140, 130, 120, 110, 100, 90],
            "band_k": 6,
        },
    }


def _build_angles(r_full: int, rng: random.Random) -> List[str]:
    if r_full <= 0:
        return []
    seq = []
    prev = None
    for _ in range(r_full):
        if prev is not None and rng.random() < 0.4:
            angle = prev
        else:
            angle = rng.choice(ANGLES)
        seq.append(angle)
        prev = angle
    return seq


def _build_active_rows(T: Sequence[int], r_full: int, rng: random.Random) -> List[set]:
    P = len(T)
    active_rows: List[set] = [set() for _ in range(P)]
    if P == 0 or r_full == 0:
        return active_rows
    active_rows[P - 1] = set(rng.sample(range(r_full), T[P - 1]))
    for p in range(P - 2, -1, -1):
        required = set(active_rows[p + 1])
        remaining = [r for r in range(r_full) if r not in required]
        needed = T[p] - len(required)
        if needed < 0:
            raise ValueError("T must be non-increasing across panels.")
        if needed > 0:
            required.update(rng.sample(remaining, needed))
        active_rows[p] = required
    return active_rows


def _targets_from_grid(grid: List[List[str]]) -> List[Dict[str, int]]:
    if not grid:
        return []
    P = len(grid[0])
    counts = [{angle: 0 for angle in ANGLES} for _ in range(P)]
    for row in grid:
        for p, val in enumerate(row):
            if val != "DROP":
                counts[p][val] += 1
    return counts


def _build_grid(
    T: Sequence[int], seed: int
) -> Tuple[List[List[str]], List[Dict[str, int]]]:
    r_full = max(T) if T else 0
    rng = random.Random(seed)
    angles = _build_angles(r_full, rng)
    active_rows = _build_active_rows(T, r_full, rng)
    grid: List[List[str]] = []
    for r in range(r_full):
        row = []
        for p in range(len(T)):
            row.append(angles[r] if r in active_rows[p] else "DROP")
        grid.append(row)
    targets = _targets_from_grid(grid)
    return grid, targets


def _run_case(
    case_name: str,
    T: Sequence[int],
    grid: List[List[str]],
    targets: List[Dict[str, int]],
    impl: str,
    band_k: Optional[int],
    time_limit_s: float,
    workers: int,
    seed: int,
    use_fixed_grid: bool,
    max_len_track: int,
) -> Dict[str, object]:
    rule = SameAngleAdjacencyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": impl, "max_len_track": max_len_track},
        )
    )
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=[rule],
        num_search_workers=workers,
        random_seed=seed,
    )
    start = time.perf_counter()
    sol = problem.solve(
        stage="polish",
        time_limit_s=time_limit_s,
        fixed_grid=grid if use_fixed_grid else None,
        adjacency_band_k=band_k,
        collect_stats=True,
        explain_infeasibility=False,
    )
    runtime_s = time.perf_counter() - start
    report = sol.rule_report.get("SameAngleAdjacency", {})
    return {
        "case": case_name,
        "impl": impl,
        "band_k": band_k,
        "time_limit_s": time_limit_s,
        "runtime_s": runtime_s,
        "status": sol.status,
        "objective_value": sol.objective_value,
        "same_angle_penalty": report.get("penalty"),
        "same_angle_count": report.get("count"),
        "vars": sol.stats,
        "T": list(T),
        "use_fixed_grid": use_fixed_grid,
        "max_len_track": max_len_track,
    }


def _ratio(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
    if numerator is None or denominator in (None, 0):
        return None
    return numerator / denominator


def _format_ratio(value: Optional[float]) -> str:
    if value is None:
        return "n/a"
    return f"{value:.2f}x"


def _format_value(value: Optional[float]) -> str:
    if value is None:
        return "n/a"
    return f"{value:.4f}"


def _summarize_delta(
    baseline: Dict[str, object], compare: Dict[str, object]
) -> Dict[str, object]:
    vars_base = baseline.get("vars", {})
    vars_comp = compare.get("vars", {})
    var_ratio = _ratio(vars_comp.get("vars_total"), vars_base.get("vars_total"))
    time_ratio = _ratio(compare.get("runtime_s"), baseline.get("runtime_s"))
    obj_base = baseline.get("objective_value")
    obj_comp = compare.get("objective_value")
    obj_delta = None
    if obj_base is not None and obj_comp is not None:
        obj_delta = obj_comp - obj_base
    return {
        "vars_total_ratio": var_ratio,
        "runtime_ratio": time_ratio,
        "objective_delta": obj_delta,
    }


def _result_key(result: Dict[str, object]) -> Tuple[str, Optional[int], float]:
    return (result["case"], result["band_k"], float(result["time_limit_s"]))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark SameAngleAdjacency legacy vs banded_lexi implementations."
    )
    parser.add_argument("--time-limit-small", type=float, default=0.2)
    parser.add_argument("--time-limit-large", type=float, default=2.0)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--cases",
        type=str,
        default="small,medium,large",
        help="Comma-separated case names to run.",
    )
    parser.add_argument("--out", type=str, default=DEFAULT_OUT)
    parser.add_argument(
        "--search",
        action="store_true",
        help="Run CP-SAT search instead of fixed-grid evaluation.",
    )
    parser.add_argument(
        "--max-len-track",
        type=int,
        default=8,
        help="Cap run length tracking for banded_lexi.",
    )
    args = parser.parse_args()

    cases = _case_definitions()
    selected = [name.strip() for name in args.cases.split(",") if name.strip()]
    for name in selected:
        if name not in cases:
            raise ValueError(
                f"Unknown case '{name}'. Available: {', '.join(sorted(cases))}"
            )

    use_fixed_grid = not args.search
    results: List[Dict[str, object]] = []
    deltas: List[Dict[str, object]] = []

    time_limits = [args.time_limit_small, args.time_limit_large]

    for idx, name in enumerate(selected):
        case = cases[name]
        T = case["T"]
        band_k = case["band_k"]
        grid_seed = args.seed + (idx + 1) * 1000
        grid, targets = _build_grid(T, grid_seed)
        for band in (None, band_k):
            for limit in time_limits:
                legacy = _run_case(
                    name,
                    T,
                    grid,
                    targets,
                    "legacy",
                    band,
                    limit,
                    args.workers,
                    args.seed,
                    use_fixed_grid,
                    args.max_len_track,
                )
                results.append(legacy)
                banded = _run_case(
                    name,
                    T,
                    grid,
                    targets,
                    "banded_lexi",
                    band,
                    limit,
                    args.workers,
                    args.seed,
                    use_fixed_grid,
                    args.max_len_track,
                )
                results.append(banded)

                delta = _summarize_delta(legacy, banded)
                deltas.append(
                    {
                        "case": name,
                        "band_k": band,
                        "time_limit_s": limit,
                        "legacy_vs_banded_lexi": delta,
                    }
                )

                print(
                    f"{name} band={band} t={limit:.1f}s legacy: status={legacy['status']} "
                    f"time={legacy['runtime_s']:.4f}s obj={legacy['objective_value']} "
                    f"vars={legacy['vars']} penalty={legacy['same_angle_penalty']}"
                )
                print(
                    f"{name} band={band} t={limit:.1f}s banded_lexi: status={banded['status']} "
                    f"time={banded['runtime_s']:.4f}s obj={banded['objective_value']} "
                    f"vars={banded['vars']} penalty={banded['same_angle_penalty']}"
                )
                print(
                    f"{name} band={band} t={limit:.1f}s delta: "
                    f"vars_ratio={_format_ratio(delta.get('vars_total_ratio'))} "
                    f"time_ratio={_format_ratio(delta.get('runtime_ratio'))} "
                    f"obj_delta={_format_value(delta.get('objective_delta'))}"
                )

    output = {
        "settings": {
            "time_limit_small_s": args.time_limit_small,
            "time_limit_large_s": args.time_limit_large,
            "workers": args.workers,
            "seed": args.seed,
            "cases": selected,
            "use_fixed_grid": use_fixed_grid,
            "max_len_track": args.max_len_track,
        },
        "results": results,
        "deltas": deltas,
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
