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
        # Avoid writing into `artifacts/` during tests.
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
def test_ui_smoke_test_mode_start_solution_stop(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={"mode": "test", "top_n": 3, "random_seed": 7},
        monkeypatch=monkeypatch,
    )
    window.show()
    QTest.qWait(10)

    # Select TEST mode and start.
    window._solve_mode_panel._test_radio.click()
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    assert worker.last_request is not None
    assert worker.last_request.get("solve", {}).get("mode") == "test"

    assert worker.last_job_id is not None
    job_id = worker.last_job_id

    # Feed one feasible solution.
    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": {
                "grid": [["0", "DROP"]],
                "rule_report": {"RuleA": {"penalty": 5, "count": 1}},
            },
        }
    )
    QTest.qWait(10)
    assert window._results_panel._leaderboard_table.rowCount() == 1

    # Stop + DONE.
    window._solve_mode_panel._stop_button.click()
    window._run_controller.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "STOPPED"}}
    )
    QTest.qWait(10)
    assert not window._solve_mode_panel._is_running
    window.close()


@pytest.mark.smoke
def test_ui_smoke_live_mode_next_increments_seed(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={
            "mode": "live",
            "top_n": 3,
            "random_seed": 10,
            "auto_next_time_sec": 0,
            "auto_next_penalty_threshold": 0,
        },
        monkeypatch=monkeypatch,
    )
    window.show()
    QTest.qWait(10)

    window._solve_mode_panel._live_radio.click()
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    assert worker.last_job_id is not None
    job_id = worker.last_job_id

    # First feasible triggers phase change to IMPROVING_CURRENT.
    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": {
                "grid": [["0"]],
                "rule_report": {"RuleA": {"penalty": 3, "count": 1}},
            },
        }
    )
    QTest.qWait(10)
    assert window._phase_value_raw == "IMPROVING_CURRENT"
    assert window._phase_card._value_label.text()

    # Next increments seed and starts a new run after DONE.
    window._solve_mode_panel._seed_spin.setValue(10)
    window._run_controller.next()
    QTest.qWait(10)
    assert window._solve_mode_panel._seed_spin.value() == 11

    window._run_controller.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "STOPPED"}}
    )
    QTest.qWait(10)
    assert worker.last_job_id is not None
    assert worker.last_job_id != job_id

    window.close()


@pytest.mark.smoke
def test_ui_header_best_score_shows_current_and_all_runs(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={
            "mode": "live",
            "top_n": 3,
            "random_seed": 21,
            "auto_next_time_sec": 0,
            "auto_next_penalty_threshold": 0,
        },
        monkeypatch=monkeypatch,
    )
    window.show()
    QTest.qWait(10)

    window._solve_mode_panel._live_radio.click()
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    assert worker.last_job_id is not None
    first_job_id = worker.last_job_id

    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": first_job_id,
            "payload": {
                "grid": [["0"]],
                "rule_report": {"RuleA": {"penalty": 1200, "count": 1}},
            },
        }
    )
    QTest.qWait(10)

    assert window._best_score_card._value_label.text() == "1200"
    assert window._all_runs_card._value_label.text() == "Run 1: 1200"

    window._run_controller.next()
    QTest.qWait(10)
    window._run_controller.on_worker_message(
        {"type": "DONE", "job_id": first_job_id, "payload": {"status": "STOPPED"}}
    )
    QTest.qWait(10)

    assert worker.last_job_id is not None
    assert worker.last_job_id != first_job_id
    second_job_id = worker.last_job_id

    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": second_job_id,
            "payload": {
                "grid": [["90"]],
                "rule_report": {"RuleA": {"penalty": 1300, "count": 1}},
            },
        }
    )
    QTest.qWait(10)

    assert window._best_score_card._value_label.text() == "1300"
    assert window._all_runs_card._value_label.text() == "Run 1: 1200"

    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": second_job_id,
            "payload": {
                "grid": [["45"]],
                "rule_report": {"RuleA": {"penalty": 1100, "count": 1}},
            },
        }
    )
    QTest.qWait(10)

    assert window._best_score_card._value_label.text() == "1100"
    assert window._all_runs_card._value_label.text() == "Run 2: 1100"
    window.close()


@pytest.mark.smoke
def test_ui_ignores_invalid_run_event(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={"mode": "test", "top_n": 3, "random_seed": 1},
        monkeypatch=monkeypatch,
    )
    window.show()

    # Should not raise.
    window.run_event_received.emit({"type": "TEST_SOLUTION_FOUND", "payload": None})
    QTest.qWait(10)
    window.close()


@pytest.mark.smoke
def test_ui_smoke_live_autonext_set_updates_controller(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={
            "mode": "live",
            "top_n": 3,
            "random_seed": 10,
            "auto_next_time_sec": 0,
            "auto_next_penalty_threshold": 0,
        },
        monkeypatch=monkeypatch,
    )
    window.show()
    QTest.qWait(10)

    window._solve_mode_panel._live_radio.click()
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    calls = []

    def _spy(*, auto_next_time_sec: int, auto_next_penalty_threshold: int) -> None:
        calls.append((int(auto_next_time_sec), int(auto_next_penalty_threshold)))

    monkeypatch.setattr(
        window._run_controller, "update_live_autonext", _spy, raising=True
    )

    window._solve_mode_panel._live_auto_next_time.setValue(12)
    window._solve_mode_panel._live_auto_next_penalty.setValue(34)
    window._solve_mode_panel._live_autonext_set_button.click()
    QTest.qWait(10)

    assert calls == [(12, 34)]
    window.close()


@pytest.mark.smoke
def test_ui_smoke_live_smart_autonext_set_updates_controller(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={
            "mode": "live_smart",
            "top_n": 3,
            "random_seed": 10,
            "auto_next_time_sec": 0,
        },
        monkeypatch=monkeypatch,
    )
    window.show()
    QTest.qWait(10)

    window._solve_mode_panel._live_smart_radio.click()
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    assert worker.last_request is not None
    assert worker.last_request.get("solve", {}).get("mode") == "live_smart"

    calls = []

    def _spy(*, auto_next_time_sec: int, auto_next_time_max_sec: int) -> None:
        calls.append((int(auto_next_time_sec), int(auto_next_time_max_sec)))

    monkeypatch.setattr(
        window._run_controller, "update_live_smart_autonext", _spy, raising=True
    )

    window._solve_mode_panel._smart_auto_next_time.setValue(15)
    window._solve_mode_panel._smart_autonext_set_button.click()
    QTest.qWait(10)

    assert calls == [(15, 100)]
    window.close()
