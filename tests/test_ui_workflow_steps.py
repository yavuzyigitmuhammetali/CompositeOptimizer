from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class _FakeWorkerClient:
    def __init__(self) -> None:
        self.starts: List[Dict[str, Any]] = []
        self.stops: List[str] = []
        self.last_job_id: Optional[str] = None
        self.last_request: Optional[Dict[str, Any]] = None

    def start(self, *, job_id: str, request: Dict[str, Any]) -> None:
        self.last_job_id = str(job_id)
        self.last_request = dict(request)
        self.starts.append({"job_id": self.last_job_id, "request": self.last_request})

    def stop(self, *, job_id: str) -> None:
        self.stops.append(str(job_id))


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _patch_window_for_smoke(window, *, solve_cfg: Dict[str, Any], monkeypatch) -> None:
    monkeypatch.setattr(
        window._basic_mode_panel,
        "validate",
        lambda: {"valid": True, "errors": []},
        raising=False,
    )

    def _build_request() -> Dict[str, Any]:
        window._artifacts_dir = None
        return {
            "panels": [],
            "rules": [],
            "drop_off": {},
            "solve": dict(solve_cfg),
            "artifacts": {},
        }

    monkeypatch.setattr(window, "_build_request", _build_request, raising=False)


@pytest.mark.smoke
def test_staged_stepper_allows_free_navigation_and_swaps_hosts(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow, WorkflowStep

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(20)

    assert window._workflow_stepper is not None
    assert window._workflow_stack is not None
    assert window._current_step == int(WorkflowStep.INPUTS)
    assert window._workflow_stack.currentIndex() == 0

    window._workflow_stepper._buttons[int(WorkflowStep.RULES)].click()
    QTest.qWait(10)
    assert window._current_step == int(WorkflowStep.RULES)
    assert window._workflow_stack.currentIndex() == 1

    window._workflow_stepper._buttons[int(WorkflowStep.SOLVE)].click()
    QTest.qWait(10)
    assert window._current_step == int(WorkflowStep.SOLVE)
    assert window._workflow_stack.currentIndex() == 2

    window._workflow_stepper._buttons[int(WorkflowStep.RESULTS)].click()
    QTest.qWait(10)
    assert window._current_step == int(WorkflowStep.RESULTS)
    assert window._left_scroll.isVisible() is False
    assert window._results_panel.isVisible()
    left_results, right_results = window._main_splitter.sizes()
    assert right_results > left_results

    window._workflow_stepper._buttons[int(WorkflowStep.INPUTS)].click()
    QTest.qWait(10)
    assert window._current_step == int(WorkflowStep.INPUTS)
    assert window._left_scroll.isVisible()
    assert window._results_panel.isVisible() is False
    assert window._workflow_stack.currentIndex() == 0
    left_inputs, right_inputs = window._main_splitter.sizes()
    assert left_inputs > right_inputs

    window.close()


@pytest.mark.smoke
def test_start_from_solve_step_opens_results_step(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow, WorkflowStep

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={"mode": "test", "top_n": 3, "random_seed": 5},
        monkeypatch=monkeypatch,
    )
    window.show()
    QTest.qWait(20)

    assert window._workflow_stepper is not None
    window._workflow_stepper._buttons[int(WorkflowStep.SOLVE)].click()
    QTest.qWait(10)
    assert window._current_step == int(WorkflowStep.SOLVE)

    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)
    assert worker.last_request is not None
    assert worker.last_request.get("solve", {}).get("mode") == "test"
    assert window._current_step == int(WorkflowStep.RESULTS)
    assert window._left_scroll.isVisible() is False
    assert window._results_panel.isVisible()
    left, right = window._main_splitter.sizes()
    assert right > left

    window.close()


