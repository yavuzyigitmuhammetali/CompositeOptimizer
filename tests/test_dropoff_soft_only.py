import pytest

from sst.api.basic_mode_service import solve_basic_mode
from tests.utils import counts_per_panel


pytestmark = pytest.mark.integration


def _base_request(drop_off):
    return {
        "panels": [
            {"name": "P1", "count0": 3, "count90": 0, "count45": 0, "countm45": 0},
            {"name": "P2", "count0": 2, "count90": 0, "count45": 0, "countm45": 0},
        ],
        "rules": [],
        "drop_off": drop_off,
        "solve": {
            "mode": "single_best",
            "time_limit_s": 0.3,
            "slice_time_s": 0.1,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 1,
        },
    }


def test_dropoff_soft_only_does_not_change_feasibility():
    enabled_req = _base_request({"enabled": True, "strategy_id": "FAST", "weight": 5})
    disabled_req = _base_request({"enabled": False})

    enabled = solve_basic_mode(enabled_req).to_dict()
    disabled = solve_basic_mode(disabled_req).to_dict()

    assert enabled["status"] == "OK"
    assert disabled["status"] == "OK"
    assert enabled["solutions"] and disabled["solutions"]

    counts_enabled = counts_per_panel(enabled["solutions"][0]["grid"])
    counts_disabled = counts_per_panel(disabled["solutions"][0]["grid"])
    assert counts_enabled == counts_disabled
