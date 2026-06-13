import pytest

from sst_scoring import drop_quality_metrics


pytestmark = pytest.mark.unit


def test_drop_quality_metrics_basic():
    grid = [
        ["0", "0"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "0"],
    ]
    metrics = drop_quality_metrics(grid, surface_guard_rows=1)
    assert metrics["per_boundary"]
    per = metrics["per_boundary"][0]
    assert per["total_drops"] == 2
    assert per["adjacent_drop_pairs"] == 1
    assert per["max_consecutive"] == 2
    assert per["surface_drop_count"] == 0
    assert per["sum_idx"] == 3
    assert per["avg_depth"] == 1.5
    totals = metrics["totals"]
    assert totals["valley_count"] == 0
    assert totals["valley_depth_total"] == 0
    assert totals["alternation_conflicts"] == 0


def test_drop_quality_metrics_same_angle_order_conflicts_distinguish_monotone_from_broken():
    monotone = [
        ["+45", "+45", "+45"],
        ["90", "90", "90"],
        ["90", "90", "DROP"],
        ["90", "DROP", "DROP"],
        ["+45", "+45", "+45"],
    ]
    broken = [
        ["+45", "+45", "+45"],
        ["90", "90", "90"],
        ["90", "DROP", "DROP"],
        ["90", "90", "DROP"],
        ["+45", "+45", "+45"],
    ]

    m_monotone = drop_quality_metrics(monotone, surface_guard_rows=0)["totals"]
    m_broken = drop_quality_metrics(broken, surface_guard_rows=0)["totals"]

    assert (
        m_monotone["same_angle_order_conflicts"]
        > m_broken["same_angle_order_conflicts"]
    )
    assert m_monotone["alternation_conflicts"] == m_broken["alternation_conflicts"]


def test_drop_quality_metrics_same_angle_order_window_is_configurable():
    monotone = [
        ["90", "90", "90", "90", "90"],
        ["90", "90", "90", "90", "DROP"],
        ["90", "90", "90", "DROP", "DROP"],
        ["90", "90", "DROP", "DROP", "DROP"],
        ["90", "DROP", "DROP", "DROP", "DROP"],
    ]

    totals_3 = drop_quality_metrics(
        monotone, surface_guard_rows=0, same_angle_order_window=3
    )["totals"]
    totals_5 = drop_quality_metrics(
        monotone, surface_guard_rows=0, same_angle_order_window=5
    )["totals"]

    assert totals_3["same_angle_order_conflicts"] == 3
    assert totals_5["same_angle_order_conflicts"] == 1
    assert totals_3["alternation_conflicts"] == totals_5["alternation_conflicts"] == 3
