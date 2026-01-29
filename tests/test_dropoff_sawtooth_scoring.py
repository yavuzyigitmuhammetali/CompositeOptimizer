import pytest

from sst_scoring import drop_quality_metrics


pytestmark = pytest.mark.unit


def _grid_from_drop_sets(R: int, P: int, drops_by_boundary):
    drop_at = [None] * R
    for b, rows in enumerate(drops_by_boundary):
        for r in rows:
            if drop_at[r] is not None:
                raise ValueError("row drops twice")
            drop_at[r] = b

    grid = []
    for r in range(R):
        row = []
        for p in range(P):
            b = drop_at[r]
            if b is None or p <= b:
                row.append("90")
            else:
                row.append("DROP")
        grid.append(row)
    return grid


def test_sawtooth_metrics_rank_jagged_better_than_staircase():
    # R=10 rows, P=6 panels => 5 boundaries, 3 candidate valley indices (b=1..3).
    R = 10
    P = 6
    staircase = _grid_from_drop_sets(
        R,
        P,
        drops_by_boundary=[
            [0, 1],  # mean=0.5
            [2, 3],  # mean=2.5
            [4, 5],  # mean=4.5
            [6, 7],  # mean=6.5
            [8, 9],  # mean=8.5 (monotone "staircase" -> no valleys)
        ],
    )
    jagged = _grid_from_drop_sets(
        R,
        P,
        drops_by_boundary=[
            [6, 7],  # mean=6.5
            [0, 1],  # mean=0.5 (valley)
            [8, 9],  # mean=8.5
            [2, 3],  # mean=2.5 (valley)
            [4, 5],  # mean=4.5
        ],
    )

    m_stair = drop_quality_metrics(staircase, surface_guard_rows=0)["totals"]
    m_jag = drop_quality_metrics(jagged, surface_guard_rows=0)["totals"]

    assert m_stair["valley_count"] < m_jag["valley_count"]
    assert m_stair["valley_depth_total"] < m_jag["valley_depth_total"]


def test_sawtooth_depth_metric_prefers_deeper_valleys_given_same_count():
    # R=6 rows, P=4 panels => 3 boundaries, only b=1 can be a valley.
    R = 6
    P = 4
    shallow = _grid_from_drop_sets(
        R,
        P,
        drops_by_boundary=[
            [3],  # mean=3
            [2],  # mean=2 (valley vs b0/b2)
            [4],  # mean=4
        ],
    )
    deep = _grid_from_drop_sets(
        R,
        P,
        drops_by_boundary=[
            [5],  # mean=5
            [0],  # mean=0 (deeper valley)
            [4],  # mean=4
        ],
    )

    m_shallow = drop_quality_metrics(shallow, surface_guard_rows=0)["totals"]
    m_deep = drop_quality_metrics(deep, surface_guard_rows=0)["totals"]

    assert m_shallow["valley_count"] == 1
    assert m_deep["valley_count"] == 1
    assert m_shallow["valley_depth_total"] < m_deep["valley_depth_total"]
