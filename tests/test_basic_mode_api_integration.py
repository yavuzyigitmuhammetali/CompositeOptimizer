import json

import pytest

from sst.api.basic_mode_service import solve_basic_mode
from tests.utils import counts_per_panel, drop_monotonic, is_symmetric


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


def _disorientation_ok(grid):
    forbidden = {
        ("0", "90"),
        ("90", "0"),
        ("+45", "-45"),
        ("-45", "+45"),
    }
    R = len(grid)
    P = len(grid[0])
    for p in range(P):
        active_rows = [r for r in range(R) if grid[r][p] != "DROP"]
        for r, k in zip(active_rows, active_rows[1:]):
            pair = (grid[r][p], grid[k][p])
            if pair in forbidden:
                return False
    return True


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


def test_basic_mode_general_disorientation_and_surface_plies_hard():
    request = {
        "panels": [
            {"name": "P1", "count0": 0, "count90": 0, "count45": 6, "countm45": 0},
            {"name": "P2", "count0": 0, "count90": 0, "count45": 4, "countm45": 0},
        ],
        "rules": [
            {"name": "Symmetry", "mode": "HARD"},
            {
                "name": "GeneralDisorientation",
                "mode": "HARD",
                "params": {"max_delta_deg": 45},
            },
            {
                "name": "ExternalPlies",
                "mode": "HARD",
                "params": {
                    "n_surface_plies": 2,
                    "both_surfaces": True,
                    "require_no_drop": True,
                },
            },
        ],
        "solve": {
            "mode": "single_best",
            "time_limit_s": 0.4,
            "slice_time_s": 0.1,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 7,
        },
    }
    response = solve_basic_mode(request)
    data = response.to_dict()
    assert data["status"] == "OK"
    grid = data["solutions"][0]["grid"]
    assert drop_monotonic(grid)
    assert is_symmetric(grid)
    panel_counts = counts_per_panel(grid)
    assert panel_counts == [
        {"0": 0, "90": 0, "+45": 6, "-45": 0},
        {"0": 0, "90": 0, "+45": 4, "-45": 0},
    ]
    R = len(grid)
    for r in [0, 1, R - 2, R - 1]:
        for p in range(2):
            assert grid[r][p] in ("+45", "-45")
    assert _disorientation_ok(grid)
