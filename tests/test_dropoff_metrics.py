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
