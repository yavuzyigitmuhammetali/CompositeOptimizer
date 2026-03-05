from __future__ import annotations

import os

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _build_request_payload():
    return {
        "panels": [],
        "locks": [],
        "rules": [],
        "drop_off": {},
        "solve": {"mode": "test", "top_n": 10, "random_seed": 1},
        "artifacts": {},
    }


@pytest.mark.smoke
def test_test_pipeline_dialog_dispatches_step_actions(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    from sst.ui.dialogs.test_pipeline_dialog import TestPipelineDialog
    from sst.ui.test_pipeline.types import TestStepId

    dialog = TestPipelineDialog(request_builder=_build_request_payload)

    step_calls = []
    run_all_calls = []
    stop_calls = []

    monkeypatch.setattr(
        dialog._controller,
        "start_step",
        lambda step_id, depth_mode: step_calls.append((step_id, depth_mode)),
        raising=False,
    )
    monkeypatch.setattr(
        dialog._controller,
        "start_run_all",
        lambda depth_mode: run_all_calls.append(depth_mode),
        raising=False,
    )
    monkeypatch.setattr(
        dialog._controller,
        "stop",
        lambda *args, **kwargs: stop_calls.append(True),
        raising=False,
    )

    dialog.show()
    QTest.qWait(20)

    for step_id in (
        TestStepId.STATIC_CONSISTENCY,
        TestStepId.FEASIBILITY_PROBE,
        TestStepId.INFEASIBILITY_ANALYSIS,
        TestStepId.WEIGHT_ADVISOR,
    ):
        dialog._step_run_buttons[step_id].click()
        QTest.qWait(5)

    dialog._run_all_button.click()
    QTest.qWait(5)
    dialog._on_running_changed(True)
    QTest.qWait(5)
    dialog._stop_button.click()
    QTest.qWait(5)

    assert [step for step, _depth in step_calls] == [
        TestStepId.STATIC_CONSISTENCY,
        TestStepId.FEASIBILITY_PROBE,
        TestStepId.INFEASIBILITY_ANALYSIS,
        TestStepId.WEIGHT_ADVISOR,
    ]
    assert run_all_calls == ["FAST"]
    assert stop_calls == [True]

    dialog.close()
