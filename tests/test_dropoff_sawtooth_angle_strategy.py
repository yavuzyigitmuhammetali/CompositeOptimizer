import pytest

from sst_cp_sat import RuleConfig, SSTProblem
from sst.rules.dropoff_strategy import DropOffStrategyRule
from sst.scoring.dropoff import drop_quality_metrics


pytestmark = pytest.mark.integration


def _targets_from_grid(grid):
    if not grid:
        return []
    P = len(grid[0])
    targets = []
    for p in range(P):
        counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
        for r in range(len(grid)):
            val = grid[r][p]
            if val != "DROP":
                counts[val] += 1
        targets.append(counts)
    return targets


def _solve_case(T, *, rule, targets, fixed_grid, time_limit_s=0.2):
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=[rule],
        num_search_workers=1,
        random_seed=1,
    )
    return problem.solve(
        stage="polish",
        time_limit_s=time_limit_s,
        fixed_grid=fixed_grid,
        adjacency_band_k=None,
        explain_infeasibility=False,
    )


def test_dropoff_sawtooth_angle_prefers_angle_coherent_valleys():
    # Fixed drop pattern: T=[10,8,6,4,2] => td=[2,2,2,2].
    # Two grids share identical drop events (global SAWTOOTH metrics equal),
    # but differ in which angles form the valleys (angle-aware metrics differ).
    grid_a = [
        ["90", "DROP", "DROP", "DROP", "DROP"],  # b0
        ["90", "90", "DROP", "DROP", "DROP"],  # b1
        ["90", "90", "90", "DROP", "DROP"],  # b2
        ["90", "90", "90", "90", "DROP"],  # b3
        ["+45", "+45", "+45", "+45", "+45"],  # no drop
        ["+45", "+45", "+45", "+45", "+45"],  # no drop
        ["0", "0", "0", "0", "DROP"],  # b3
        ["0", "0", "0", "DROP", "DROP"],  # b2
        ["0", "0", "DROP", "DROP", "DROP"],  # b1
        ["0", "DROP", "DROP", "DROP", "DROP"],  # b0
    ]
    grid_b = [
        ["0", "DROP", "DROP", "DROP", "DROP"],  # b0 (swap with row9)
        ["90", "90", "DROP", "DROP", "DROP"],  # b1
        ["0", "0", "0", "DROP", "DROP"],  # b2 (swap with row7)
        ["90", "90", "90", "90", "DROP"],  # b3
        ["+45", "+45", "+45", "+45", "+45"],  # no drop
        ["+45", "+45", "+45", "+45", "+45"],  # no drop
        ["0", "0", "0", "0", "DROP"],  # b3
        ["90", "90", "90", "DROP", "DROP"],  # b2 (swap with row2)
        ["0", "0", "DROP", "DROP", "DROP"],  # b1
        ["90", "DROP", "DROP", "DROP", "DROP"],  # b0 (swap with row0)
    ]

    T = [10, 8, 6, 4, 2]
    targets = _targets_from_grid(grid_a)

    # Sanity: global SAWTOOTH metrics equal; angle-valley totals differ.
    m_a = drop_quality_metrics(grid_a, surface_guard_rows=0)["totals"]
    m_b = drop_quality_metrics(grid_b, surface_guard_rows=0)["totals"]
    assert m_a["valley_count"] == m_b["valley_count"]
    assert m_a["valley_depth_total"] == m_b["valley_depth_total"]
    assert (
        m_a["angle_valleys"]["totals"]["valley_count"]
        < m_b["angle_valleys"]["totals"]["valley_count"]
    )

    saw_rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "strategy_id": "SAWTOOTH",
                "surface_guard_rows": 0,
                "valley_count_weight": 1,
                "valley_depth_weight": 1,
            },
        )
    )
    saw_a = _solve_case(T, rule=saw_rule, targets=targets, fixed_grid=grid_a)
    saw_b = _solve_case(T, rule=saw_rule, targets=targets, fixed_grid=grid_b)
    assert saw_a.status in ("OPTIMAL", "FEASIBLE")
    assert saw_b.status in ("OPTIMAL", "FEASIBLE")
    assert (
        saw_a.rule_report["DropOffStrategy"]["penalty"]
        == saw_b.rule_report["DropOffStrategy"]["penalty"]
    )

    angle_rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "strategy_id": "SAWTOOTH_ANGLE",
                "surface_guard_rows": 0,
                "valley_count_weight": 1,
                "valley_depth_weight": 1,
                "angle_valley_count_weight": 1,
                "angle_valley_depth_weight": 1,
            },
        )
    )
    angle_a = _solve_case(T, rule=angle_rule, targets=targets, fixed_grid=grid_a)
    angle_b = _solve_case(T, rule=angle_rule, targets=targets, fixed_grid=grid_b)
    assert angle_a.status in ("OPTIMAL", "FEASIBLE")
    assert angle_b.status in ("OPTIMAL", "FEASIBLE")
    assert (
        angle_b.rule_report["DropOffStrategy"]["penalty"]
        < angle_a.rule_report["DropOffStrategy"]["penalty"]
    )


