import pytest

from sst.api.basic_mode_service import solve_basic_mode, _parse_drop_off_config


pytestmark = pytest.mark.unit


def _base_request(drop_off):
    return {
        "panels": [
            {"name": "P1", "count0": 2, "count90": 0, "count45": 0, "countm45": 0},
            {"name": "P2", "count0": 1, "count90": 0, "count45": 0, "countm45": 0},
        ],
        "rules": [],
        "drop_off": drop_off,
        "solve": {
            "mode": "single_best",
            "time_limit_s": 0.2,
            "slice_time_s": 0.05,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 1,
        },
    }


def test_drop_off_strategy_precedence_top_level():
    request = _base_request(
        {"enabled": True, "strategy_id": "FAST", "params": {"strategy_id": "SAWTOOTH"}}
    )
    response = solve_basic_mode(request).to_dict()
    assert response["status"] == "OK"
    report = response["solutions"][0]["rule_report"]["DropOffStrategy"]
    assert report.get("strategy_id_normalized") == "FAST"
    notes = response["solutions"][0].get("notes", {})
    note = notes.get("DropOffStrategy", "")
    assert "drop_off.strategy_id overrides drop_off.params.strategy_id" in note


def test_drop_off_strategy_params_fallback():
    request = _base_request({"enabled": True, "params": {"strategy_id": "balanced"}})
    response = solve_basic_mode(request).to_dict()
    assert response["status"] == "OK"
    report = response["solutions"][0]["rule_report"]["DropOffStrategy"]
    assert report.get("strategy_id_normalized") == "SAWTOOTH"
    notes = response["solutions"][0].get("notes", {})
    note = notes.get("DropOffStrategy", "")
    assert "deprecated" in note.lower()


def test_drop_off_strategy_normalization():
    request = _base_request({"enabled": True, "strategy_id": "saw tooth"})
    response = solve_basic_mode(request).to_dict()
    assert response["status"] == "OK"
    report = response["solutions"][0]["rule_report"]["DropOffStrategy"]
    assert report.get("strategy_id_normalized") == "SAWTOOTH"


def test_drop_off_strategy_accepts_ply_drop_alternation():
    request = _base_request({"enabled": True, "strategy_id": "PLY_DROP_ALTERNATION"})
    response = solve_basic_mode(request).to_dict()
    assert response["status"] == "OK"
    report = response["solutions"][0]["rule_report"]["DropOffStrategy"]
    assert report.get("strategy_id_normalized") == "PLY_DROP_ALTERNATION"


def test_drop_off_strategy_accepts_same_angle_order_break():
    request = _base_request({"enabled": True, "strategy_id": "SAME_ANGLE_ORDER_BREAK"})
    response = solve_basic_mode(request).to_dict()
    assert response["status"] == "OK"
    report = response["solutions"][0]["rule_report"]["DropOffStrategy"]
    assert report.get("strategy_id_normalized") == "SAME_ANGLE_ORDER_BREAK"


def test_drop_off_same_angle_order_window_clamps_to_minimum():
    warnings = []
    cfg = _parse_drop_off_config(
        {
            "enabled": True,
            "strategy_id": "SAME_ANGLE_ORDER_BREAK",
            "params": {"same_angle_order_window": 2},
        },
        [],
        warnings,
        r_full=8,
    )
    assert cfg["params"]["same_angle_order_window"] == 3
    assert any(w.code == "DROP_OFF_PARAM_CLAMPED" for w in warnings)


def test_drop_off_legacy_sawtooth_cross_alias_maps_to_ply_drop_alternation():
    request = _base_request({"enabled": True, "strategy_id": "SAWTOOTH_CROSS"})
    response = solve_basic_mode(request).to_dict()
    assert response["status"] == "OK"
    report = response["solutions"][0]["rule_report"]["DropOffStrategy"]
    assert report.get("strategy_id_normalized") == "PLY_DROP_ALTERNATION"
    notes = response["solutions"][0].get("notes", {})
    note = notes.get("DropOffStrategy", "")
    assert "deprecated" in note.lower()
    assert "ply_drop_alternation" in note.lower()


def test_drop_off_unknown_strategy_warns():
    request = _base_request({"enabled": True, "strategy_id": "NOT_A_STRATEGY"})
    response = solve_basic_mode(request).to_dict()
    warnings = response.get("warnings", [])
    assert any(w.get("code") == "DROP_OFF_STRATEGY_UNKNOWN" for w in warnings)


def test_parse_drop_off_strict_raises_value_error():
    with pytest.raises(ValueError):
        _parse_drop_off_config(
            {
                "enabled": True,
                "strategy_id": "NOT_A_STRATEGY",
                "params": {"strict_strategy_id": True},
            },
            [],
            [],
            r_full=6,
        )


def test_drop_off_unknown_strategy_note_in_solution():
    request = _base_request({"enabled": True, "strategy_id": "NOT_A_STRATEGY"})
    response = solve_basic_mode(request).to_dict()
    assert response["solutions"]
    notes = response["solutions"][0].get("notes", {})
    note = notes.get("DropOffStrategy", "")
    assert "unknown drop-off strategy" in note.lower()


def test_drop_off_unknown_strategy_strict_errors():
    request = _base_request(
        {
            "enabled": True,
            "strategy_id": "NOT_A_STRATEGY",
            "params": {"strict_strategy_id": True},
        }
    )
    response = solve_basic_mode(request).to_dict()
    assert response["status"] == "INVALID_INPUT"
    errors = response.get("errors", [])
    assert any(e.get("code") == "DROP_OFF_STRATEGY_UNKNOWN" for e in errors)
