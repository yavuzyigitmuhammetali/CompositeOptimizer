import json

import pytest

from sst.api.basic_mode_service import solve_basic_mode
from sst.scoring.compliance import disorientation_ok, surface_plies_ok
from tests.utils import counts_per_panel, drop_monotonic, is_symmetric


pytestmark = pytest.mark.integration


def _load_table(name: str):
    with open(
        f"artifacts/basic_mode_images/{name}.json", "r", encoding="utf-8"
    ) as handle:
        return json.load(handle)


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


def test_basic_mode_regression_table_rules_fast_subset():
    table = _load_table("table1")
    rules_by_name = {rule["name"]: rule for rule in table.get("rules", [])}
    assert "GeneralDisorientation" in rules_by_name
    assert "ExternalPlies" in rules_by_name
    ext_params = rules_by_name["ExternalPlies"].get("params", {})
    assert ext_params.get("n_surface_plies") == 2
    assert ext_params.get("both_surfaces") is True
    assert ext_params.get("require_no_drop") is True
    assert set(ext_params.get("allowed_surface_angles", [])) == {"+45", "-45"}
    targets = table["targets"][-1:]
    panels = []
    for idx, counts in enumerate(targets):
        panels.append(
            {
                "name": f"P{idx+1}",
                "count0": counts.get("0", 0),
                "count90": counts.get("90", 0),
                "count45": counts.get("+45", 0),
                "countm45": counts.get("-45", 0),
            }
        )
    request = {
        "panels": panels,
        "rules": table.get("rules", []),
        "solve": {
            "mode": "single_best",
            "time_limit_s": 1.2,
            "slice_time_s": 0.2,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 2,
        },
    }
    response = solve_basic_mode(request)
    data = response.to_dict()
    assert data["status"] == "OK"
    grid = data["solutions"][0]["grid"]
    assert drop_monotonic(grid)
    assert is_symmetric(grid)
    if rules_by_name["ExternalPlies"].get("mode", "").upper() == "HARD":
        assert surface_plies_ok(
            grid,
            n_surface=2,
            both_surfaces=True,
            require_no_drop=True,
            allowed={"+45", "-45"},
        )
    if rules_by_name["GeneralDisorientation"].get("mode", "").upper() == "HARD":
        assert disorientation_ok(grid, max_delta=45)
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


def test_basic_mode_regression_table2_rules_fast_subset():
    table = _load_table("table2")
    rules_by_name = {rule["name"]: rule for rule in table.get("rules", [])}
    assert "GeneralDisorientation" in rules_by_name
    assert "ExternalPlies" in rules_by_name
    ext_params = rules_by_name["ExternalPlies"].get("params", {})
    assert ext_params.get("n_surface_plies") == 2
    assert ext_params.get("both_surfaces") is True
    assert ext_params.get("require_no_drop") is True
    assert set(ext_params.get("allowed_surface_angles", [])) == {"+45", "-45"}
    targets = table["targets"][-1:]
    panels = []
    for idx, counts in enumerate(targets):
        panels.append(
            {
                "name": f"P{idx+1}",
                "count0": counts.get("0", 0),
                "count90": counts.get("90", 0),
                "count45": counts.get("+45", 0),
                "countm45": counts.get("-45", 0),
            }
        )
    request = {
        "panels": panels,
        "rules": table.get("rules", []),
        "solve": {
            "mode": "single_best",
            "time_limit_s": 1.2,
            "slice_time_s": 0.2,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 3,
        },
    }
    response = solve_basic_mode(request)
    data = response.to_dict()
    assert data["status"] == "OK"
    grid = data["solutions"][0]["grid"]
    assert drop_monotonic(grid)
    assert is_symmetric(grid)
    if rules_by_name["ExternalPlies"].get("mode", "").upper() == "HARD":
        assert surface_plies_ok(
            grid,
            n_surface=2,
            both_surfaces=True,
            require_no_drop=True,
            allowed={"+45", "-45"},
        )
    if rules_by_name["GeneralDisorientation"].get("mode", "").upper() == "HARD":
        assert disorientation_ok(grid, max_delta=45)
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
