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
def test_results_panel_leaderboard_row_renders_colored_preview(qapp):
    from PySide6.QtTest import QTest
    from PySide6.QtGui import QColor

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()

    entries = [
        {
            "signature": "sig1",
            "soft_penalty_total": 10,
            "solution_id": 1,
            "payload": {
                "panel_names": ["P1", "P2", "P3", "P4", "P5"],
                "symmetry_line": False,
                "grid": [["0", "90", "+45", "-45", "DROP"]],
            },
            "soft_breakdown": {"RuleA": 10},
        },
    ]

    panel.update_leaderboard(entries)
    QTest.qWait(10)

    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)

    assert panel._preview_stack.currentWidget() == panel._preview_label
    pixmap = panel._preview_label.pixmap()
    assert pixmap is not None and not pixmap.isNull()

    image = pixmap.toImage()
    dpr = pixmap.devicePixelRatio()

    # Sample inside each cell (avoid borders/text) and verify we have non-white colors.
    samples = []
    for col in range(5):
        x = int((col * 60 + 10) * dpr)
        y = int((36 + 10) * dpr)
        assert 0 <= x < image.width()
        assert 0 <= y < image.height()
        samples.append(QColor(image.pixel(x, y)).name().lower())

    assert samples[0] == "#e53935"  # 0°
    assert samples[1] == "#90caf9"  # 90°
    assert samples[2] == "#f2c84b"  # +45°
    assert samples[3] == "#43a047"  # -45°
    assert samples[4] == "#ffffff"  # DROP

    assert "Rank: 1" in panel._details_text.toPlainText()
