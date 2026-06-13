import pytest

from sst.api.basic_mode_service import solve_basic_mode


pytestmark = pytest.mark.unit


def _base_request():
    return {
        "panels": [
            {"name": "P1", "count0": 1, "count90": 1, "count45": 1, "countm45": 1},
            {"name": "P2", "count0": 1, "count90": 1, "count45": 0, "countm45": 0},
        ],
        "rules": [],
        "solve": {
            "mode": "single_best",
            "time_limit_s": 0.2,
            "slice_time_s": 0.05,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 2,
        },
    }


def _error_codes(response):
    return {err["code"] for err in response.to_dict().get("errors", [])}


def test_basic_mode_validation_panel_order():
    request = _base_request()
    request["panels"] = [
        {"name": "P1", "count0": 1, "count90": 0, "count45": 0, "countm45": 0},
        {"name": "P2", "count0": 2, "count90": 0, "count45": 0, "countm45": 0},
    ]
    response = solve_basic_mode(request)
    assert response.status == "INVALID_INPUT"
    assert "PANEL_ORDER_INVALID" in _error_codes(response)


def test_basic_mode_validation_negative_counts():
    request = _base_request()
    request["panels"][0]["count90"] = -1
    response = solve_basic_mode(request)
    assert response.status == "INVALID_INPUT"
    assert "PANEL_COUNT_NEGATIVE" in _error_codes(response)


def test_basic_mode_validation_symmetry_parity():
    request = _base_request()
    request["rules"] = [{"name": "Symmetry", "mode": "HARD"}]
    request["panels"][0]["count45"] = 3
    response = solve_basic_mode(request)
    assert response.status == "INVALID_INPUT"
    assert "SYMMETRY_PARITY_INVALID" in _error_codes(response)


def test_basic_mode_validation_balance_hard():
    request = _base_request()
    request["rules"] = [{"name": "Balance", "mode": "HARD"}]
    request["panels"][0]["count45"] = 2
    request["panels"][0]["countm45"] = 0
    response = solve_basic_mode(request)
    data = response.to_dict()
    assert response.status == "OK"
    warning_codes = {warn["code"] for warn in data.get("warnings", [])}
    assert "BALANCE_MISMATCH" in warning_codes
    assert "RULE_VALIDATION_ONLY" in warning_codes


def test_basic_mode_warns_on_soft_not_supported_rule():
    request = _base_request()
    request["rules"] = [
        {"name": "MaxGrouping", "mode": "SOFT", "params": {"max_group": 3}}
    ]
    response = solve_basic_mode(request)
    data = response.to_dict()
    warnings = {warn["code"] for warn in data.get("warnings", [])}
    assert "RULE_SOFT_NOT_SUPPORTED" in warnings
    warning = next(
        warn for warn in data["warnings"] if warn["code"] == "RULE_SOFT_NOT_SUPPORTED"
    )
    assert warning["rule_name"] == "MaxGrouping"
    assert warning["requested_mode"] == "SOFT"
    assert warning["applied_mode"] == "HARD"
    assert warning["reason"] == "supports_soft=false"


def test_basic_mode_warns_on_hard_unsupported_rule():
    request = _base_request()
    request["panels"] = [
        {"name": "P1", "count0": 2, "count90": 0, "count45": 3, "countm45": 3}
    ]
    request["rules"] = [{"name": "BucklingPlacement", "mode": "HARD", "weight": 5}]
    # This path builds additional soft penalties; give CP-SAT a small but stable budget.
    request["solve"]["time_limit_s"] = 0.6
    response = solve_basic_mode(request)
    data = response.to_dict()
    assert response.status == "OK"
    warnings = {warn["code"] for warn in data.get("warnings", [])}
    assert "RULE_HARD_UNSUPPORTED" in warnings
    warning = next(
        warn for warn in data["warnings"] if warn["code"] == "RULE_HARD_UNSUPPORTED"
    )
    assert warning["rule_name"] == "BucklingPlacement"
    assert warning["message"] == "BucklingPlacement is SOFT-only; applied as SOFT."
    assert warning["requested_mode"] == "HARD"
    assert warning["applied_mode"] == "SOFT"
    penalty = data["solutions"][0]["rule_report"]["BucklingPlacement"]["penalty"]
    assert penalty > 0


