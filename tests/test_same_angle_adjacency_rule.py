import itertools

import pytest

from sst_cp_sat import CouplingRule, RuleConfig, SSTProblem
from sst.rules.same_angle_adjacency import SameAngleAdjacencyRule


pytestmark = pytest.mark.unit

ANGLE_TO_IDX = {"0": 0, "90": 1, "+45": 2, "-45": 3}
ANGLES = ["0", "90", "+45", "-45"]


def _solve_case(
    T,
    *,
    rules,
    targets,
    fixed_grid,
    adjacency_band_k=None,
    time_limit_s=0.2,
):
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=1,
    )
    return problem.solve(
        stage="polish",
        time_limit_s=time_limit_s,
        fixed_grid=fixed_grid,
        adjacency_band_k=adjacency_band_k,
        explain_infeasibility=False,
    )

def _targets_from_grid(grid):
    if not grid:
        return []
    P = len(grid[0])
    counts = [{angle: 0 for angle in ANGLES} for _ in range(P)]
    for row in grid:
        for p, val in enumerate(row):
            if val != "DROP":
                counts[p][val] += 1
    return counts


def _segments_for_band(r_full, band_k):
    if band_k is None:
        return [(0, r_full)]
    band_k = int(band_k)
    if band_k <= 0 or r_full <= 0:
        return []
    top_end = min(band_k, r_full)
    bottom_start = max(r_full - band_k, 0)
    if bottom_start <= top_end:
        return [(0, r_full)]
    return [(0, top_end), (bottom_start, r_full)]


def _lexi_penalty_for_sequence(
    seq, *, active=None, band_k=None, max_len_track=8
):
    n = len(seq)
    if active is None:
        active = [True] * n
    total = 0
    for start, end in _segments_for_band(n, band_k):
        seg_len = end - start
        if seg_len < 2:
            continue
        base = seg_len + 1
        cap = min(max_len_track, seg_len)
        prev = None
        run_len = 0
        for idx in range(start, end):
            if not active[idx]:
                continue
            if prev is None:
                prev = seq[idx]
                run_len = 1
                continue
            if seq[idx] == prev:
                run_len = min(run_len + 1, cap)
                total += base ** (run_len - 2)
            else:
                prev = seq[idx]
                run_len = 1
    return total


def _lexi_penalty_for_grid(grid, *, band_k=None, max_len_track=8):
    if not grid:
        return 0
    R_full = len(grid)
    P = len(grid[0])
    total = 0
    for p in range(P):
        seq = [0] * R_full
        active = [False] * R_full
        for r in range(R_full):
            val = grid[r][p]
            if val == "DROP":
                continue
            seq[r] = ANGLE_TO_IDX[val]
            active[r] = True
        total += _lexi_penalty_for_sequence(
            seq, active=active, band_k=band_k, max_len_track=max_len_track
        )
    return total


def test_same_angle_does_not_require_adjacency():
    rule = SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))
    coupling = CouplingRule(RuleConfig(mode="SOFT", weight=1))
    coupling_legacy = CouplingRule(
        RuleConfig(mode="SOFT", weight=1, params={"impl": "legacy_adjacency"})
    )
    problem = SSTProblem(
        T=[1],
        targets=[{"0": 1, "90": 0, "+45": 0, "-45": 0}],
        rules=[rule],
        num_search_workers=1,
        random_seed=1,
    )
    assert problem._needs_adjacency([rule]) is False
    assert problem._needs_adjacency([coupling]) is False
    assert problem._needs_adjacency([coupling_legacy]) is True


def test_same_angle_penalty_ordering():
    rule = SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))
    case_a = _solve_case(
        [3],
        rules=[rule],
        targets=[{"0": 0, "90": 3, "+45": 0, "-45": 0}],
        fixed_grid=[["90"], ["90"], ["90"]],
    )
    case_b = _solve_case(
        [3],
        rules=[rule],
        targets=[{"0": 1, "90": 2, "+45": 0, "-45": 0}],
        fixed_grid=[["90"], ["90"], ["0"]],
    )
    case_c = _solve_case(
        [3],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 0, "-45": 1}],
        fixed_grid=[["90"], ["-45"], ["0"]],
    )
    assert case_a.rule_report["SameAngleAdjacency"]["count"] == 4
    assert case_b.rule_report["SameAngleAdjacency"]["count"] == 1
    assert case_c.rule_report["SameAngleAdjacency"]["count"] == 0


