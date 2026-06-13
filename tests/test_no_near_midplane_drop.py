from __future__ import annotations

import pytest

from sst.model.types import CountsSemantics, RuleConfig
from sst.rules.no_near_midplane_drop import NoNearMidplaneDropRule, protected_full_rows
from sst.rules.no_surface_drop import NoSurfaceDropRule
from sst.solve.problem import SSTProblem


def _counts_from_grid(grid: list[list[str]], panel: int) -> dict[str, int]:
    counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
    for row in grid:
        val = row[panel]
        if val in counts:
            counts[val] += 1
    return counts


@pytest.mark.unit
def test_protected_full_rows_even_R_full():
    assert set(protected_full_rows(R_full=6, n_core=2)) == {1, 2, 3, 4}


@pytest.mark.unit
def test_protected_full_rows_odd_R_full():
    assert set(protected_full_rows(R_full=5, n_core=2)) == {1, 2, 3}


@pytest.mark.unit
def test_protected_full_rows_n_core_one():
    assert set(protected_full_rows(R_full=6, n_core=1)) == {2, 3}


@pytest.mark.integration
def test_no_near_midplane_drop_hard_enforces_active_in_protected_rows():
    rule = NoNearMidplaneDropRule(
        RuleConfig(enabled=True, mode="HARD", params={"n_core": 2})
    )
    problem = SSTProblem(
        T=[6, 4],
        targets=[
            {"0": 6, "90": 0, "+45": 0, "-45": 0},
            {"0": 4, "90": 0, "+45": 0, "-45": 0},
        ],
        rules=[rule],
        counts_semantics=CountsSemantics.EXACT,
        num_search_workers=1,
        random_seed=1,
        use_half_laminate=False,
    )
    sol = problem.solve(
        time_limit_s=0.3, explain_infeasibility=False, enable_objective=False
    )
    assert sol.status in ("FEASIBLE", "OPTIMAL")
    assert len(sol.grid) == 6
    protected = protected_full_rows(R_full=6, n_core=2)
    for r_full in protected:
        for p in range(2):
            assert sol.grid[r_full][p] != "DROP"


@pytest.mark.integration
def test_no_near_midplane_drop_hard_odd_midplane_row_is_protected():
    rule = NoNearMidplaneDropRule(
        RuleConfig(enabled=True, mode="HARD", params={"n_core": 2})
    )
    problem = SSTProblem(
        T=[5, 3],
        targets=[
            {"0": 5, "90": 0, "+45": 0, "-45": 0},
            {"0": 3, "90": 0, "+45": 0, "-45": 0},
        ],
        rules=[rule],
        counts_semantics=CountsSemantics.EXACT,
        num_search_workers=1,
        random_seed=1,
        use_half_laminate=False,
    )
    sol = problem.solve(
        time_limit_s=0.3, explain_infeasibility=False, enable_objective=False
    )
    assert sol.status in ("FEASIBLE", "OPTIMAL")
    protected = protected_full_rows(R_full=5, n_core=2)
    assert 2 in protected  # mid-plane row
    for p in range(2):
        assert sol.grid[2][p] != "DROP"


@pytest.mark.integration
def test_no_near_midplane_drop_soft_discourages_core_drops():
    # Construct a case where drops are required (panel 2 is thinner) and top surface drops are forbidden,
    # leaving the solver free to place drops either in the core or away from it.
    surface_guard = NoSurfaceDropRule(
        RuleConfig(enabled=True, mode="HARD", params={"n_surface": 2})
    )
    core_soft = NoNearMidplaneDropRule(
        RuleConfig(
            enabled=True,
            mode="SOFT",
            weight=1000,
            params={"n_core": 1, "profile": "linear"},
        )
    )

    fixed_grid = [
        ["0", "0"],
        ["0", "0"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "0"],
        ["0", "0"],
    ]
    targets = [
        _counts_from_grid(fixed_grid, 0),
        _counts_from_grid(fixed_grid, 1),
    ]

    # Baseline: only surface guard (no core penalties).
    base_problem = SSTProblem(
        T=[6, 4],
        targets=targets,
        rules=[surface_guard],
        counts_semantics=CountsSemantics.EXACT,
        num_search_workers=1,
        random_seed=1,
        use_half_laminate=False,
    )
    sol_base = base_problem.solve(
        hints={"grid": fixed_grid},
        time_limit_s=0.3,
        explain_infeasibility=False,
        enable_objective=False,
    )
    assert sol_base.status in ("FEASIBLE", "OPTIMAL")

    # With core drop soft penalty (high weight), core drops should reduce.
    soft_problem = SSTProblem(
        T=[6, 4],
        targets=targets,
        rules=[surface_guard, core_soft],
        counts_semantics=CountsSemantics.EXACT,
        num_search_workers=1,
        random_seed=1,
        use_half_laminate=False,
    )
    sol_soft = soft_problem.solve(
        time_limit_s=0.6, explain_infeasibility=False, enable_objective=True
    )
    assert sol_soft.status in ("FEASIBLE", "OPTIMAL")

    protected = set(protected_full_rows(R_full=6, n_core=1))

    def core_drop_violations(grid: list[list[str]]) -> int:
        v = 0
        for r_full in protected:
            for p in range(2):
                if grid[r_full][p] == "DROP":
                    v += 1
        return v

    assert core_drop_violations(sol_soft.grid) < core_drop_violations(sol_base.grid)