def test_ply_drop_alternation_penalizes_staircase():
    """PLY_DROP_ALTERNATION assigns higher penalty to a staircase (grid_a) than a scrambled pattern (grid_b)."""
    # grid_a: 90° drops at rows 0,1,2,3 forming a perfect staircase across boundaries.
    grid_a = [
        ["90", "DROP", "DROP", "DROP", "DROP"],  # b0: row0 drops
        ["90", "90", "DROP", "DROP", "DROP"],  # b1: row1 drops
        ["90", "90", "90", "DROP", "DROP"],  # b2: row2 drops
        ["90", "90", "90", "90", "DROP"],  # b3: row3 drops
        ["+45", "+45", "+45", "+45", "+45"],
        ["+45", "+45", "+45", "+45", "+45"],
        ["0", "0", "0", "0", "DROP"],  # b3
        ["0", "0", "0", "DROP", "DROP"],  # b2
        ["0", "0", "DROP", "DROP", "DROP"],  # b1
        ["0", "DROP", "DROP", "DROP", "DROP"],  # b0
    ]
    # grid_b: 90° drops at rows 3,0,2,1 — scrambled, no adjacent-row staircase.
    grid_b = [
        ["90", "90", "DROP", "DROP", "DROP"],  # b1 (row0 drops at b1)
        ["90", "90", "90", "90", "DROP"],  # b3 (row1 drops at b3)
        ["90", "90", "90", "DROP", "DROP"],  # b2 (row2 drops at b2)
        ["90", "DROP", "DROP", "DROP", "DROP"],  # b0 (row3 drops at b0)
        ["+45", "+45", "+45", "+45", "+45"],
        ["+45", "+45", "+45", "+45", "+45"],
        ["0", "0", "0", "0", "DROP"],  # b3
        ["0", "0", "0", "DROP", "DROP"],  # b2
        ["0", "0", "DROP", "DROP", "DROP"],  # b1
        ["0", "DROP", "DROP", "DROP", "DROP"],  # b0
    ]

    T = [10, 8, 6, 4, 2]
    targets = _targets_from_grid(grid_a)

    # Scoring sanity: staircase has more cross-boundary same-angle hits.
    m_a = drop_quality_metrics(grid_a, surface_guard_rows=0)["totals"]
    m_b = drop_quality_metrics(grid_b, surface_guard_rows=0)["totals"]
    assert m_a["cross_boundary_same_angle"] > m_b["cross_boundary_same_angle"]
    assert m_a["alternation_conflicts"] > m_b["alternation_conflicts"]

    cross_rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "strategy_id": "PLY_DROP_ALTERNATION",
                "surface_guard_rows": 0,
                "cross_boundary_weight": 1,
            },
        )
    )
    cross_a = _solve_case(T, rule=cross_rule, targets=targets, fixed_grid=grid_a)
    cross_b = _solve_case(T, rule=cross_rule, targets=targets, fixed_grid=grid_b)
    assert cross_a.status in ("OPTIMAL", "FEASIBLE")
    assert cross_b.status in ("OPTIMAL", "FEASIBLE")
    assert (
        cross_a.rule_report["DropOffStrategy"]["penalty"]
        > cross_b.rule_report["DropOffStrategy"]["penalty"]
    )
    assert (
        cross_a.rule_report["DropOffStrategy"]["strategy_id_normalized"]
        == "PLY_DROP_ALTERNATION"
    )