@pytest.mark.smoke
def test_running_solve_locks_steps_1_2_3_and_unlocks_when_done(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow, WorkflowStep

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={"mode": "test", "top_n": 3, "random_seed": 11},
        monkeypatch=monkeypatch,
    )
    window.show()
    QTest.qWait(20)

    assert window._workflow_stepper is not None
    window._workflow_stepper._buttons[int(WorkflowStep.SOLVE)].click()
    QTest.qWait(10)
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    assert window._is_config_locked_for_run is True
    assert not window._basic_mode_panel.isEnabled()
    assert not window._rule_panel.isEnabled()
    assert not window._solve_mode_panel._mode_group_box.isEnabled()
    assert not window._solve_mode_panel._engine_group.isEnabled()
    assert window._solve_mode_panel._stop_button.isEnabled()

    # Navigation remains free, but editing stays disabled.
    window._workflow_stepper._buttons[int(WorkflowStep.INPUTS)].click()
    QTest.qWait(10)
    assert window._current_step == int(WorkflowStep.INPUTS)
    assert not window._basic_mode_panel.isEnabled()

    assert worker.last_job_id is not None
    window._run_controller.on_worker_message(
        {"type": "DONE", "job_id": worker.last_job_id, "payload": {"status": "OPTIMAL"}}
    )
    QTest.qWait(10)

    assert window._is_config_locked_for_run is False
    assert window._basic_mode_panel.isEnabled()
    assert window._rule_panel.isEnabled()
    assert window._solve_mode_panel._mode_group_box.isEnabled()
    assert window._solve_mode_panel._engine_group.isEnabled()

    window.close()


@pytest.mark.smoke
def test_infeasible_result_redirects_to_rules_and_opens_rule_relaxation_test_lab(
    qapp, monkeypatch
):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow, WorkflowStep
    from sst.ui.test_pipeline.types import TestStepId

    opened_steps = []

    window = MainWindow(worker_client=worker)
    monkeypatch.setattr(
        window, "_ask_infeasible_resolution_choice", lambda: "rules", raising=False
    )
    monkeypatch.setattr(
        window,
        "_open_test_lab_dialog",
        lambda *, auto_start_step=None: opened_steps.append(auto_start_step),
        raising=False,
    )
    _patch_window_for_smoke(
        window,
        solve_cfg={"mode": "test", "top_n": 3, "random_seed": 13},
        monkeypatch=monkeypatch,
    )
    window.show()
    QTest.qWait(20)

    assert window._workflow_stepper is not None
    window._workflow_stepper._buttons[int(WorkflowStep.SOLVE)].click()
    QTest.qWait(10)
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    assert worker.last_job_id is not None
    window._run_controller.on_worker_message(
        {
            "type": "DONE",
            "job_id": worker.last_job_id,
            "payload": {"status": "INFEASIBLE"},
        }
    )
    QTest.qWait(10)

    assert window._current_step == int(WorkflowStep.RULES)
    assert opened_steps == [TestStepId.INFEASIBILITY_ANALYSIS]

    window.close()


@pytest.mark.smoke
def test_live_idle_infeasible_stops_solve_and_opens_layout_relaxation_test_lab(
    qapp, monkeypatch
):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow, WorkflowStep
    from sst.ui.test_pipeline.types import TestStepId

    opened_steps = []

    window = MainWindow(worker_client=worker)
    monkeypatch.setattr(
        window, "_ask_infeasible_resolution_choice", lambda: "layout", raising=False
    )
    monkeypatch.setattr(
        window,
        "_open_test_lab_dialog",
        lambda *, auto_start_step=None: opened_steps.append(auto_start_step),
        raising=False,
    )
    _patch_window_for_smoke(
        window,
        solve_cfg={
            "mode": "live",
            "top_n": 3,
            "random_seed": 14,
            "auto_next_time_sec": 0,
            "auto_next_penalty_threshold": 0,
        },
        monkeypatch=monkeypatch,
    )
    window.show()
    QTest.qWait(20)

    assert window._workflow_stepper is not None
    window._workflow_stepper._buttons[int(WorkflowStep.SOLVE)].click()
    QTest.qWait(10)
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    assert worker.last_job_id is not None
    assert window._solve_mode_panel._is_running
    window._run_controller.on_worker_message(
        {
            "type": "IDLE",
            "job_id": worker.last_job_id,
            "payload": {"status": "INFEASIBLE"},
        }
    )
    QTest.qWait(10)

    assert not window._solve_mode_panel._is_running
    assert window._controller_mode_active is False
    assert window._current_step == int(WorkflowStep.RULES)
    assert opened_steps == [TestStepId.LAYOUT_ADVISOR]

    window.close()


