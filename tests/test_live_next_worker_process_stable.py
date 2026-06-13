from __future__ import annotations

import os
import time

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.mark.smoke
def test_live_next_does_not_sigterm_worker(qapp, monkeypatch):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QMessageBox
    from PySide6.QtCore import QProcess

    from sst.ui.main_window import MainWindow

    monkeypatch.setattr(
        QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes
    )

    window = MainWindow()
    # Keep the instance tiny + deterministic for a fast, stable stop/restart.
    monkeypatch.setattr(
        window._basic_mode_panel,
        "validate",
        lambda: {"valid": True, "errors": []},
        raising=False,
    )

    def _build_request():
        window._artifacts_dir = None
        return {
            "panels": [
                {"name": "P1", "count0": 2, "count90": 2, "count45": 0, "countm45": 0}
            ],
            "rules": [],
            "solve": {
                "mode": "live",
                "top_n": 3,
                "random_seed": 1,
                "auto_next_time_sec": 0,
                "auto_next_penalty_threshold": 0,
                "deterministic": True,
                "num_search_workers": 1,
            },
            "artifacts": {},
        }

    monkeypatch.setattr(window, "_build_request", _build_request, raising=False)
    window.show()
    QTest.qWait(50)

    window._solve_mode_panel._live_radio.click()
    QTest.qWait(20)
    window._solve_mode_panel._start_button.click()

    # Wait for process to be running and job_id assigned.
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        qapp.processEvents()
        if (
            window._worker_process is not None
            and window._worker_process.state() == QProcess.ProcessState.Running
        ):
            if window._current_job_id is not None:
                break
        QTest.qWait(20)

    assert window._worker_process is not None
    assert window._worker_process.state() == QProcess.ProcessState.Running
    assert window._current_job_id is not None

    proc = window._worker_process
    exit_events: list[tuple[int, QProcess.ExitStatus]] = []

    def on_finished(code: int, status: QProcess.ExitStatus) -> None:
        exit_events.append((int(code), status))

    proc.finished.connect(on_finished)

    start_run_id = window._run_controller.current_run_id()
    start_job_id = window._current_job_id
    start_seed = window._solve_mode_panel._seed_spin.value()

    # Trigger Next and wait for run_id to increment.
    window._solve_mode_panel._next_button.click()
    QTest.qWait(20)
    assert window._solve_mode_panel._seed_spin.value() >= start_seed + 1

    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        qapp.processEvents()
        if (
            window._run_controller.current_run_id() >= start_run_id + 1
            and window._current_job_id != start_job_id
        ):
            break
        QTest.qWait(50)

    assert window._run_controller.current_run_id() >= start_run_id + 1
    assert window._current_job_id != start_job_id

    # Old force-stop timer was 2s; wait past it and ensure the worker wasn't SIGTERM'd.
    QTest.qWait(2500)
    qapp.processEvents()

    assert exit_events == []
    assert window._worker_process is not None
    assert window._worker_process.state() == QProcess.ProcessState.Running

    # Cleanup
    window._solve_mode_panel._stop_button.click()
    QTest.qWait(200)
    window._shutdown_worker_process()
    window.close()
