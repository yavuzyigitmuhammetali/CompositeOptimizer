from __future__ import annotations

import json
import os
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


@pytest.mark.smoke
def test_results_panel_export_json_png_and_open_folder_for_selected_leaderboard_entry(
    qapp, monkeypatch, tmp_path: Path
):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    artifacts_dir = tmp_path / "artifacts_run"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    request_path = artifacts_dir / "request.json"
    request_path.write_text(json.dumps({"solve": {"mode": "live"}}), encoding="utf-8")

    entry = {
        "signature": "sig1",
        "soft_penalty_total": 10,
        "solution_id": 1,
        "run_id": 123,
        "seed": 7,
        "mode": "LIVE",
        "payload": {
            "run_id": 123,
            "seed": 7,
            "mode": "LIVE",
            "solution_id": 1,
            "panel_names": ["P1", "P2"],
            "symmetry_line": False,
            "grid": [["0", "DROP"]],
            "artifacts_dir": str(artifacts_dir),
            "request_path": str(request_path),
            "solution_dir": str(artifacts_dir / "solution_0001_does_not_exist"),
        },
        "soft_breakdown": {"RuleA": 10},
    }

    panel.update_leaderboard([entry])
    QTest.qWait(10)
    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)

    # Avoid modal dialogs in tests.
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None, raising=True)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args, **kwargs: None, raising=True)

    out_json = tmp_path / "export.json"

    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(out_json), ""),
        raising=True,
    )
    panel._on_export_json()
    assert out_json.exists()
    exported = json.loads(out_json.read_text(encoding="utf-8"))
    assert exported["solution"]["signature"] == "sig1"
    assert exported["request"]["solve"]["mode"] == "live"

    out_png = tmp_path / "export.png"
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(out_png), ""),
        raising=True,
    )
    panel._on_export_png()
    assert out_png.exists()
    assert out_png.stat().st_size > 0

    # Open folder should attempt to open the artifacts folder (solution_dir doesn't exist).
    open_calls = []
    import subprocess

    monkeypatch.setattr(subprocess, "run", lambda args, **kwargs: open_calls.append(args), raising=True)
    if hasattr(os, "startfile"):
        monkeypatch.setattr(os, "startfile", lambda path: open_calls.append(["startfile", path]), raising=False)

    panel._on_open_folder()
    assert open_calls, "Expected an OS open call"
    assert str(artifacts_dir) in " ".join(str(x) for x in open_calls[0])

