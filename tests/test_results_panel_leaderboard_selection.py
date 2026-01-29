from __future__ import annotations

import os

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
def test_results_panel_leaderboard_row_renders_grid(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()

    entries = [
        {
            "signature": "sig1",
            "soft_penalty_total": 10,
            "solution_id": 1,
            "payload": {"grid": [["0", "DROP"], ["90", "+45"]]},
            "soft_breakdown": {"RuleA": 10},
        },
        {
            "signature": "sig2",
            "soft_penalty_total": 5,
            "solution_id": 2,
            "payload": {"grid": [["-45", "0"]]},
            "soft_breakdown": {"RuleA": 5},
        },
    ]

    panel.update_leaderboard(entries)
    QTest.qWait(10)

    panel._leaderboard_table.selectRow(1)
    QTest.qWait(10)

    assert panel._preview_stack.currentWidget() == panel._grid_table
    assert panel._grid_table.item(0, 0).text() == "-45"
    assert "Rank: 2" in panel._details_text.toPlainText()

