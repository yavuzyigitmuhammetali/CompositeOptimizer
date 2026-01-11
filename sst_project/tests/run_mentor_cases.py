from __future__ import annotations

import argparse
import pathlib
import sys
from typing import Dict, List, Tuple

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402
from sst_validator import SSTValidator  # noqa: E402
from sst_visualizer import generate_excel_report  # noqa: E402


ANGLES = [0, 45, -45, 90]


def validate_case(thicknesses: List[int], targets: Dict[int, Dict[int, int]]) -> None:
    if len(thicknesses) != len(targets):
        raise ValueError(f"Thickness count {len(thicknesses)} != target panel count {len(targets)}")

    for p_idx, thickness in enumerate(thicknesses):
        if p_idx not in targets:
            raise ValueError(f"Missing targets for panel {p_idx}")
        panel_targets = targets[p_idx]
        missing = [a for a in ANGLES if a not in panel_targets]
        if missing:
            raise ValueError(f"Panel {p_idx} missing target angles: {missing}")

        total = sum(panel_targets[a] for a in ANGLES)
        if total != thickness:
            raise ValueError(f"Panel {p_idx} targets sum to {total}, expected {thickness}: {panel_targets}")

        if panel_targets[45] != panel_targets[-45]:
            raise ValueError(f"Panel {p_idx} is not balanced: 45={panel_targets[45]} != -45={panel_targets[-45]}")


def solve_case(data: SSTInputData, *, time_limit: float, num_workers: int) -> Tuple[SSTModelBuilder, cp_model.CpSolver, List[List[str]]]:
    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_drop_rules()

    solver, grid = builder.solve(time_limit=time_limit, num_workers=num_workers)
    return builder, solver, grid


