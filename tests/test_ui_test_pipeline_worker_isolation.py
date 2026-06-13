from __future__ import annotations

import json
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


class _FakeProcess:
    def __init__(self) -> None:
        self.writes: List[str] = []

    def state(self) -> int:
        from PySide6.QtCore import QProcess

        return QProcess.ProcessState.Running

    def write(self, data: bytes) -> int:
        text = data.decode("utf-8")
        self.writes.append(text)
        return len(data)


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
            "locks": [],
            "rules": [],
            "drop_off": {},
            "solve": dict(solve_cfg),
            "artifacts": {},
        }

    monkeypatch.setattr(window, "_build_request", _build_request, raising=False)


@pytest.mark.smoke
def test_test_pipeline_worker_is_isolated_from_main_solve_flow(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow
    from sst.ui.test_pipeline.types import TestStepId

    worker = _FakeWorkerClient()
    window = MainWindow(worker_client=worker)
    _patch_window_for_smoke(
        window,
        solve_cfg={"mode": "test", "top_n": 3, "random_seed": 7},
        monkeypatch=monkeypatch,
    )

    window.show()
    QTest.qWait(20)

    # Main solve starts through RunController's worker client.
    window._solve_mode_panel._test_radio.click()
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    assert worker.last_job_id is not None
    assert worker.last_request is not None

    window._on_open_test_lab()
    QTest.qWait(10)
    dialog = window._test_lab_dialog
    assert dialog is not None

    fake_process = _FakeProcess()

    def _ensure_worker_running() -> bool:
        dialog._controller._worker_process = fake_process
        return True

    monkeypatch.setattr(
        dialog._controller,
        "_ensure_worker_running",
        _ensure_worker_running,
        raising=False,
    )

    # Start Test Lab feasibility probe; this must use dialog controller channel.
    dialog._on_run_step_clicked(TestStepId.FEASIBILITY_PROBE)
    QTest.qWait(10)

    assert fake_process.writes, (
        "Test Lab must write a JOB message to its own worker process"
    )
    first_line = fake_process.writes[0].strip().splitlines()[0]
    first_msg = json.loads(first_line)
    assert first_msg.get("type") == "JOB"

    # Main solve worker client state remains intact.
    assert len(worker.starts) == 1
    assert worker.stops == []

    dialog._on_stop_clicked()
    QTest.qWait(10)
    assert any('"type": "STOP"' in chunk for chunk in fake_process.writes)

    window.close()
