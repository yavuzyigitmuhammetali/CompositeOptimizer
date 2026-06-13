from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from sst.ui.test_pipeline import controller as pipeline_controller
from sst.ui.test_pipeline.types import StepStatus, TestStepId


def _disabled_rule_names(request):
    disabled = set()
    for rule in request.get("rules", []):
        if not isinstance(rule, dict):
            continue
        if str(rule.get("mode", "SOFT")).upper() != "HARD":
            continue
        if not bool(rule.get("enabled", True)):
            name = str(rule.get("name", "")).strip()
            if name:
                disabled.add(name)
    return disabled


def test_deep_infeasibility_prunes_supersets_after_single_hit(monkeypatch):
    calls = []

    class _FakeBaseline:
        status = "INFEASIBLE"
        infeasible_assumptions = ["hard_rule:Symmetry"]

    def _fake_solve_status(
        req,
        *,
        time_limit_s,
        stop_event,
        explain_infeasibility,
    ):
        del stop_event
        disabled = _disabled_rule_names(req)
        calls.append(
            {"disabled": set(disabled), "explain": bool(explain_infeasibility)}
        )
        assert int(time_limit_s) == 60

        # Hard-only analysis must disable all SOFT rules in every probe.
        for rule in req.get("rules", []):
            if not isinstance(rule, dict):
                continue
            if str(rule.get("mode", "SOFT")).upper() != "SOFT":
                continue
            assert bool(rule.get("enabled", False)) is False

        if not disabled:
            return "INFEASIBLE", _FakeBaseline()
        if disabled == {"Symmetry"}:
            return "FEASIBLE", None
        if disabled == {"MaxGrouping"}:
            return "UNKNOWN", None
        return "INFEASIBLE", None

    monkeypatch.setattr(
        pipeline_controller, "_solve_request_status", _fake_solve_status
    )

    request = {
        "rules": [
            {"name": "DropOffPairing", "enabled": True, "mode": "HARD", "weight": 1},
            {"name": "Symmetry", "enabled": True, "mode": "HARD", "weight": 1},
            {"name": "MaxGrouping", "enabled": True, "mode": "HARD", "weight": 1},
            {
                "name": "GeneralDisorientation",
                "enabled": True,
                "mode": "SOFT",
                "weight": 200,
            },
        ],
        "drop_off": {"enabled": True, "weight": 180},
    }

    result = pipeline_controller.run_infeasibility_analysis(request, depth_mode="DEEP")

    assert result.step_id == TestStepId.INFEASIBILITY_ANALYSIS
    assert result.status == StepStatus.WARNING
    assert any(
        "Disabling Symmetry resolves the infeasibility." in msg
        for msg in result.messages
    )
    assert not any(
        "Disabling DropOffPairing + Symmetry together resolves the infeasibility."
        in msg
        for msg in result.messages
    )
    assert result.data is not None
    assert result.data.get("soft_ignored") is True
    assert result.data.get("tested_combinations") == 4
    assert result.data.get("skipped_combinations") == 3

    tested_disabled_sets = [entry["disabled"] for entry in calls if entry["disabled"]]
    assert {"DropOffPairing", "Symmetry"} not in tested_disabled_sets
    assert {"Symmetry", "MaxGrouping"} not in tested_disabled_sets
    assert {"DropOffPairing", "Symmetry", "MaxGrouping"} not in tested_disabled_sets
    assert len(calls) == 5  # baseline + 4 tested combinations


def test_deep_infeasibility_prunes_triples_after_pair_hit(monkeypatch):
    calls = []

    class _FakeBaseline:
        status = "INFEASIBLE"
        infeasible_assumptions = ["hard_rule:A"]

    def _fake_solve_status(
        req,
        *,
        time_limit_s,
        stop_event,
        explain_infeasibility,
    ):
        del stop_event
        disabled = _disabled_rule_names(req)
        calls.append(
            {"disabled": set(disabled), "explain": bool(explain_infeasibility)}
        )
        assert int(time_limit_s) == 60
        if not disabled:
            return "INFEASIBLE", _FakeBaseline()
        if disabled == {"A", "D"}:
            return "FEASIBLE", None
        return "INFEASIBLE", None

    monkeypatch.setattr(
        pipeline_controller, "_solve_request_status", _fake_solve_status
    )

    request = {
        "rules": [
            {"name": "A", "enabled": True, "mode": "HARD", "weight": 1},
            {"name": "B", "enabled": True, "mode": "HARD", "weight": 1},
            {"name": "C", "enabled": True, "mode": "HARD", "weight": 1},
            {"name": "D", "enabled": True, "mode": "HARD", "weight": 1},
        ],
    }

    result = pipeline_controller.run_infeasibility_analysis(request, depth_mode="DEEP")

    assert result.step_id == TestStepId.INFEASIBILITY_ANALYSIS
    assert result.status == StepStatus.WARNING
    assert any(
        "Disabling A + D together resolves the infeasibility." in msg
        for msg in result.messages
    )
    assert result.data is not None
    assert result.data.get("tested_combinations") == 12
    assert result.data.get("skipped_combinations") == 3

    tested_disabled_sets = [entry["disabled"] for entry in calls if entry["disabled"]]
    assert {"A", "B", "D"} not in tested_disabled_sets
    assert {"A", "C", "D"} not in tested_disabled_sets
    assert {"A", "B", "C", "D"} not in tested_disabled_sets
    assert len(calls) == 13  # baseline + 12 tested combinations
