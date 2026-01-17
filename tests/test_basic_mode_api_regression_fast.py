import pytest

from sst.api.basic_mode_service import solve_basic_mode
from tests.utils import counts_per_panel, drop_monotonic, is_symmetric


pytestmark = pytest.mark.integration


def test_basic_mode_multi_panel_invariants_symmetry():
    panels = [
        {"name": "P1", "count0": 3, "count90": 2, "count45": 0, "countm45": 0},
        {"name": "P2", "count0": 1, "count90": 2, "count45": 0, "countm45": 0},
    ]
    request = {
        "panels": panels,
        "rules": [{"name": "Symmetry", "mode": "HARD"}],
        "solve": {
            "mode": "single_best",
            "time_limit_s": 0.3,
            "slice_time_s": 0.1,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 1,
        },
    }
    response = solve_basic_mode(request)
    data = response.to_dict()
    assert data["status"] == "OK"
    grid = data["solutions"][0]["grid"]
    counts = counts_per_panel(grid)

    expected_counts = [
        {"0": 3, "90": 2, "+45": 0, "-45": 0},
        {"0": 1, "90": 2, "+45": 0, "-45": 0},
    ]
    assert counts == expected_counts

    thicknesses = [sum(panel.values()) for panel in expected_counts]
    assert thicknesses[0] >= thicknesses[1]
    assert drop_monotonic(grid)
    assert is_symmetric(grid)

    r_full = max(thicknesses)
    mid = r_full // 2
    for idx, t in enumerate(thicknesses):
        if t % 2 == 1:
            assert grid[mid][idx] == "0"
