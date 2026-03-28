from __future__ import annotations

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


def _materials(*, valid: bool = True) -> dict:
    return {
        "units": {"modulus": "GPa", "length": "mm"},
        "cards": [
            {
                "id": "DEFAULT",
                "name": "Default UD",
                "E1": 135.0 if valid else 0.0,
                "E2": 10.0,
                "G12": 5.0,
                "nu12": 0.3,
                "ply_thickness": 0.125,
            }
        ],
        "global_card_id": "DEFAULT",
        "panel_overrides": [],
        "ply_overrides": [],
    }


@pytest.mark.smoke
def test_results_panel_calculate_abd_button_tracks_material_validity(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()

    entry = {
        "signature": "sig1",
        "soft_penalty_total": 0,
        "solution_id": 1,
        "payload": {
            "panel_names": ["P1"],
            "grid": [["0"], ["90"]],
            "materials": _materials(valid=True),
        },
    }
    panel.update_leaderboard([entry])
    QTest.qWait(10)
    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)
    assert panel._calculate_abd_button.isEnabled()

    invalid_entry = {
        "signature": "sig2",
        "soft_penalty_total": 0,
        "solution_id": 2,
        "payload": {
            "panel_names": ["P1"],
            "grid": [["0"], ["90"]],
            "materials": _materials(valid=False),
        },
    }
    panel.update_leaderboard([invalid_entry])
    QTest.qWait(10)
    assert not panel._calculate_abd_button.isEnabled()
    assert "E1 > 0" in panel._calculate_abd_button.toolTip()
    assert panel._selected_leaderboard_entry == invalid_entry


@pytest.mark.smoke
def test_results_panel_refreshes_selected_entry_when_signature_is_reused(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()

    original_entry = {
        "signature": "sig1",
        "soft_penalty_total": 0,
        "solution_id": 1,
        "payload": {
            "panel_names": ["P1"],
            "grid": [["0"], ["90"]],
            "materials": _materials(valid=True),
        },
    }
    panel.update_leaderboard([original_entry])
    QTest.qWait(10)
    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)
    assert panel._calculate_abd_button.isEnabled()

    refreshed_entry = {
        "signature": "sig1",
        "soft_penalty_total": 0,
        "solution_id": 1,
        "payload": {
            "panel_names": ["P1"],
            "grid": [["0"], ["90"]],
            "materials": _materials(valid=False),
        },
    }
    panel.update_leaderboard([refreshed_entry])
    QTest.qWait(10)

    assert panel._selected_leaderboard_entry == refreshed_entry
    assert not panel._calculate_abd_button.isEnabled()
    assert "E1 > 0" in panel._calculate_abd_button.toolTip()


@pytest.mark.smoke
def test_results_panel_clears_selected_entry_when_leaderboard_empties(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()

    entry = {
        "signature": "sig1",
        "soft_penalty_total": 0,
        "solution_id": 1,
        "payload": {
            "panel_names": ["P1"],
            "grid": [["0"], ["90"]],
            "materials": _materials(valid=True),
        },
    }
    panel.update_leaderboard([entry])
    QTest.qWait(10)
    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)
    assert panel._selected_leaderboard_entry == entry

    panel.update_leaderboard([])
    QTest.qWait(10)

    assert panel._selected_leaderboard_entry is None
    assert not panel._calculate_abd_button.isEnabled()
    assert "Select a solution first." in panel._calculate_abd_button.toolTip()


@pytest.mark.smoke
def test_results_panel_calculate_abd_opens_dialog(qapp, monkeypatch, tmp_path: Path):
    from PySide6.QtTest import QTest

    from sst.ui.dialogs.abd_report_dialog import AbdReportDialog
    from sst.ui.panels import results_panel as results_panel_module

    panel = results_panel_module.ResultsPanel()
    panel.show()

    entry = {
        "signature": "sig1",
        "soft_penalty_total": 0,
        "solution_id": 1,
        "payload": {
            "panel_names": ["P1"],
            "grid": [["0"], ["90"]],
            "materials": _materials(valid=True),
        },
    }
    panel.update_leaderboard([entry])
    QTest.qWait(10)
    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)

    opened = []

    def _fake_exec(self):
        opened.append(self.windowTitle())
        return 0

    monkeypatch.setattr(AbdReportDialog, "exec", _fake_exec, raising=True)
    panel._on_calculate_abd()

    for _ in range(30):
        QTest.qWait(20)
        if opened and panel._abd_thread is None:
            break

    assert opened == ["ABD Report"]
    assert panel._abd_thread is None
