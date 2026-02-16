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


@pytest.mark.smoke
def test_dev_mode_toggle_does_not_show_extra_header_stop(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(10)

    assert not window._dev_mode_checkbox.isChecked()
    assert not hasattr(window, "_stop_button")
    assert not window._dev_mode_enabled

    window._dev_mode_checkbox.setChecked(True)
    QTest.qWait(10)

    assert not hasattr(window, "_stop_button")
    assert window._dev_mode_enabled

    window._dev_mode_checkbox.setChecked(False)
    QTest.qWait(10)

    assert not hasattr(window, "_stop_button")
    assert not window._dev_mode_enabled

    window.close()
