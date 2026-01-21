from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from sst.model.types import RuleConfig
from sst.rules import (
    BalanceRule,
    DropOffPackageRule,
    DropOffPairingRule,
    DropOffSymmetryRule,
    DropOffUniformRule,
    ExternalPliesRule,
    GeneralDisorientationRule,
    MaxGroupingRule,
    NoSurfaceDropRule,
    RegularDistributionRule,
    SymmetryRule,
)
from sst.solve.engine import solve_n_best, solve_single_best, solve_timed
from sst.solve.problem import SSTProblem
from sst.visualization import render_sst


@dataclass(frozen=True)
class Scenario:
    name: str
    panels: List[int]
    targets: List[Dict[str, int]]
    presets: List[Tuple[str, List[object]]]


def _table1_presets() -> List[Tuple[str, List[object]]]:
    base = {
        "symmetry_mode": "HARD",
        "balance_mode": "SOFT",
        "balance_weight": 50,
        "external_mode": "SOFT",
        "external_weight": 40,
        "max_group": 3,
        "regular_weight": 8,
        "drop_uniform_weight": 12,
        "drop_package_weight": 8,
        "drop_symmetry_weight": 8,
        "drop_pairing_weight": 8,
        "disorientation_weight": 200,
    }

    def rules(
        disorientation_mode: str,
        max_group_mode: str,
        *,
        include_distribution: bool = True,
        include_dropoff: bool = True,
    ) -> List[object]:
        rule_set: List[object] = [
            SymmetryRule(RuleConfig(mode=base["symmetry_mode"])),
            BalanceRule(
                RuleConfig(mode=base["balance_mode"], weight=base["balance_weight"])
            ),
            GeneralDisorientationRule(
                RuleConfig(
                    mode=disorientation_mode,
                    weight=base["disorientation_weight"],
                    params={"max_delta_deg": 45},
                )
            ),
            ExternalPliesRule(
                RuleConfig(
                    mode=base["external_mode"],
                    weight=base["external_weight"],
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
            MaxGroupingRule(
                RuleConfig(
                    mode=max_group_mode,
                    params={"max_group": base["max_group"]},
                )
            ),
        ]
        if include_distribution:
            rule_set.append(
                RegularDistributionRule(
                    RuleConfig(mode="SOFT", weight=base["regular_weight"])
                )
            )
        if include_dropoff:
            rule_set.extend(
                [
                    DropOffUniformRule(
                        RuleConfig(
                            mode="SOFT",
                            weight=base["drop_uniform_weight"],
                            params={"window": 3, "k": 1},
                        )
                    ),
                    DropOffPackageRule(
                        RuleConfig(
                            mode="SOFT",
                            weight=base["drop_package_weight"],
                            params={"window": 2, "k": 1},
                        )
                    ),
                    DropOffSymmetryRule(
                        RuleConfig(mode="SOFT", weight=base["drop_symmetry_weight"])
                    ),
                    DropOffPairingRule(
                        RuleConfig(mode="SOFT", weight=base["drop_pairing_weight"])
                    ),
                ]
            )
        return rule_set

    return [
        ("hard_disorientation_hard_group", rules("HARD", "HARD")),
        ("soft_disorientation_hard_group", rules("SOFT", "HARD")),
        ("soft_disorientation_soft_group", rules("SOFT", "SOFT")),
        (
            "lite_soft_disorientation_soft_group",
            rules("SOFT", "SOFT", include_distribution=False, include_dropoff=False),
        ),
    ]


def _table2_presets() -> List[Tuple[str, List[object]]]:
    base = {
        "symmetry_mode": "HARD",
        "balance_mode": "HARD",
        "external_weight": 40,
        "max_group": 3,
        "regular_weight": 10,
        "drop_uniform_weight": 12,
        "drop_package_weight": 8,
        "drop_symmetry_weight": 8,
        "drop_pairing_weight": 8,
        "disorientation_weight": 200,
    }

    def rules(
        disorientation_mode: str,
        max_group_mode: str,
        external_mode: str,
        *,
        include_distribution: bool = True,
        include_dropoff: bool = True,
    ) -> List[object]:
        rule_set: List[object] = [
            SymmetryRule(RuleConfig(mode=base["symmetry_mode"])),
            BalanceRule(RuleConfig(mode=base["balance_mode"])),
            GeneralDisorientationRule(
                RuleConfig(
                    mode=disorientation_mode,
                    weight=base["disorientation_weight"],
                    params={"max_delta_deg": 45},
                )
            ),
            ExternalPliesRule(
                RuleConfig(
                    mode=external_mode,
                    weight=base["external_weight"],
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
            MaxGroupingRule(
                RuleConfig(
                    mode=max_group_mode,
                    params={"max_group": base["max_group"]},
                )
            ),
        ]
        if include_distribution:
            rule_set.append(
                RegularDistributionRule(
                    RuleConfig(mode="SOFT", weight=base["regular_weight"])
                )
            )
        if include_dropoff:
            rule_set.extend(
                [
                    DropOffUniformRule(
                        RuleConfig(
                            mode="SOFT",
                            weight=base["drop_uniform_weight"],
                            params={"window": 3, "k": 1},
                        )
                    ),
                    DropOffPackageRule(
                        RuleConfig(
                            mode="SOFT",
                            weight=base["drop_package_weight"],
                            params={"window": 2, "k": 1},
                        )
                    ),
                    DropOffSymmetryRule(
                        RuleConfig(mode="SOFT", weight=base["drop_symmetry_weight"])
                    ),
                    DropOffPairingRule(
                        RuleConfig(mode="SOFT", weight=base["drop_pairing_weight"])
                    ),
                ]
            )
        return rule_set

    return [
        ("hard_disorientation_hard_group_hard_external", rules("HARD", "HARD", "HARD")),
        ("soft_disorientation_hard_group_hard_external", rules("SOFT", "HARD", "HARD")),
        ("soft_disorientation_soft_group_hard_external", rules("SOFT", "SOFT", "HARD")),
        ("soft_disorientation_soft_group_soft_external", rules("SOFT", "SOFT", "SOFT")),
        (
            "lite_soft_disorientation_soft_group_soft_external",
            rules(
                "SOFT",
                "SOFT",
                "SOFT",
                include_distribution=False,
                include_dropoff=False,
            ),
        ),
    ]


def _build_scenarios() -> List[Scenario]:
    table1_panels = [72, 64, 56, 48, 40, 36, 28, 20]
    table1_targets = [
        {"0": 8, "+45": 14, "-45": 14, "90": 36},
        {"0": 6, "+45": 14, "-45": 12, "90": 32},
        {"0": 6, "+45": 12, "-45": 10, "90": 28},
        {"0": 4, "+45": 10, "-45": 10, "90": 24},
        {"0": 4, "+45": 8, "-45": 8, "90": 20},
        {"0": 4, "+45": 8, "-45": 6, "90": 18},
        {"0": 2, "+45": 6, "-45": 4, "90": 16},
        {"0": 2, "+45": 6, "-45": 2, "90": 10},
    ]

    table2_panels = [40, 36, 34, 28, 24, 22]
    table2_targets = [
        {"0": 16, "+45": 8, "-45": 8, "90": 8},
        {"0": 12, "+45": 8, "-45": 8, "90": 8},
        {"0": 10, "+45": 8, "-45": 8, "90": 8},
        {"0": 8, "+45": 6, "-45": 6, "90": 8},
        {"0": 6, "+45": 6, "-45": 6, "90": 6},
        {"0": 6, "+45": 6, "-45": 6, "90": 4},
    ]

    return [
        Scenario(
            name="table1",
            panels=table1_panels,
            targets=table1_targets,
            presets=_table1_presets(),
        ),
        Scenario(
            name="table2",
            panels=table2_panels,
            targets=table2_targets,
            presets=_table2_presets(),
        ),
    ]


def _solve_problem(
    problem: SSTProblem,
    *,
    mode: str,
    time_per_table: float,
    cut_time: Optional[float],
    n_best: int,
    workers: int,
    seed: int,
    deterministic: bool,
):
    slice_time_s = max(1.0, min(10.0, time_per_table))
    if n_best > 1:
        return solve_n_best(
            problem,
            n_best=n_best,
            total_time_budget_s=time_per_table,
            per_attempt_cut_time_s=cut_time,
            slice_time_s=slice_time_s,
            num_search_workers=workers,
            base_seed=seed,
            deterministic=deterministic,
        )
    if mode == "single":
        return solve_single_best(
            problem,
            time_limit_s=time_per_table,
            slice_time_s=slice_time_s,
            num_search_workers=workers,
            random_seed=seed,
            deterministic=deterministic,
        )
    return solve_timed(
        problem,
        total_time_budget_s=time_per_table,
        per_attempt_cut_time_s=cut_time,
        slice_time_s=slice_time_s,
        num_search_workers=workers,
        base_seed=seed,
        deterministic=deterministic,
    )


def _rules_summary(rules: Sequence[object]) -> List[Dict[str, object]]:
    summary = []
    for rule in rules:
        config = getattr(rule, "config", None)
        summary.append(
            {
                "name": getattr(rule, "name", rule.__class__.__name__),
                "enabled": getattr(config, "enabled", True),
                "mode": getattr(config, "mode", ""),
                "weight": getattr(config, "weight", 0),
                "params": dict(getattr(config, "params", {}) or {}),
            }
        )
    return summary


def _has_symmetry_rule(rules: Sequence[object]) -> bool:
    return any(isinstance(rule, SymmetryRule) and rule.config.enabled for rule in rules)


def _solution_records(result, n_best: int):
    records = []
    if result.solutions_pool:
        records.extend(result.solutions_pool[:n_best])
    elif result.best_solution and result.best_solution.grid:
        records.append(
            {
                "grid": result.best_solution.grid,
                "objective_value": result.best_solution.objective_value,
                "status": result.best_solution.status,
                "attempt": 0,
                "seed": 0,
                "time_s": result.elapsed_s,
                "stage": "best",
            }
        )
    return records


def _render_images(
    *,
    scenario: Scenario,
    records: Sequence[object],
    out_dir: str,
    symmetry_line: bool,
):
    panel_labels = [f"{t} PLY" for t in scenario.panels]
    outputs = []
    for idx, record in enumerate(records, start=1):
        grid = record["grid"] if isinstance(record, dict) else record.grid
        suffix = "" if len(records) == 1 else f"_{idx}"
        filename = f"{scenario.name}{suffix}.png"
        path = os.path.join(out_dir, filename)
        render_sst(
            panels=panel_labels,
            grid=grid,
            output_path=path,
            symmetry_line=symmetry_line,
            title=scenario.name.upper(),
        )
        outputs.append(path)
    return outputs


def _write_summary(
    *,
    scenario: Scenario,
    preset_label: str,
    rules: Sequence[object],
    result,
    out_dir: str,
    solver_meta: Dict[str, object],
    rendered_paths: Sequence[str],
):
    best = result.best_solution
    summary = {
        "scenario": scenario.name,
        "panels": scenario.panels,
        "targets": scenario.targets,
        "status": result.status,
        "best_solution_status": best.status if best else None,
        "best_grid": best.grid if best and best.grid else None,
        "objective_value": best.objective_value if best else None,
        "rule_report": best.rule_report if best else {},
        "notes": best.notes if best else {},
        "infeasible_assumptions": best.infeasible_assumptions if best else [],
        "elapsed_s": result.elapsed_s,
        "attempts": [
            {
                "attempt": attempt.attempt,
                "seed": attempt.seed,
                "status": attempt.status,
                "runtime_s": attempt.runtime_s,
                "objective_value": attempt.objective_value,
            }
            for attempt in result.attempts
        ],
        "solutions_in_pool": len(result.solutions_pool),
        "rendered_images": [os.path.basename(path) for path in rendered_paths],
        "preset": preset_label,
        "rules": _rules_summary(rules),
        "solver": solver_meta,
    }
    out_path = os.path.join(out_dir, f"{scenario.name}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return out_path


def _solve_with_presets(
    scenario: Scenario,
    *,
    mode: str,
    time_per_table: float,
    cut_time: Optional[float],
    n_best: int,
    workers: int,
    seed: int,
    deterministic: bool,
):
    errors: List[str] = []
    time_remaining = max(0.0, time_per_table)
    total_presets = len(scenario.presets)
    for idx, (preset_label, rules) in enumerate(scenario.presets):
        presets_left = max(1, total_presets - idx)
        budget = max(1.0, time_remaining / presets_left) if time_remaining > 0 else 1.0
        problem = SSTProblem(
            T=scenario.panels,
            targets=scenario.targets,
            rules=rules,
            num_search_workers=workers,
            random_seed=seed,
        )
        result = _solve_problem(
            problem,
            mode=mode,
            time_per_table=budget,
            cut_time=cut_time,
            n_best=n_best,
            workers=workers,
            seed=seed,
            deterministic=deterministic,
        )
        time_remaining = max(0.0, time_remaining - result.elapsed_s)
        best = result.best_solution
        if result.validation_errors:
            errors.append(
                f"{scenario.name}:{preset_label}: validation failed: {result.validation_errors}"
            )
            continue
        if best and best.status in ("FEASIBLE", "OPTIMAL") and best.grid:
            return preset_label, rules, result
        errors.append(
            f"{scenario.name}:{preset_label}: status={result.status}, best={getattr(best, 'status', None)}"
        )
    raise RuntimeError("No feasible solution found. " + " | ".join(errors))


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Solve Basic Mode tables and render SST images."
    )
    parser.add_argument(
        "--out",
        default="artifacts/basic_mode_images",
        help="Output directory for images and JSON summaries.",
    )
    parser.add_argument(
        "--time-per-table",
        type=float,
        default=60.0,
        help="Time budget per table in seconds.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="CP-SAT search workers.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=1,
        help="Random seed base.",
    )
    parser.add_argument(
        "--mode",
        choices=["timed", "single"],
        default="timed",
        help="Solve mode (timed or single best).",
    )
    parser.add_argument(
        "--deterministic",
        action="store_true",
        help="Force deterministic settings (single worker + fixed seed).",
    )
    parser.add_argument(
        "--n-best",
        type=int,
        default=1,
        help="Number of best solutions to render per table.",
    )
    parser.add_argument(
        "--cut-time",
        type=float,
        default=None,
        help="Optional per-attempt cut time (seconds).",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parse_args(argv)
    if args.n_best < 1:
        print("--n-best must be >= 1", file=sys.stderr)
        return 2
    if args.deterministic:
        args.workers = 1
        if args.seed is None:
            args.seed = 1

    os.makedirs(args.out, exist_ok=True)

    scenarios = _build_scenarios()
    outputs: List[str] = []
    summaries: List[str] = []

    for scenario in scenarios:
        preset_label, rules, result = _solve_with_presets(
            scenario,
            mode=args.mode,
            time_per_table=args.time_per_table,
            cut_time=args.cut_time,
            n_best=args.n_best,
            workers=args.workers,
            seed=args.seed,
            deterministic=args.deterministic,
        )
        records = _solution_records(result, args.n_best)
        if not records:
            raise RuntimeError(f"No solutions available for {scenario.name}.")
        symmetry_line = _has_symmetry_rule(rules)
        rendered_paths = _render_images(
            scenario=scenario,
            records=records,
            out_dir=args.out,
            symmetry_line=symmetry_line,
        )
        outputs.extend(rendered_paths)
        summary_path = _write_summary(
            scenario=scenario,
            preset_label=preset_label,
            rules=rules,
            result=result,
            out_dir=args.out,
            solver_meta={
                "mode": args.mode,
                "time_per_table_s": args.time_per_table,
                "cut_time_s": args.cut_time,
                "workers": args.workers,
                "seed": args.seed,
                "n_best": args.n_best,
                "deterministic": args.deterministic,
            },
            rendered_paths=rendered_paths,
        )
        summaries.append(summary_path)

    print("Generated outputs:")
    for path in outputs + summaries:
        print(f"- {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