@pytest.mark.smoke
def test_layout_suggestion_apply_updates_counts_without_clearing_paint(qapp):
    from sst.ui.main_window import MainWindow, WorkflowStep

    window = MainWindow(worker_client=_FakeWorkerClient())
    try:
        assert window._basic_mode_panel.set_panels(
            [
                {"name": "P1", "count0": 2, "count90": 2, "count45": 0, "countm45": 0},
                {"name": "P2", "count0": 1, "count90": 1, "count45": 0, "countm45": 0},
            ],
            emit_changed=False,
        )
        window._basic_mode_panel.set_rules_config([])
        assert window._basic_mode_panel.set_explicit_paint_cells(
            [{"row": 0, "panel": 1, "value": "90"}],
            emit_changed=False,
        )
        window._go_to_step(int(WorkflowStep.RULES), source="test")

        applied = window._apply_test_lab_layout_suggestion(
            {
                "total_deviation": 4,
                "panel_counts": [
                    {
                        "name": "P1",
                        "count0": 1,
                        "count90": 1,
                        "count45": 1,
                        "countm45": 1,
                    },
                    {
                        "name": "P2",
                        "count0": 0,
                        "count90": 1,
                        "count45": 1,
                        "countm45": 0,
                    },
                ],
            }
        )

        assert applied is True
        panels = window._basic_mode_panel.get_panels()
        assert panels[0]["count0"] == 1
        assert panels[0]["count45"] == 1
        assert panels[1]["count90"] == 1
        assert panels[1]["count45"] == 1
        assert window._basic_mode_panel.get_explicit_paint_cells() == [
            {"row": 0, "panel": 1, "value": "90"}
        ]
        assert window._current_step == int(WorkflowStep.INPUTS)
    finally:
        window.close()


@pytest.mark.smoke
def test_disable_test_lab_rules_turns_off_selected_rules(qapp):
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=_FakeWorkerClient())
    try:
        assert (
            window._rule_panel._rule_widgets["MaxGrouping"].get_config()["enabled"]
            is True
        )

        applied = window._disable_test_lab_rules(["MaxGrouping"])

        assert applied is True
        assert (
            window._rule_panel._rule_widgets["MaxGrouping"].get_config()["enabled"]
            is False
        )
    finally:
        window.close()


@pytest.mark.smoke
def test_classic_variant_env_uses_legacy_layout_without_stepper(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    monkeypatch.setenv("SST_UI_WORKFLOW_VARIANT", "classic")
    from sst.ui.main_window import MainWindow, WORKFLOW_VARIANT_CLASSIC

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(20)

    assert window._workflow_variant == WORKFLOW_VARIANT_CLASSIC
    assert window._workflow_stepper is None
    assert window._workflow_stack is None

    window.close()


@pytest.mark.smoke
def test_staged_variant_is_default_when_settings_value_is_invalid(qapp, monkeypatch):
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest

    monkeypatch.delenv("SST_UI_WORKFLOW_VARIANT", raising=False)
    from sst.ui.main_window import MainWindow, WORKFLOW_VARIANT_STAGED, WorkflowStep

    settings = QSettings()
    key = "ui/workflow_variant"
    had_previous = settings.contains(key)
    previous_value = settings.value(key)
    settings.setValue(key, "invalid")

    window = None
    try:
        window = MainWindow(worker_client=_FakeWorkerClient())
        window.show()
        QTest.qWait(20)

        assert window._workflow_variant == WORKFLOW_VARIANT_STAGED
        assert window._workflow_stepper is not None
        assert window._workflow_stack is not None
        assert window._current_step == int(WorkflowStep.INPUTS)
    finally:
        if window is not None:
            window.close()
        if had_previous:
            settings.setValue(key, previous_value)
        else:
            settings.remove(key)