def check_skin_symmetry(grid: List[List[str]], core_indices: set[int]) -> Tuple[bool, List[Tuple[int, int, int]]]:
    if not grid:
        return True, []
    master_len = len(grid[0])
    violations: List[Tuple[int, int, int]] = []
    for p_idx, row in enumerate(grid):
        for k in range(master_len // 2):
            mirror = master_len - 1 - k
            if k in core_indices or mirror in core_indices:
                continue
            if row[k] != row[mirror]:
                violations.append((p_idx, k, mirror))
    return len(violations) == 0, violations


def build_validator_report(
    validator: SSTValidator, data: SSTInputData, config_summary: str, *, core_indices: set[int]
) -> Dict[str, object]:
    grouping_limit = int(data.rules_config.get("grouping_limit", 3))
    full_sym_ok, _ = validator.check_symmetry()
    skin_sym_ok, _ = check_skin_symmetry(validator.grid, core_indices)
    cont_ok, cont_viol = validator.check_continuity()
    grp_ok, grp_viol = validator.check_grouping(limit=grouping_limit)
    drop_ok, drop_viol = validator.check_drop_staggering(symmetry=bool(data.rules_config.get("symmetry_is_hard", False)))
    dis_ok, dis_viol = validator.check_disorientation()
    tgt_ok, tgt_viol = validator.check_target_counts(data.target_counts)
    buck_raw, buck_norm = validator.check_buckling_score()
    asym_score, _ = validator.check_weighted_asymmetry()
    return {
        "Config Summary": config_summary,
        "Targets": "OK" if tgt_ok else f"FAIL ({len(tgt_viol)})",
        "Symmetry (Skin/Zonal)": "OK" if skin_sym_ok else "FAIL",
        "Symmetry (Full)": "OK" if full_sym_ok else "FAIL",
        "Continuity": "OK" if cont_ok else f"FAIL ({len(cont_viol)})",
        f"Grouping(limit={grouping_limit})": "OK" if grp_ok else f"FAIL ({len(grp_viol)})",
        "Drop staggering": "OK" if drop_ok else f"FAIL ({len(drop_viol)})",
        "Disorientation": "OK" if dis_ok else f"FAIL ({len(dis_viol)})",
        "Buckling Score": f"{buck_raw} (norm={buck_norm:.3f})",
        "Weighted asymmetry score": asym_score,
    }


def config_summary_for_case(
    *,
    grouping_limit: int,
    grouping_weight: int,
    disorientation_is_hard: bool,
    disorientation_weight: int,
    zero_distribution_priority: float,
    distribution_weight: int,
    buckling_priority: float,
) -> str:
    sym_part = "Hard(Zonal skins / free core)"
    dis_part = "Hard" if disorientation_is_hard else f"Soft({disorientation_weight})"
    return (
        f"Sym: {sym_part}, Bal: Hard, Targets: Hard, "
        f"Group: Hard(<= {grouping_limit}), "
        f"Disorient: {dis_part} (Skin hard / Core soft), "
        f"CDI Dist: Soft(w={distribution_weight}), "
        f"Buckling: Soft(p={buckling_priority}), "
        f"ZeroDist: Soft({zero_distribution_priority})"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run mentor Table 1/2/3 SST cases and export Excel reports.")
    parser.add_argument("--time_limit", type=float, default=60.0)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    cases = [
        (
            "Case 1 (Table 1)",
            [40, 36, 30, 24, 22, 20],
            {
                0: {0: 16, 45: 8, -45: 8, 90: 8},
                1: {0: 12, 45: 8, -45: 8, 90: 8},
                2: {0: 8, 45: 7, -45: 7, 90: 8},
                3: {0: 6, 45: 6, -45: 6, 90: 6},
                4: {0: 6, 45: 6, -45: 6, 90: 4},
                # NOTE: Mentor-provided Panel 5 targets ({4,4,4,4}) sum to 16, not 20; adjusted to sum to 20.
                5: {0: 4, 45: 6, -45: 6, 90: 4},
            },
        ),
        (
            "Case 2 (Table 2)",
            [40, 36, 34, 28, 24, 22],
            {
                0: {0: 16, 45: 8, -45: 8, 90: 8},
                1: {0: 12, 45: 8, -45: 8, 90: 8},
                2: {0: 10, 45: 8, -45: 8, 90: 8},
                3: {0: 8, 45: 6, -45: 6, 90: 8},
                4: {0: 6, 45: 6, -45: 6, 90: 6},
                5: {0: 6, 45: 6, -45: 6, 90: 4},
            },
        ),
        (
            "Case 3 (Table 3)",
            [52, 44, 34, 32, 30, 22],
            {
                0: {0: 14, 45: 12, -45: 12, 90: 14},
                1: {0: 10, 45: 12, -45: 12, 90: 10},
                2: {0: 10, 45: 8, -45: 8, 90: 8},
                3: {0: 8, 45: 8, -45: 8, 90: 8},
                4: {0: 8, 45: 7, -45: 7, 90: 8},
                5: {0: 6, 45: 6, -45: 6, 90: 4},
            },
        ),
    ]

    grouping_limit = 3
    grouping_weight = 20  # retained for legacy configs; repulsion is now replaced by CDI distribution
    disorientation_is_hard = False
    disorientation_weight = 50
    zero_distribution_priority = 0.2
    distribution_weight = 1
    buckling_priority = 0.05

    print("=== Mentor SST Cases (Table 1 / Table 2 / Table 3) ===")
    print(f"Time limit: {args.time_limit}s, workers: {args.workers}")

    for idx, (name, thicknesses, targets) in enumerate(cases, start=1):
        print(f"\n========== {name} ==========")
        validate_case(thicknesses, targets)

        odd_panels = [
            p for p in range(len(thicknesses)) if any(targets[p][a] % 2 != 0 for a in (0, 45, -45, 90))
        ]
        if odd_panels:
            print(
                f"Note: Odd target counts detected in panels {odd_panels} -> zonal symmetry will keep skins mirrored "
                f"and confine necessary asymmetry to a small center core."
            )

        config_summary = config_summary_for_case(
            grouping_limit=grouping_limit,
            grouping_weight=grouping_weight,
            disorientation_is_hard=disorientation_is_hard,
            disorientation_weight=disorientation_weight,
            zero_distribution_priority=zero_distribution_priority,
            distribution_weight=distribution_weight,
            buckling_priority=buckling_priority,
        )
        print(f"Config: {config_summary}")
        print(f"Thicknesses: {thicknesses}")
        for p in range(len(thicknesses)):
            print(f"  - Panel {p} targets: {targets[p]}")

        rules_config: Dict[str, object] = {
            "targets_are_hard": True,
            "balance_is_hard": True,
            "grouping_is_hard": True,
            "grouping_limit": grouping_limit,
            "grouping_weight": grouping_weight,
            "disorientation_is_hard": disorientation_is_hard,
            "disorientation_weight": disorientation_weight,
            "zero_distribution_priority": zero_distribution_priority,
            "distribution_is_hard": False,
            "distribution_weight": distribution_weight,
            "buckling_priority": buckling_priority,
            "external_is_hard": True,
            "orientation_is_hard": True,
            "orientation_min_fraction": 0.08,
            "orientation_max_fraction": 0.67,
            "drop_staggering_is_hard": True,
            "symmetry_is_hard": True,
        }

        data = SSTInputData(panel_thicknesses=thicknesses, target_counts=targets, fixed_cells={}, rules_config=rules_config)
        builder, solver, grid = solve_case(data, time_limit=args.time_limit, num_workers=args.workers)

        status = builder.last_status
        status_name = solver.StatusName(status) if status is not None else "UNKNOWN"
        print(f"Solver status: {status_name}")
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) and builder.cost_components:
            print(f"Objective value: {solver.ObjectiveValue():.0f}")

        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE) or not grid:
            print("No stacking table produced; skipping Excel export.")
            continue

        validator = SSTValidator(grid)
        topology = f"core_size={builder.core_size} core=[{builder.core_start},{builder.core_end})"
        report = build_validator_report(validator, data, f"{config_summary}, {topology}", core_indices=builder.core_indices)
        out_path = ROOT / f"mentor_case_{idx}.xlsx"
        generate_excel_report(grid, data, report, filename=str(out_path))
        print(f"Excel report written to: {out_path}")


if __name__ == "__main__":
    main()
