import pathlib
import sys
from typing import Dict, List

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402
from sst_validator import SSTValidator  # noqa: E402
from sst_visualizer import generate_excel_report  # noqa: E402


def pretty_print(grid: List[List[str]], title: str) -> None:
    print(f"\n{title}")
    for p_idx, row in enumerate(grid):
        print(f"Panel {p_idx}: " + " ".join(row))


def scenario_report(validator: SSTValidator, grouping_limit: int) -> Dict[str, object]:
    sym_ok, _ = validator.check_symmetry()
    cont_ok, cont_viol = validator.check_continuity()
    grp_ok, grp_viol = validator.check_grouping(limit=grouping_limit)
    drop_ok, drop_viol = validator.check_drop_staggering(symmetry=True)
    dis_ok, dis_viol = validator.check_disorientation()
    buck_raw, buck_norm = validator.check_buckling_score()
    return {
        "Symmetry": "OK" if sym_ok else "FAIL",
        "Continuity issues": len(cont_viol),
        "Grouping issues": len(grp_viol),
        "Drop staggering issues": len(drop_viol),
        "Disorientation": "OK" if dis_ok else f"FAIL ({len(dis_viol)})",
        "Buckling Score": f"{buck_raw} (norm={buck_norm:.3f})",
    }


def print_snippet(grid: List[List[str]], plies: int = 6) -> None:
    print("\nTop plies snippet:")
    for p_idx, row in enumerate(grid):
        snippet = row[:plies]
        print(f"Panel {p_idx} top {plies}: " + " ".join(snippet))


def run_scenario(name: str, slug: str, data: SSTInputData, snippet: bool = False) -> None:
    print(f"\n========== {name} ==========")
    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_drop_rules()

    solver, grid = builder.solve()
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("Scenario infeasible.")
        return

    pretty_print(grid, "Solved stacking table (angle or '-' for drop):")
    if builder.cost_components:
        print(f"Objective (total penalty): {solver.ObjectiveValue()}")
    else:
        print("Objective (total penalty): 0")

    validator = SSTValidator(grid)
    grouping_limit = int(data.rules_config.get("grouping_limit", 3))
    report = scenario_report(validator, grouping_limit)
    excel_name = ROOT / f"sst_{slug}.xlsx"
    generate_excel_report(grid, data, report, filename=str(excel_name))
    print(f"Excel report written to {excel_name}")
    if snippet:
        print_snippet(grid, plies=6)


def main() -> None:
    # Scenario 1: Standard Aerospace Case
    data1 = SSTInputData(
        panel_thicknesses=[32, 28, 24, 20, 16],
        fixed_cells={},
        target_counts={},
        rules_config={
            "symmetry_is_hard": True,
            "balance_is_hard": False,
            "balance_weight": 10,
            "grouping_is_hard": True,
            "grouping_limit": 3,
            "orientation_is_hard": False,
            "orientation_weight": 20,
            "external_is_hard": True,
            "distribution_is_hard": True,
            "distribution_d_max": 8,
            "targets_are_hard": True,
            "drop_staggering_is_hard": True,
        },
    )

    # Scenario 2: "Impossible" user request (soft balance)
    data2 = SSTInputData(
        panel_thicknesses=[10, 8, 6],
        fixed_cells={
            (0, 4): 90,
            (0, 5): 0,
            (0, 6): 90,
        },
        target_counts={},
        rules_config={
            "symmetry_is_hard": False,  # allow non-symmetric to satisfy user fix
            "balance_is_hard": False,
            "balance_weight": 100,
            "grouping_is_hard": True,
            "grouping_limit": 2,
            "orientation_is_hard": False,
            "orientation_weight": 10,
            "external_is_hard": True,
            "distribution_is_hard": False,
            "drop_staggering_is_hard": True,
        },
    )

    # Scenario 3: High performance buckling-driven design
    data3 = SSTInputData(
        panel_thicknesses=[28, 24, 20, 16],
        fixed_cells={},
        target_counts={},
        rules_config={
            "symmetry_is_hard": True,
            "balance_is_hard": True,
            "grouping_is_hard": True,
            "grouping_limit": 3,
            "orientation_is_hard": False,
            "orientation_weight": 10,
            "external_is_hard": True,
            "distribution_is_hard": False,
            "targets_are_hard": True,
            "drop_staggering_is_hard": True,
            "buckling_priority": 2.5,
            "lateral_bending_priority": 0.5,
            "disorientation_is_hard": True,
            "coupling_is_hard": True,
        },
    )

    run_scenario("Scenario 1: Standard Aerospace Case", "scenario_1", data1)
    run_scenario("Scenario 2: 'Impossible' user request", "scenario_2", data2)
    run_scenario("Scenario 3: High Performance Wing", "scenario_3_high_perf", data3, snippet=True)


if __name__ == "__main__":
    main()
