from __future__ import annotations

import pytest

from sst.leaderboard import signature_from_grid
from sst.model.types import ANGLE_STRINGS, CountsSemantics
from sst.solve.problem import SSTProblem


pytestmark = pytest.mark.integration


def _ban_from_grid(grid: list[list[str]]) -> dict:
    angles: list[int | None] = []
    active: list[list[int]] = []
    for row in grid:
        row_active: list[int] = []
        row_angle: int | None = None
        for cell in row:
            if cell == "DROP":
                row_active.append(0)
            else:
                row_active.append(1)
                if row_angle is None:
                    row_angle = ANGLE_STRINGS.index(cell)
        active.append(row_active)
        angles.append(row_angle)
    return {"angle": angles, "active": active}


def test_live_diversified_ban_prevents_exact_grid_repeat():
    # 1 panel, 2 plies: exactly 1x 0° and 1x 90°.
    problem = SSTProblem(
        T=[2],
        locks={},
        targets=[[1, 1, 0, 0]],
        rules=[],
        counts_semantics=CountsSemantics.EXACT,
        num_search_workers=1,
        random_seed=1,
        use_half_laminate=False,
    )

    sol1 = problem.solve(enable_objective=True)
    assert sol1.status in {"FEASIBLE", "OPTIMAL"}
    grid1 = sol1.grid
    assert grid1

    ban = _ban_from_grid(grid1)
    sol2 = problem.solve(enable_objective=True, bans=[ban])
    assert sol2.status in {"FEASIBLE", "OPTIMAL"}
    grid2 = sol2.grid
    assert grid2

    assert signature_from_grid(grid2) != signature_from_grid(grid1)

