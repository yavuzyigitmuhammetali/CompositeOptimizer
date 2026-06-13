from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from sst.ui.test_pipeline import controller as pipeline_controller
from sst.ui.test_pipeline.types import StepStatus, TestStepId


def test_static_consistency_success(monkeypatch):
    monkeypatch.setattr(
        pipeline_controller,
        "_build_problem_for_streaming",
        lambda _request: object(),
    )

    result = pipeline_controller.run_static_consistency_check({"rules": []})

    assert result.step_id == TestStepId.STATIC_CONSISTENCY
    assert result.status == StepStatus.SUCCESS
    assert result.is_final is True
    assert "Static consistency check" in result.summary


def test_static_consistency_tags_rule_name_on_error(monkeypatch):
    def _raise_error(_request):
        raise ValueError("MaxGrouping hard rule conflict; panel target mismatch")

    monkeypatch.setattr(
        pipeline_controller, "_build_problem_for_streaming", _raise_error
    )

    request = {
        "rules": [
            {
                "name": "MaxGrouping",
                "enabled": True,
                "mode": "HARD",
                "weight": 1,
                "params": {},
            }
        ]
    }

    result = pipeline_controller.run_static_consistency_check(request)

    assert result.step_id == TestStepId.STATIC_CONSISTENCY
    assert result.status == StepStatus.ERROR
    assert any(msg.startswith("[MaxGrouping]") for msg in result.messages)
