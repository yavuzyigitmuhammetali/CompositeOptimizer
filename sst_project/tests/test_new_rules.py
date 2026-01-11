import pathlib
import sys
from math import ceil

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402


def solve_builder(data: SSTInputData, time_limit: float = 5.0):
    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_search_workers = 4
    status = solver.Solve(builder.model)
    grid = builder.format_solution_grid(solver) if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else []
    return status, solver, builder, grid


def test_orientation_percent_rule_allows_8_percent_minimum():
    thickness = 21
    data = SSTInputData(
        panel_thicknesses=[thickness],
        target_counts={0: {0: 2}},
        rules_config={
            "orientation_is_hard": True,
            "orientation_min_fraction": 0.08,
            "orientation_max_fraction": 0.67,
            "grouping_is_hard": False,
        },
    )
    status, _, _, grid = solve_builder(data)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    count_zero = sum(1 for v in grid[0] if v == "0")
    fraction = count_zero / thickness
    assert 0.08 < fraction < 0.10
    assert count_zero < ceil(0.10 * thickness)


def test_external_pair_rule_enforces_surface_45_m45_pair():
    data = SSTInputData(
        panel_thicknesses=[12],
        rules_config={
            "external_is_hard": True,
            "orientation_is_hard": False,
            "grouping_is_hard": False,
        },
    )
    status, _, _, grid = solve_builder(data)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    first_two = grid[0][:2]
    assert first_two in (["45", "-45"], ["-45", "45"])


def test_user_fixed_cell_conflict_with_external_pair_is_infeasible():
    data = SSTInputData(
        panel_thicknesses=[12],
        fixed_cells={(0, 0): 90},
        rules_config={
            "external_is_hard": True,
            "orientation_is_hard": False,
            "grouping_is_hard": False,
        },
    )
    status, _, _, _ = solve_builder(data)
    assert status == cp_model.INFEASIBLE

