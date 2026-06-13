import pytest

from sst.api.basic_mode_service import solve_basic_mode


pytestmark = pytest.mark.unit


def _base_solve():
    return {
        "mode": "single_best",
        "time_limit_s": 0.2,
        "slice_time_s": 0.05,
        "deterministic": True,
        "num_search_workers": 1,
        "random_seed": 7,
    }


def _warnings(response):
    return response.to_dict().get("warnings", [])


def test_basic_mode_orientation_percentage_warns_on_violation():
    request = {
        "panels": [
            {"name": "P1", "count0": 8, "count90": 1, "count45": 1, "countm45": 0}
        ],
        "rules": [
            {
                "name": "OrientationPercentage",
                "mode": "SOFT",
                "params": {"min_pct": 0.08, "max_pct": 0.67},
            }
        ],
        "solve": _base_solve(),
    }
    response = solve_basic_mode(request)
    assert response.status == "OK"
    warnings = _warnings(response)
    codes = {warn["code"] for warn in warnings}
    assert "ORIENTATION_PERCENTAGE_VIOLATION" in codes
    message = next(
        warn["message"]
        for warn in warnings
        if warn["code"] == "ORIENTATION_PERCENTAGE_VIOLATION"
    )
    assert "Panel 1" in message
    assert "Total=10" in message
    assert "0: 8" in message
    assert "Active bounds: [8%, 67%]" in message


def test_basic_mode_orientation_percentage_ok_distribution():
    request = {
        "panels": [
            {"name": "P1", "count0": 1, "count90": 3, "count45": 4, "countm45": 4}
        ],
        "rules": [
            {
                "name": "OrientationPercentage",
                "mode": "SOFT",
                "params": {"min_pct": 0.08, "max_pct": 0.67},
            }
        ],
        "solve": _base_solve(),
    }
    response = solve_basic_mode(request)
    warnings = _warnings(response)
    codes = {warn["code"] for warn in warnings}
    assert "ORIENTATION_PERCENTAGE_VIOLATION" not in codes


def test_basic_mode_orientation_percentage_allow_max80():
    request = {
        "panels": [
            {"name": "P1", "count0": 2, "count90": 2, "count45": 8, "countm45": 8}
        ],
        "rules": [
            {
                "name": "OrientationPercentage",
                "mode": "SOFT",
                "params": {"allow_special_max80": True},
            }
        ],
        "solve": _base_solve(),
    }
    response = solve_basic_mode(request)
    warnings = _warnings(response)
    codes = {warn["code"] for warn in warnings}
    assert "ORIENTATION_PERCENTAGE_VIOLATION" not in codes
