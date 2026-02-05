import pytest

from sst.api.basic_mode_service import solve_basic_mode


pytestmark = pytest.mark.integration


def _request(mode: str):
    return {
        "panels": [
            {"name": "P1", "count0": 1, "count90": 1, "count45": 1, "countm45": 1},
            {"name": "P2", "count0": 1, "count90": 1, "count45": 0, "countm45": 0},
        ],
        "rules": [{"name": "Balance", "mode": "SOFT", "weight": 5}],
        # Intentionally omit drop_off: Basic Mode should inject default FAST strategy.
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


@pytest.mark.parametrize("mode", ["single_best", "timed"])
def test_basic_mode_callback_and_default_dropoff_does_not_crash(mode: str):
    response = solve_basic_mode(_request(mode))
    payload = response.to_dict()
    assert payload["status"] == "OK"
    assert payload["solutions"]