def test_basic_mode_surface_plies_infeasible_thickness():
    request = _base_request()
    request["panels"] = [
        {"name": "P1", "count0": 1, "count90": 1, "count45": 1, "countm45": 0}
    ]
    request["rules"] = [
        {
            "name": "ExternalPlies",
            "mode": "HARD",
            "params": {
                "n_surface_plies": 2,
                "both_surfaces": True,
                "order_plus_minus": True,
                "order_minus_plus": True,
            },
        }
    ]
    response = solve_basic_mode(request)
    assert response.status == "INVALID_INPUT"
    assert "SURFACE_PLIES_INFEASIBLE" in _error_codes(response)


def test_basic_mode_no_near_midplane_drop_infeasible_thickness():
    request = _base_request()
    request["panels"] = [
        {"name": "P1", "count0": 6, "count90": 0, "count45": 0, "countm45": 0},
        {"name": "P2", "count0": 3, "count90": 0, "count45": 0, "countm45": 0},
    ]
    request["rules"] = [
        {"name": "NoNearMidplaneDrop", "mode": "HARD", "params": {"n_core": 2}}
    ]
    response = solve_basic_mode(request)
    assert response.status == "INVALID_INPUT"
    assert "CORE_NO_DROP_MIN_THICKNESS_VIOLATION" in _error_codes(response)
    data = response.to_dict()
    issue = next(
        err
        for err in data.get("errors", [])
        if err.get("code") == "CORE_NO_DROP_MIN_THICKNESS_VIOLATION"
    )
    assert issue.get("rule_name") == "NoNearMidplaneDrop"
    details = issue.get("details", {})
    assert details.get("n_core") == 2
    assert (
        details.get("required_protected_rows") == 4
    )  # R_full=6, n_core=2 => 4 core rows
    assert details.get("thickness") == 3


def test_basic_mode_valid_locks_are_applied():
    request = _base_request()
    request["locks"] = [{"row": 0, "panel": 0, "value": "90"}]
    response = solve_basic_mode(request)
    assert response.status == "OK"
    data = response.to_dict()
    assert data["solutions"]
    assert data["solutions"][0]["grid"][0][0] == "90"


def test_basic_mode_lock_out_of_bounds_invalid():
    request = _base_request()
    request["locks"] = [{"row": 99, "panel": 0, "value": "90"}]
    response = solve_basic_mode(request)
    assert response.status == "INVALID_INPUT"
    assert "LOCK_INDEX_OUT_OF_BOUNDS" in _error_codes(response)


def test_basic_mode_lock_duplicate_conflict_invalid():
    request = _base_request()
    request["locks"] = [
        {"row": 0, "panel": 0, "value": "90"},
        {"row": 0, "panel": 0, "value": "0"},
    ]
    response = solve_basic_mode(request)
    assert response.status == "INVALID_INPUT"
    assert "LOCK_DUPLICATE_CONFLICT" in _error_codes(response)


def test_basic_mode_lock_exceeds_target_invalid():
    request = _base_request()
    request["locks"] = [
        {"row": 0, "panel": 0, "value": "90"},
        {"row": 1, "panel": 0, "value": "90"},
    ]
    response = solve_basic_mode(request)
    assert response.status == "INVALID_INPUT"
    assert "CONSTRAINT_INFEASIBLE" in _error_codes(response)


def test_basic_mode_lock_symmetry_conflict_invalid():
    request = _base_request()
    request["rules"] = [{"name": "Symmetry", "enabled": True, "mode": "HARD"}]
    request["locks"] = [
        {"row": 0, "panel": 0, "value": "90"},
        {"row": 3, "panel": 0, "value": "0"},
    ]
    response = solve_basic_mode(request)
    assert response.status == "INVALID_INPUT"
    assert "CONSTRAINT_INFEASIBLE" in _error_codes(response)