def test_same_angle_soft_allows_feasible_solution():
    rule = SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
        fixed_grid=None,
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")


def test_same_angle_deterministic_with_seed():
    rule = SameAngleAdjacencyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "banded_lexi", "max_len_track": 8},
        )
    )
    targets = [{"0": 2, "90": 2, "+45": 2, "-45": 1}]
    sol_a = _solve_case(
        [7],
        rules=[rule],
        targets=targets,
        fixed_grid=None,
        time_limit_s=1.0,
    )
    sol_b = _solve_case(
        [7],
        rules=[rule],
        targets=targets,
        fixed_grid=None,
        time_limit_s=1.0,
    )
    assert sol_a.status in ("OPTIMAL", "FEASIBLE")
    assert sol_b.status == sol_a.status
    assert (
        sol_b.rule_report["SameAngleAdjacency"]["count"]
        == sol_a.rule_report["SameAngleAdjacency"]["count"]
    )


def test_same_angle_drop_semantics_matches_reference():
    grid = []
    row_angles = ["90", "0", "90", "0", "90", "0", "90", "0"]
    active_panel_1 = {0, 2, 4, 6}
    for r, angle in enumerate(row_angles):
        row = [angle, angle if r in active_panel_1 else "DROP"]
        grid.append(row)
    targets = _targets_from_grid(grid)
    rule = SameAngleAdjacencyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "banded_lexi", "max_len_track": 8},
        )
    )
    sol = _solve_case(
        [8, 4],
        rules=[rule],
        targets=targets,
        fixed_grid=grid,
    )
    expected = _lexi_penalty_for_grid(grid, band_k=None, max_len_track=8)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["SameAngleAdjacency"]["count"] == expected


def test_same_angle_band_equivalence_between_impls():
    grid = [
        ["90"],
        ["90"],
        ["0"],
        ["0"],
        ["0"],
        ["0"],
        ["90"],
        ["90"],
    ]
    targets = _targets_from_grid(grid)
    legacy_rule = SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))
    banded_rule = SameAngleAdjacencyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "banded_lexi", "max_len_track": 8},
        )
    )
    legacy_sol = _solve_case(
        [8],
        rules=[legacy_rule],
        targets=targets,
        fixed_grid=grid,
        adjacency_band_k=2,
    )
    banded_sol = _solve_case(
        [8],
        rules=[banded_rule],
        targets=targets,
        fixed_grid=grid,
        adjacency_band_k=2,
    )
    expected = _lexi_penalty_for_grid(grid, band_k=2, max_len_track=8)
    assert legacy_sol.status in ("OPTIMAL", "FEASIBLE")
    assert banded_sol.status in ("OPTIMAL", "FEASIBLE")
    assert legacy_sol.rule_report["SameAngleAdjacency"]["count"] == expected
    assert banded_sol.rule_report["SameAngleAdjacency"]["count"] == expected


def test_same_angle_lexicographic_objective_matches_bruteforce():
    N = 8
    targets = {"0": 2, "90": 2, "+45": 2, "-45": 2}
    rule = SameAngleAdjacencyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "banded_lexi", "max_len_track": 8},
        )
    )
    sol = _solve_case(
        [N],
        rules=[rule],
        targets=[targets],
        fixed_grid=None,
        time_limit_s=1.0,
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")

    counts = [targets[a] for a in ANGLES]
    best = None
    for seq in itertools.product(range(4), repeat=N):
        seq_counts = [0, 0, 0, 0]
        for val in seq:
            seq_counts[val] += 1
        if seq_counts != counts:
            continue
        penalty = _lexi_penalty_for_sequence(seq, max_len_track=8)
        if best is None or penalty < best:
            best = penalty
    assert best is not None
    assert sol.rule_report["SameAngleAdjacency"]["count"] == best
