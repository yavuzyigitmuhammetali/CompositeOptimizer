from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from sst.ui.test_pipeline import controller as pipeline_controller
from sst.validation.orientation_percentage import normalize_orientation_pct_params


def _single_panel_grid(count0: int, count90: int, count45: int, countm45: int):
    values = (
        ["0"] * int(count0)
        + ["90"] * int(count90)
        + ["+45"] * int(count45)
        + ["-45"] * int(countm45)
    )
    return [[value] for value in values]


def test_layout_advisor_request_transform_disables_soft_rules_dropoff_and_validation_rules_by_default():
    request = {
        "panels": [
            {"name": "P1", "count0": 4, "count90": 4, "count45": 2, "countm45": 2}
        ],
        "rules": [
            {"name": "Balance", "enabled": True, "mode": "HARD"},
            {
                "name": "OrientationPercentage",
                "enabled": True,
                "mode": "HARD",
                "params": {"min_pct": 0.08, "max_pct": 0.67},
            },
            {"name": "MaxGrouping", "enabled": True, "mode": "SOFT", "weight": 200},
        ],
        "drop_off": {"enabled": True, "weight": 321, "strategy_id": "FAST"},
        "solve": {"mode": "test", "num_search_workers": 1, "deterministic": True},
        "artifacts": {
            "render": True,
            "include_json": True,
            "include_all_solutions": True,
        },
    }

    transformed = pipeline_controller._with_layout_advisor_mode(request)
    by_name = {
        str(rule.get("name")): dict(rule)
        for rule in transformed.get("rules", [])
        if isinstance(rule, dict)
    }

    assert transformed["solve"]["mode"] == "layout_advisor"
    assert transformed["solve"]["deterministic"] is False
    assert (
        transformed["solve"]["num_search_workers"]
        == pipeline_controller._max_cpu_workers()
    )
    assert transformed["drop_off"]["enabled"] is False
    assert transformed["artifacts"]["render"] is False
    assert transformed["artifacts"]["include_json"] is False
    assert transformed["artifacts"]["include_all_solutions"] is False
    assert "Balance" not in by_name
    assert "OrientationPercentage" not in by_name
    assert by_name["MaxGrouping"]["enabled"] is False
    assert request["drop_off"]["enabled"] is True
    assert request["solve"]["mode"] == "test"


def test_layout_advisor_request_transform_injects_selected_validation_overrides():
    request = {
        "panels": [
            {"name": "P1", "count0": 4, "count90": 4, "count45": 2, "countm45": 2}
        ],
        "rules": [
            {"name": "Balance", "enabled": True, "mode": "HARD"},
            {
                "name": "OrientationPercentage",
                "enabled": True,
                "mode": "SOFT",
                "weight": 3,
                "params": {"min_pct": 0.11, "max_pct": 0.52},
            },
            {"name": "MaxGrouping", "enabled": True, "mode": "HARD"},
        ],
        "drop_off": {"enabled": True, "weight": 321, "strategy_id": "FAST"},
        "solve": {"mode": "test", "num_search_workers": 1, "deterministic": True},
        "artifacts": {
            "render": True,
            "include_json": True,
            "include_all_solutions": True,
        },
        "test_lab_overrides": {
            "balance_mode": "soft",
            "orientation_percentage_mode": "hard",
        },
    }

    transformed = pipeline_controller._with_layout_advisor_mode(request)
    rules = [
        dict(rule) for rule in transformed.get("rules", []) if isinstance(rule, dict)
    ]
    by_name = {str(rule.get("name")): rule for rule in rules}

    assert by_name["MaxGrouping"]["enabled"] is True
    assert by_name["MaxGrouping"]["mode"] == "HARD"
    assert by_name["Balance"]["enabled"] is True
    assert by_name["Balance"]["mode"] == "SOFT"
    assert by_name["Balance"]["weight"] == 1
    assert by_name["OrientationPercentage"]["enabled"] is True
    assert by_name["OrientationPercentage"]["mode"] == "HARD"
    assert by_name["OrientationPercentage"][
        "params"
    ] == normalize_orientation_pct_params(None)
    assert len([rule for rule in rules if rule.get("name") == "Balance"]) == 1
    assert (
        len([rule for rule in rules if rule.get("name") == "OrientationPercentage"])
        == 1
    )


def test_layout_advisor_request_transform_injects_soft_orientation_override_with_default_weight():
    request = {
        "panels": [
            {"name": "P1", "count0": 4, "count90": 4, "count45": 2, "countm45": 2}
        ],
        "rules": [],
        "drop_off": {"enabled": False},
        "solve": {"mode": "test"},
        "artifacts": {},
        "test_lab_overrides": {
            "balance_mode": "hard",
            "orientation_percentage_mode": "soft",
        },
    }

    transformed = pipeline_controller._with_layout_advisor_mode(request)
    by_name = {
        str(rule.get("name")): dict(rule)
        for rule in transformed.get("rules", [])
        if isinstance(rule, dict)
    }

    assert by_name["Balance"]["mode"] == "HARD"
    assert by_name["OrientationPercentage"]["mode"] == "SOFT"
    assert by_name["OrientationPercentage"]["weight"] == 1
    assert by_name["OrientationPercentage"][
        "params"
    ] == normalize_orientation_pct_params(None)


def test_layout_advisor_suggestions_dedupe_and_sort_by_validation_bonus():
    controller = pipeline_controller.TestPipelineController()
    controller.set_request(
        {
            "panels": [
                {"name": "P1", "count0": 4, "count90": 4, "count45": 2, "countm45": 2}
            ],
            "locks": [],
            "rules": [],
            "drop_off": {},
            "solve": {"mode": "layout_advisor"},
            "artifacts": {},
        }
    )

    with controller._lock:
        controller._current_stream_request = {
            "panels": [
                {"name": "P1", "count0": 4, "count90": 4, "count45": 2, "countm45": 2}
            ],
        }

    one_pass = {
        "grid": _single_panel_grid(4, 4, 3, 1),
        "found_elapsed_ms": 15,
    }
    both_pass = {
        "grid": _single_panel_grid(5, 3, 2, 2),
        "found_elapsed_ms": 20,
    }

    assert controller._record_layout_suggestion(one_pass) is True
    assert controller._record_layout_suggestion(both_pass) is True
    assert controller._record_layout_suggestion(both_pass) is False

    suggestions = controller._layout_suggestions_snapshot()

    assert len(suggestions) == 2
    assert [item["validation_tier"] for item in suggestions] == [
        "both_pass",
        "one_pass",
    ]
    assert [item["total_deviation"] for item in suggestions] == [2, 2]
    assert suggestions[0]["balance_ok"] is True
    assert suggestions[0]["orientation_ok"] is True
    assert suggestions[1]["balance_ok"] is False
    assert suggestions[1]["orientation_ok"] is True
    assert any(
        "balanced" in message.lower()
        for message in suggestions[1]["validation_messages"]
    )
