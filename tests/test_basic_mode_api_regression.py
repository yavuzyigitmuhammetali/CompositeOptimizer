import json

import pytest

from sst.api.basic_mode_service import solve_basic_mode
from tests.utils import counts_per_panel, drop_monotonic, is_symmetric


pytestmark = pytest.mark.slow


def _load_table1():
    with open(
        "artifacts/basic_mode_images/table1.json", "r", encoding="utf-8"
    ) as handle:
        return json.load(handle)


def test_basic_mode_regression_table1_invariants():
    data = _load_table1()
    # Use the thinnest panel from table1 to keep runtime reasonable in slow tests.
    target_subset = data["targets"][-1:]
    panels = []
    for idx, counts in enumerate(target_subset):
        panels.append(
            {
                "name": f"P{idx + 1}",
                "count0": counts.get("0", 0),
                "count90": counts.get("90", 0),
                "count45": counts.get("+45", 0),
                "countm45": counts.get("-45", 0),
            }
        )
    request = {
        "panels": panels,
        "rules": data.get("rules", []),
        "solve": {
            "mode": "single_best",
            "time_limit_s": 1.0,
            "slice_time_s": 0.2,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 1,
        },
    }
    response = solve_basic_mode(request)
    result = response.to_dict()
    assert result["status"] == "OK"
    assert result["solutions"]
    grid = result["solutions"][0]["grid"]
    assert drop_monotonic(grid)
    assert is_symmetric(grid)
    expected_counts = [
        {
            "0": p["count0"],
            "90": p["count90"],
            "+45": p["count45"],
            "-45": p["countm45"],
        }
        for p in panels
    ]
    assert counts_per_panel(grid) == expected_counts
    validation_only = {"Balance", "OrientationPercentage"}
    baseline_keys = set(data.get("rule_report", {}).keys()) - validation_only
    returned_keys = set(result["solutions"][0].get("rule_report", {}).keys())
    assert baseline_keys.issubset(returned_keys)
