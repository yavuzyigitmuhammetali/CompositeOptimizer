import json

import pytest

from sst.api.basic_mode_service import solve_basic_mode
from tests.utils import counts_per_panel, drop_monotonic, is_symmetric


pytestmark = pytest.mark.integration


def surface_plies_ok(
    grid,
    *,
    n_surface: int = 2,
    both_surfaces: bool = True,
    require_no_drop: bool = True,
    allowed_orders=None,
):
    if not grid:
        return True
    if n_surface <= 0:
        return True
    if allowed_orders is None:
        allowed_orders = {"+45/-45", "-45/+45"}
    if isinstance(allowed_orders, str):
        allowed_orders = {allowed_orders}
    rows = len(grid)
    panels = len(grid[0])

    def _order_key(a: str, b: str):
        if a == "+45" and b == "-45":
            return "+45/-45"
        if a == "-45" and b == "+45":
            return "-45/+45"
        return None

    for p in range(panels):
        active_rows = [r for r in range(rows) if grid[r][p] != "DROP"]
        if require_no_drop and len(active_rows) < n_surface:
            return False
        if both_surfaces and require_no_drop and len(active_rows) < 2 * n_surface:
            return False
        if len(active_rows) >= 2:
            key = _order_key(grid[active_rows[0]][p], grid[active_rows[1]][p])
            if key not in allowed_orders:
                return False
        if both_surfaces:
            if len(active_rows) >= 2:
                key = _order_key(grid[active_rows[-1]][p], grid[active_rows[-2]][p])
                if key not in allowed_orders:
                    return False
    return True


def disorientation_ok(grid, max_delta: int = 45) -> bool:
    if not grid:
        return True
    angle_deg = {"0": 0.0, "90": 90.0, "+45": 45.0, "-45": -45.0}
    rows = len(grid)
    panels = len(grid[0])
    for p in range(panels):
        active = [grid[r][p] for r in range(rows) if grid[r][p] != "DROP"]
        for a, b in zip(active, active[1:]):
            da = angle_deg.get(a)
            db = angle_deg.get(b)
            if da is None or db is None:
                continue
            diff = abs(da - db)
            diff = min(diff, abs(diff - 180.0), abs(diff + 180.0))
            if diff > max_delta + 1e-9:
                return False
    return True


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
    if "require_no_drop" in ext_params:
        assert ext_params.get("require_no_drop") is True
    else:
        assert "NoSurfaceDrop" in rules_by_name
    if ext_params.get("allowed_orders") is not None:
        assert set(ext_params.get("allowed_orders", [])) >= {"+45/-45", "-45/+45"}
    else:
        assert set(ext_params.get("allowed_surface_angles", [])) == {"+45", "-45"}
    targets = table["targets"][-1:]
    panels = []
    for idx, counts in enumerate(targets):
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
            allowed_orders={"+45/-45", "-45/+45"},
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
    if "require_no_drop" in ext_params:
        assert ext_params.get("require_no_drop") is True
    else:
        assert "NoSurfaceDrop" in rules_by_name
    if ext_params.get("allowed_orders") is not None:
        assert set(ext_params.get("allowed_orders", [])) >= {"+45/-45", "-45/+45"}
    else:
        assert set(ext_params.get("allowed_surface_angles", [])) == {"+45", "-45"}
    assert table.get("status") in {"FEASIBLE", "OPTIMAL"}
    assert table.get("best_solution_status") in {"FEASIBLE", "OPTIMAL"}
    assert table.get("solutions_in_pool", 0) >= 1
    assert "table2.png" in table.get("rendered_images", [])
    assert isinstance(table.get("objective_value"), int)
    rule_report = table.get("rule_report", {})
    assert "ExternalPlies" in rule_report
    assert "GeneralDisorientation" in rule_report
    assert rule_report["ExternalPlies"].get("penalty") == 0
    grid = table.get("best_grid")
    assert isinstance(grid, list)
    if grid and grid[0] and len(grid[0]) > 1:
        grid = [[row[-1]] for row in grid]
    targets = table["targets"][-1:]
    expected_counts = [
        {
            "0": counts.get("0", 0),
            "90": counts.get("90", 0),
            "+45": counts.get("+45", 0),
            "-45": counts.get("-45", 0),
        }
        for counts in targets
    ]
    assert drop_monotonic(grid)
    assert is_symmetric(grid)
    if rules_by_name["ExternalPlies"].get("mode", "").upper() == "HARD":
        assert surface_plies_ok(
            grid,
            n_surface=2,
            both_surfaces=True,
            require_no_drop=True,
            allowed_orders={"+45/-45", "-45/+45"},
        )
    if rules_by_name["GeneralDisorientation"].get("mode", "").upper() == "HARD":
        assert disorientation_ok(grid, max_delta=45)
    assert counts_per_panel(grid) == expected_counts


def test_basic_mode_smoke_boeing_rules_fast():
    panels = [{"name": "P1", "count0": 2, "count90": 0, "count45": 2, "countm45": 2}]
    rules = [
        {
            "name": "ExternalPlies",
            "mode": "HARD",
            "params": {
                "n_surface_plies": 2,
                "both_surfaces": True,
                "order_plus_minus": True,
                "order_minus_plus": True,
            },
        },
        {
            "name": "NoSurfaceDrop",
            "mode": "HARD",
            "params": {"n_surface": 2, "profile": "linear"},
        },
        {
            "name": "GeneralDisorientation",
            "mode": "HARD",
            "params": {"max_delta_deg": 90},
        },
    ]
    request = {
        "panels": panels,
        "rules": rules,
        "solve": {
            "mode": "single_best",
            "time_limit_s": 0.4,
            "slice_time_s": 0.1,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 1,
        },
    }
    response = solve_basic_mode(request)
    data = response.to_dict()
    assert data["status"] == "OK"
    assert data["solutions"]
    grid = data["solutions"][0]["grid"]
    assert counts_per_panel(grid) == [{"0": 2, "90": 0, "+45": 2, "-45": 2}]
    assert surface_plies_ok(
        grid,
        n_surface=2,
        both_surfaces=True,
        require_no_drop=True,
        allowed_orders={"+45/-45", "-45/+45"},
    )
    assert disorientation_ok(grid, max_delta=90)
