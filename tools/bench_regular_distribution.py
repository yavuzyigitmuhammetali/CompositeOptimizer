from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from sst_cp_sat import RuleConfig, SSTProblem  # noqa: E402
from sst.rules.regular_distribution import RegularDistributionRule  # noqa: E402


ANGLES = ["0", "90", "+45", "-45"]
DEFAULT_OUT = os.path.join(
    ROOT, "artifacts", "bench_regular_distribution", "bench_summary.json"
)


def _auto_stride(r_full: int) -> int:
    if r_full <= 24:
        return 1
    if r_full <= 48:
        return 2
    if r_full <= 96:
        return 4
    return 6


def _build_sequence(r_full: int) -> List[str]:
    if r_full <= 0:
        return []
    seq = []
    for i in range(r_full):
        seq.append(ANGLES[i % len(ANGLES)])
    return seq


def _targets_from_sequence(T: List[int], seq: List[str]) -> List[Dict[str, int]]:
    targets = []
    for t in T:
        counts = {angle: 0 for angle in ANGLES}
        for angle in seq[:t]:
            counts[angle] += 1
        targets.append(counts)
    return targets


def _build_fixed_grid(T: List[int], seq: List[str]) -> List[List[str]]:
    r_full = len(seq)
    grid = []
    for r in range(r_full):
        row = []
        for t in T:
            row.append(seq[r] if r < t else "DROP")
        grid.append(row)
    return grid


def _case_definitions() -> Dict[str, Dict[str, object]]:
    return {
        "small": {"T": [12, 10, 8], "targets": None},
        "medium": {"T": [72, 64, 56, 48, 40], "targets": None},
        "large": {"T": [120, 110, 100, 90, 80], "targets": None},
    }


