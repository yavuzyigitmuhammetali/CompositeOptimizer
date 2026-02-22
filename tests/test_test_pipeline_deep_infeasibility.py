from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from sst.ui.test_pipeline import controller as pipeline_controller
from sst.ui.test_pipeline.types import StepStatus, TestStepId


class _FakeSolution:
    def __init__(self) -> None:
        self.status = "INFEASIBLE"
        self.infeasible_assumptions = ["hard_rule:Symmetry"]


class _FakeProblem:
    def solve(self, **_kwargs):
        return _FakeSolution()


def _disabled_rule_names(request):
    disabled = set()
    for rule in request.get("rules", []):
        if not isinstance(rule, dict):
            continue
        if not bool(rule.get("enabled", True)):
            name = str(rule.get("name", "")).strip()
            if name:
                disabled.add(name)
    return disabled


def test_deep_infeasibility_reports_single_and_pair_conflicts(monkeypatch):
    monkeypatch.setattr(
        pipeline_controller,
        "_build_problem_for_streaming",
        lambda _request: _FakeProblem(),
    )

    def _fake_is_feasible(req, *, time_limit_s):
        del time_limit_s
        disabled = _disabled_rule_names(req)
        if disabled == {"Symmetry"}:
            return True
        if disabled == {"DropOffPairing", "Symmetry"}:
            return True
        return False

    monkeypatch.setattr(pipeline_controller, "_is_feasible_request", _fake_is_feasible)

    request = {
        "rules": [
            {"name": "DropOffPairing", "enabled": True, "mode": "HARD", "weight": 1},
            {"name": "Symmetry", "enabled": True, "mode": "HARD", "weight": 1},
            {"name": "GeneralDisorientation", "enabled": True, "mode": "SOFT", "weight": 200},
        ]
    }

    result = pipeline_controller.run_infeasibility_analysis(request, depth_mode="DEEP")

    assert result.step_id == TestStepId.INFEASIBILITY_ANALYSIS
    assert result.status == StepStatus.WARNING
    assert any("Symmetry kapatildiginda" in msg for msg in result.messages)
    assert any("DropOffPairing + Symmetry" in msg for msg in result.messages)
