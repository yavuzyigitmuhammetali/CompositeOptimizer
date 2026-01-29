from __future__ import annotations

import os
from typing import Any

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class _FakeProcess:
    def __init__(self, *, pid: int) -> None:
        self._pid = int(pid)
        self.terminate_called = 0
        self.kill_called = 0

    def state(self) -> int:
        from PySide6.QtCore import QProcess

        return QProcess.ProcessState.Running

    def processId(self) -> int:
        return self._pid

    def terminate(self) -> None:
        self.terminate_called += 1

    def waitForFinished(self, _ms: int) -> bool:
        return True

    def kill(self) -> None:
        self.kill_called += 1


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_force_stop_timer_does_not_kill_new_job(qapp):
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=object())
    fake = _FakeProcess(pid=123)
    window._worker_process = fake  # type: ignore[assignment]

    window._current_job_id = "new_job"
    window._force_stop_target = ("old_job", 123)
    window._on_force_stop_timeout()
    assert fake.terminate_called == 0
    assert fake.kill_called == 0


def test_force_stop_timer_kills_matching_job(qapp):
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=object())
    fake = _FakeProcess(pid=123)
    window._worker_process = fake  # type: ignore[assignment]

    window._current_job_id = "job"
    window._force_stop_target = ("job", 123)
    window._on_force_stop_timeout()
    assert fake.terminate_called == 1
    assert fake.kill_called == 0
