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
    metrics = drop_quality_metrics(grid, bin_count=2, cover_count=1, stagger_delta=1)
    assert metrics["per_boundary"]
    per = metrics["per_boundary"][0]
    assert per["total_drops"] == 2
    assert per["adjacent_drop_pairs"] == 1
    assert per["max_consecutive"] == 2
    assert per["surface_drop_count"] == 0
    assert per["midplane_symmetry_violations"] == 0
    assert per["bin_deviation_sum"] == 0
    assert per["cumulative_deviation_sum"] == 4
    totals = metrics["totals"]
    assert totals["cross_boundary_overlap"] == 0