def _run_case(
    case_name: str,
    case: Dict[str, object],
    label: str,
    params: Dict[str, object],
    config: Dict[str, object],
    time_limit_s: float,
    workers: int,
    seed: int,
    use_fixed_grid: bool,
) -> Dict[str, object]:
    seq = _build_sequence(max(case["T"]) if case["T"] else 0)
    if use_fixed_grid:
        targets = _targets_from_sequence(case["T"], seq)
        fixed_grid = _build_fixed_grid(case["T"], seq)
    else:
        targets = case.get("targets") or _targets_from_sequence(case["T"], seq)
        fixed_grid = None

    rule = RegularDistributionRule(RuleConfig(mode="SOFT", weight=1, params=params))
    problem = SSTProblem(
        T=case["T"],
        targets=targets,
        rules=[rule],
        num_search_workers=workers,
        random_seed=seed,
    )
    start = time.perf_counter()
    sol = problem.solve(
        stage="polish",
        time_limit_s=time_limit_s,
        fixed_grid=fixed_grid,
        collect_stats=True,
        explain_infeasibility=False,
    )
    runtime_s = time.perf_counter() - start
    report = sol.rule_report.get("RegularDistribution", {})
    return {
        "case": case_name,
        "label": label,
        "params": params,
        "config": config,
        "runtime_s": runtime_s,
        "status": sol.status,
        "objective_value": sol.objective_value,
        "regular_distribution_penalty": report.get("penalty"),
        "regular_distribution_count": report.get("count"),
        "vars": sol.stats,
        "used_fixed_grid": use_fixed_grid,
        "T": case["T"],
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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark RegularDistribution legacy vs strided implementations."
    )
    parser.add_argument("--time-limit", type=float, default=0.2)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--seed", type=int, default=1)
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
        "--no-scale",
        action="store_true",
        help="Disable scaling for strided runs (scale_by_stride/cluster_stride False).",
    )
    parser.add_argument(
        "--no-zero-skip",
        action="store_true",
        help="Disable skipping angles with target count 0.",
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

    for name in selected:
        case = cases[name]
        r_full = max(case["T"]) if case["T"] else 0
        stride = _auto_stride(r_full)
        cluster_stride = stride
        cluster_window = 3
        cluster_k = 2
        cluster_weight = 1
        enable_cluster = True
        disable_zero_skip = bool(args.no_zero_skip)

        legacy_params = {
            "impl": "legacy",
            "cluster_window": cluster_window,
            "cluster_k": cluster_k,
            "cluster_weight": cluster_weight,
            "enable_cluster": enable_cluster,
        }
        if disable_zero_skip:
            legacy_params["disable_zero_skip"] = True

        legacy_config = {
            "impl": "legacy",
            "cluster_window": cluster_window,
            "cluster_k": cluster_k,
            "cluster_weight": cluster_weight,
            "enable_cluster": enable_cluster,
            "disable_zero_skip": disable_zero_skip,
            "zero_skip_active": not disable_zero_skip,
            "target_counts_present": True,
        }

        strided_common = {
            "impl": "strided",
            "stride": stride,
            "cluster_stride": cluster_stride,
            "cluster_window": cluster_window,
            "cluster_k": cluster_k,
            "cluster_weight": cluster_weight,
            "enable_cluster": enable_cluster,
        }
        if disable_zero_skip:
            strided_common["disable_zero_skip"] = True

        scaled_params = dict(strided_common)
        scaled_params["scale_by_stride"] = True
        scaled_params["scale_by_cluster_stride"] = True

        unscaled_params = dict(strided_common)
        unscaled_params["scale_by_stride"] = False
        unscaled_params["scale_by_cluster_stride"] = False

        scaled_config = {
            "impl": "strided",
            "stride": stride,
            "cluster_stride": cluster_stride,
            "cluster_window": cluster_window,
            "cluster_k": cluster_k,
            "cluster_weight": cluster_weight,
            "enable_cluster": enable_cluster,
            "scale_by_stride": True,
            "scale_by_cluster_stride": True,
            "disable_zero_skip": disable_zero_skip,
            "zero_skip_active": not disable_zero_skip,
            "target_counts_present": True,
        }
        unscaled_config = {
            "impl": "strided",
            "stride": stride,
            "cluster_stride": cluster_stride,
            "cluster_window": cluster_window,
            "cluster_k": cluster_k,
            "cluster_weight": cluster_weight,
            "enable_cluster": enable_cluster,
            "scale_by_stride": False,
            "scale_by_cluster_stride": False,
            "disable_zero_skip": disable_zero_skip,
            "zero_skip_active": not disable_zero_skip,
            "target_counts_present": True,
        }

        legacy = _run_case(
            name,
            case,
            "legacy",
            legacy_params,
            legacy_config,
            args.time_limit,
            args.workers,
            args.seed,
            use_fixed_grid,
        )
        results.append(legacy)

        scaled = None
        if not args.no_scale:
            scaled = _run_case(
                name,
                case,
                "strided_scaled",
                scaled_params,
                scaled_config,
                args.time_limit,
                args.workers,
                args.seed,
                use_fixed_grid,
            )
            results.append(scaled)

        unscaled = _run_case(
            name,
            case,
            "strided_unscaled",
            unscaled_params,
            unscaled_config,
            args.time_limit,
            args.workers,
            args.seed,
            use_fixed_grid,
        )
        results.append(unscaled)

        delta_entry = {"case": name}
        if scaled is not None:
            delta_entry["legacy_vs_strided_scaled"] = _summarize_delta(legacy, scaled)
        delta_entry["legacy_vs_strided_unscaled"] = _summarize_delta(legacy, unscaled)
        if scaled is not None:
            delta_entry["scaled_vs_unscaled"] = _summarize_delta(scaled, unscaled)
        deltas.append(delta_entry)

        print(
            f"{name} legacy: status={legacy['status']} time={legacy['runtime_s']:.4f}s "
            f"obj={legacy['objective_value']} vars={legacy['vars']} "
            f"penalty={legacy['regular_distribution_penalty']}"
        )
        if scaled is not None:
            print(
                f"{name} strided_scaled: status={scaled['status']} time={scaled['runtime_s']:.4f}s "
                f"obj={scaled['objective_value']} vars={scaled['vars']} "
                f"penalty={scaled['regular_distribution_penalty']}"
            )
        print(
            f"{name} strided_unscaled: status={unscaled['status']} time={unscaled['runtime_s']:.4f}s "
            f"obj={unscaled['objective_value']} vars={unscaled['vars']} "
            f"penalty={unscaled['regular_distribution_penalty']}"
        )
        if scaled is not None:
            delta_scaled = delta_entry.get("legacy_vs_strided_scaled", {})
            print(
                f"{name} delta scaled: vars_ratio={_format_ratio(delta_scaled.get('vars_total_ratio'))} "
                f"time_ratio={_format_ratio(delta_scaled.get('runtime_ratio'))} "
                f"obj_delta={_format_value(delta_scaled.get('objective_delta'))}"
            )
        delta_unscaled = delta_entry.get("legacy_vs_strided_unscaled", {})
        print(
            f"{name} delta unscaled: vars_ratio={_format_ratio(delta_unscaled.get('vars_total_ratio'))} "
            f"time_ratio={_format_ratio(delta_unscaled.get('runtime_ratio'))} "
            f"obj_delta={_format_value(delta_unscaled.get('objective_delta'))}"
        )

    output = {
        "settings": {
            "time_limit_s": args.time_limit,
            "workers": args.workers,
            "seed": args.seed,
            "cases": selected,
            "use_fixed_grid": use_fixed_grid,
            "no_scale": args.no_scale,
            "no_zero_skip": args.no_zero_skip,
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
