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
def test_live_done_without_stop_keeps_running_and_next_enabled(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={
            "mode": "live",
            "top_n": 3,
            "random_seed": 1,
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

    # One feasible solution shows up in the leaderboard.
    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": {
                "grid": [["0"]],
                "rule_report": {"R": {"penalty": 3, "count": 1}},
            },
        }
    )
    QTest.qWait(10)
    assert window._results_panel._leaderboard_table.rowCount() == 1

    # DONE without explicit Stop/Next should not transition the UI to stopped.
    window._run_controller.on_worker_message(
        {
            "type": "DONE",
            "job_id": job_id,
            "payload": {"status": "OPTIMAL", "elapsed_s": 0.1},
        }
    )
    QTest.qWait(10)

    assert window._solve_mode_panel._is_running
    assert window._solve_mode_panel._next_button.isEnabled()
    assert window._results_panel._leaderboard_table.rowCount() == 1
    window.close()


@pytest.mark.smoke
def test_live_next_clears_leaderboard_on_new_run_started(qapp, monkeypatch):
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

    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": {
                "grid": [["0"]],
                "rule_report": {"R": {"penalty": 3, "count": 1}},
            },
        }
    )
    QTest.qWait(10)
    assert window._results_panel._leaderboard_table.rowCount() == 1
    first_sig = window._results_panel._leaderboard_entries[0]["signature"]

    window._run_controller.next()
    QTest.qWait(10)
    window._run_controller.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "STOPPED"}}
    )
    QTest.qWait(10)

    # New run started => old leaderboard must be cleared.
    assert worker.last_job_id is not None
    assert worker.last_job_id != job_id
    assert window._results_panel._leaderboard_table.rowCount() == 0

    new_job = worker.last_job_id
    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": new_job,
            "payload": {
                "grid": [["90"]],
                "rule_report": {"R": {"penalty": 1, "count": 1}},
            },
        }
    )
    QTest.qWait(10)
    assert window._results_panel._leaderboard_table.rowCount() == 1
    assert window._results_panel._leaderboard_entries[0]["signature"] != first_sig
    window.close()


@pytest.mark.smoke
def test_live_perfect_zero_triggers_next_and_clears_after_done(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    worker = _FakeWorkerClient()
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={
            "mode": "live",
            "top_n": 3,
            "random_seed": 1,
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

    # Perfect penalty triggers PERFECT_ZERO immediately (StopSearch + queued Next).
    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": {
                "grid": [["0"]],
                "rule_report": {"R": {"penalty": 0, "count": 0}},
            },
        }
    )
    QTest.qWait(10)
    assert worker.stops and worker.stops[-1] == job_id
    assert window._solve_mode_panel._seed_spin.value() == 2

    window._run_controller.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "STOPPED"}}
    )
    QTest.qWait(10)
    assert worker.last_job_id is not None
    assert worker.last_job_id != job_id
    assert window._results_panel._leaderboard_table.rowCount() == 0
    window.close()
