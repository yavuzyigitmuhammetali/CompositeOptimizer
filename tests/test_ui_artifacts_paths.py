from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


class _FakeWorkerClient:
    def start(self, *, job_id: str, request: dict) -> None:
        return None

    def stop(self, *, job_id: str) -> None:
        return None


def test_artifacts_base_dir_source(monkeypatch):
    from sst.ui.main_window import MainWindow

    monkeypatch.delattr(sys, "frozen", raising=False)
    assert MainWindow._artifacts_base_dir() == Path("artifacts") / "ui_runs"


def test_build_request_uses_writable_appdata_when_frozen(qapp, monkeypatch, tmp_path):
    import sst.ui.main_window as mw

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(
        mw.QStandardPaths, "writableLocation", lambda *_args: str(tmp_path)
    )

    window = mw.MainWindow(worker_client=_FakeWorkerClient())
    monkeypatch.setattr(
        window._basic_mode_panel, "get_panels", lambda: [], raising=False
    )
    monkeypatch.setattr(
        window._rule_panel, "get_rules_config", lambda: [], raising=False
    )
    monkeypatch.setattr(
        window._rule_panel, "get_drop_off_config", lambda: {}, raising=False
    )
    monkeypatch.setattr(
        window._solve_mode_panel,
        "get_solve_config",
        lambda: {"mode": "live", "random_seed": 1},
        raising=False,
    )

    request = window._build_request()

    out_dir = Path(request["artifacts"]["output_dir"])
    assert out_dir.is_absolute()
    assert str(out_dir).startswith(str(tmp_path))
    assert out_dir.parent == tmp_path / "ui_runs"
    window.close()
