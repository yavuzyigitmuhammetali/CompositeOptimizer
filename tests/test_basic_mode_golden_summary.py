import json
from copy import deepcopy

import pytest

from sst.api.basic_mode_service import solve_basic_mode
from tests.utils import counts_per_panel


pytestmark = pytest.mark.smoke


def _load_json(path: str):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _targets_from_request(req):
    targets = []
    for panel in req["panels"]:
        targets.append(
            {
                "0": panel.get("count0", 0),
                "90": panel.get("count90", 0),
                "+45": panel.get("count45", 0),
                "-45": panel.get("countm45", 0),
            }
        )
    return targets


def test_basic_mode_golden_summary_table2():
    request = _load_json("examples/basic_mode/table2_request.json")
    golden = _load_json("artifacts/basic_mode_images/table2.json")

    assert golden.get("targets")
    assert golden.get("panels")

    assert _targets_from_request(request) == golden["targets"]
    assert [sum(t.values()) for t in golden["targets"]] == golden["panels"]

    req_rules = [
        rule.get("name")
        for rule in request.get("rules", [])
        if rule.get("name") != "NoSurfaceDrop"
    ]
    golden_rules = [rule.get("name") for rule in golden.get("rules", [])]
    assert req_rules == golden_rules

    target_subset = [golden["targets"][-1]]
    run_request = deepcopy(request)
    run_request["panels"] = [
        {
            "name": "P1",
            "count0": target_subset[0]["0"],
            "count90": target_subset[0]["90"],
            "count45": target_subset[0]["+45"],
            "countm45": target_subset[0]["-45"],
        }
    ]
    run_request["solve"] = {
        "mode": "single_best",
        # This golden test checks feasibility/shape, not solver speed. Keep the
        # budget roomy enough for loaded Windows CI runners.
        "time_limit_s": 8.0,
        "slice_time_s": 0.2,
        "deterministic": True,
        "num_search_workers": 1,
        "random_seed": 1,
    }
    response = solve_basic_mode(run_request).to_dict()
    assert response["status"] == "OK"
    assert response["solutions"]

    grid = response["solutions"][0]["grid"]
    counts = counts_per_panel(grid)
    assert counts == target_subset
    assert len(grid) == sum(target_subset[0].values())
    assert len(grid[0]) == 1

    validation_only = {"Balance", "OrientationPercentage"}
    golden_rule_report = set(golden.get("rule_report", {}).keys()) - validation_only
    returned_rule_report = set(response["solutions"][0].get("rule_report", {}).keys())
    assert golden_rule_report.issubset(returned_rule_report)
