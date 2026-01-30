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
def test_results_panel_live_history_dropdown_does_not_overwrite_view(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    run1 = 12
    seed1 = 1
    panel.on_live_run_started(run_id=run1, seed=seed1)
    QTest.qWait(10)

    entries1 = [
        {
            "signature": "r1a",
            "soft_penalty_total": 10,
            "solution_id": 1,
            "run_id": run1,
            "seed": seed1,
            "payload": {"panel_names": ["P1"], "grid": [["0"]]},
        },
        {
            "signature": "r1b",
            "soft_penalty_total": 5,
            "solution_id": 2,
            "run_id": run1,
            "seed": seed1,
            "payload": {"panel_names": ["P1"], "grid": [["90"]]},
        },
    ]
    panel.update_live_leaderboard(run_id=run1, entries=entries1)
    QTest.qWait(10)

    assert panel._run_history_combo.count() == 1
    assert panel._leaderboard_table.rowCount() == 2

    run2 = 13
    seed2 = 2
    panel.on_live_run_started(run_id=run2, seed=seed2)
    QTest.qWait(10)

    assert panel._run_history_combo.count() == 2
    assert panel._leaderboard_table.rowCount() == 0

    entries2 = [
        {
            "signature": "r2a",
            "soft_penalty_total": 7,
            "solution_id": 1,
            "run_id": run2,
            "seed": seed2,
            "payload": {"panel_names": ["P1"], "grid": [["+45"]]},
        }
    ]
    panel.update_live_leaderboard(run_id=run2, entries=entries2)
    QTest.qWait(10)

    assert panel._leaderboard_table.rowCount() == 1
    assert panel._leaderboard_table.item(0, 3).text() == "r2a"

    # Switch to run1 and ensure live updates for run2 don't overwrite the table.
    idx_run1 = panel._index_for_run_id(run1)
    assert idx_run1 >= 0
    panel._run_history_combo.setCurrentIndex(idx_run1)
    QTest.qWait(10)

    assert panel._leaderboard_table.rowCount() == 2
    assert panel._leaderboard_table.item(0, 3).text() == "r1a"
    assert panel._history_indicator_label.isVisible()

    entries2_updated = [
        {
            "signature": "r2b",
            "soft_penalty_total": 1,
            "solution_id": 2,
            "run_id": run2,
            "seed": seed2,
            "payload": {"panel_names": ["P1"], "grid": [["-45"]]},
        }
    ]
    panel.update_live_leaderboard(run_id=run2, entries=entries2_updated)
    QTest.qWait(10)

    # Still viewing run1.
    assert panel._leaderboard_table.rowCount() == 2
    assert panel._leaderboard_table.item(0, 3).text() == "r1a"

    # Selecting a row from history should still render a preview.
    panel._leaderboard_table.selectRow(1)
    QTest.qWait(10)
    pixmap = panel._preview_label.pixmap()
    assert pixmap is not None and not pixmap.isNull()

    # Go back to the live run and see its updated leaderboard.
    idx_run2 = panel._index_for_run_id(run2)
    assert idx_run2 >= 0
    panel._run_history_combo.setCurrentIndex(idx_run2)
    QTest.qWait(10)

    assert panel._leaderboard_table.rowCount() == 1
    assert panel._leaderboard_table.item(0, 3).text() == "r2b"

