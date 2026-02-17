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
def test_results_panel_export_detailed_pdf_for_selected_leaderboard_entry(
    qapp, monkeypatch, tmp_path: Path
):
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from sst.ui.panels import results_panel as results_panel_module

    panel = results_panel_module.ResultsPanel()
    panel.show()
    QTest.qWait(10)

    artifacts_dir = tmp_path / "artifacts_run"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    request_path = artifacts_dir / "request.json"
    request_path.write_text(json.dumps({"solve": {"mode": "live"}}), encoding="utf-8")

    entry = {
        "signature": "sig-detailed",
        "soft_penalty_total": 8,
        "solution_id": 17,
        "run_id": 99,
        "seed": 5,
        "mode": "LIVE",
        "payload": {
            "run_id": 99,
            "seed": 5,
            "mode": "LIVE",
            "solution_id": 17,
            "panel_names": ["P1", "P2", "P3"],
            "symmetry_line": False,
            "grid": [
                ["+45", "+45", "+45"],
                ["-45", "-45", "DROP"],
                ["0", "0", "DROP"],
                ["0", "0", "DROP"],
                ["-45", "-45", "DROP"],
                ["+45", "+45", "+45"],
            ],
            "rule_report": {"Symmetry": {"penalty": 1, "count": 1}},
            "artifacts_dir": str(artifacts_dir),
            "request_path": str(request_path),
        },
        "soft_breakdown": {"RuleA": 8},
    }

    panel.update_leaderboard([entry])
    QTest.qWait(10)
    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)

    assert panel._export_detailed_pdf_button.isEnabled()

    out_pdf = tmp_path / "detailed_report.pdf"
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(out_pdf), ""),
        raising=True,
    )

    info_calls = []
    warning_calls = []
    observed_languages = []
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda *args, **kwargs: info_calls.append((args, kwargs)),
        raising=True,
    )
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda *args, **kwargs: warning_calls.append((args, kwargs)),
        raising=True,
    )

    settings = QSettings()
    prev_language = settings.value("ui/language", "system")
    settings.setValue("ui/language", "en_US")

    def _fake_worker_run(self):
        observed_languages.append(str(getattr(self, "report_language", "")))
        Path(self.output_pdf_path).write_bytes(b"%PDF-1.4\n%fake\n")
        self.completed.emit(self.output_pdf_path)
        self.finished.emit()

    monkeypatch.setattr(
        results_panel_module._DetailedPdfExportWorker,
        "run",
        _fake_worker_run,
        raising=True,
    )

    panel._on_export_detailed_pdf()

    for _ in range(40):
        QTest.qWait(20)
        if out_pdf.exists() and panel._detailed_pdf_thread is None:
            break

    assert out_pdf.exists()
    assert out_pdf.stat().st_size > 0
    assert not warning_calls
    assert info_calls
    assert observed_languages == ["en"]
    assert panel._export_detailed_pdf_button.isEnabled()

    settings.setValue("ui/language", prev_language)
