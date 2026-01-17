import json

import pytest

from sst.api.basic_mode_service import solve_basic_mode
from tests.utils import counts_per_panel, drop_monotonic


pytestmark = pytest.mark.integration


def _base_request(mode: str):
    return {
        "panels": [
            {"name": "P1", "count0": 1, "count90": 1, "count45": 1, "countm45": 1},
            {"name": "P2", "count0": 1, "count90": 1, "count45": 0, "countm45": 0},
        ],
        "rules": [{"name": "Balance", "mode": "SOFT", "weight": 5}],
        "solve": {
            "mode": mode,
            "time_limit_s": 0.2,
            "slice_time_s": 0.05,
            "total_time_budget_s": 0.3,
            "per_attempt_cut_time_s": 0.1,
            "n_best": 2,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 3,
        },
    }


def _assert_solution_valid(response, request):
    data = response.to_dict()
    assert data["status"] == "OK"
    assert data["api_version"] == "basic_mode_api_v1"
    assert data["solutions"]
    counts = [
        {
            "0": p["count0"],
            "90": p["count90"],
            "+45": p["count45"],
            "-45": p["countm45"],
        }
        for p in request["panels"]
    ]
    for sol in data["solutions"]:
        grid = sol["grid"]
        assert drop_monotonic(grid)
        panel_counts = counts_per_panel(grid)
        for p_idx, panel_count in enumerate(panel_counts):
            assert panel_count == counts[p_idx]
        assert "rule_report" in sol
    json.dumps(data)


def test_basic_mode_single_best_happy():
    request = _base_request("single_best")
    response = solve_basic_mode(request)
    _assert_solution_valid(response, request)


def test_basic_mode_timed_happy():
    request = _base_request("timed")
    response = solve_basic_mode(request)
    _assert_solution_valid(response, request)


def test_basic_mode_n_best_happy():
    request = _base_request("n_best")
    response = solve_basic_mode(request)
    _assert_solution_valid(response, request)
    assert len(response.to_dict()["solutions"]) <= 2
