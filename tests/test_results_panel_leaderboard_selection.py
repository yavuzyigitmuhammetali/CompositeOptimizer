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
    row_height_px = 32
    header_height_px = int(round((pixmap.height() / dpr) - row_height_px))

    # Sample inside each cell (avoid borders/text) and verify we have non-white colors.
    samples = []
    for col in range(5):
        x = int((col * 60 + 10) * dpr)
        y = int((header_height_px + 10) * dpr)
        assert 0 <= x < image.width()
        assert 0 <= y < image.height()
        samples.append(QColor(image.pixel(x, y)).name().lower())

    assert samples[0] == "#e53935"  # 0°
    assert samples[1] == "#90caf9"  # 90°
    assert samples[2] == "#f2c84b"  # +45°
    assert samples[3] == "#43a047"  # -45°
    assert samples[4] == "#ffffff"  # DROP

    assert "Rank: 1" in panel._details_text.toPlainText()


@pytest.mark.smoke
def test_results_panel_leaderboard_hover_shows_soft_rule_summary(qapp):
    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()

    entries = [
        {
            "signature": "sig1",
            "soft_penalty_total": 15,
            "solution_id": 1,
            "payload": {"grid": [["0"]]},
            "soft_breakdown": {"RuleA": 12, "RuleB": 3},
        },
    ]
    panel.update_leaderboard(entries)

    tooltip = panel._leaderboard_table.item(0, 0).toolTip()
    assert "Soft penalties (total 15):" in tooltip
    assert "RuleA: 12" in tooltip
    assert "RuleB: 3" in tooltip


@pytest.mark.smoke
def test_results_panel_leaderboard_double_click_opens_report(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    entries = [
        {
            "signature": "sig1",
            "soft_penalty_total": 10,
            "solution_id": 42,
            "payload": {"run_id": 7, "solution_id": 42, "grid": [["0"]]},
            "soft_breakdown": {"RuleA": 10},
        },
    ]
    panel.update_leaderboard(entries)
    QTest.qWait(10)

    calls = []

    def _fake_show(*, entry, rank):
        calls.append((entry.get("signature"), int(rank)))

    panel._show_entry_report_dialog = _fake_show  # type: ignore[method-assign]
    panel._leaderboard_table.cellDoubleClicked.emit(0, 0)
    QTest.qWait(10)

    assert calls == [("sig1", 1)]


@pytest.mark.smoke
def test_results_panel_report_text_is_human_readable_and_non_json(qapp):
    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    report_text = panel._build_entry_report_text(
        entry={
            "signature": "sig1",
            "soft_penalty_total": 10,
            "solution_id": 42,
            "found_elapsed_ms": 530,
            "payload": {
                "run_id": 7,
                "solution_id": 42,
                "summary": {"objective_value": 10, "status": "FEASIBLE"},
                "metrics": {"symmetric": True},
                "rule_report": {"RuleA": {"penalty": 10, "count": 2}},
                "grid": [["0", "90", "DROP"]],
            },
            "soft_breakdown": {"RuleA": 10},
        },
        rank=1,
    )

    assert "Summary:" in report_text
    assert "Soft Rule Penalties:" in report_text
    assert "Rule Penalties:" in report_text
    assert "Metrics:" in report_text
    assert "RuleA: 10 points, 2 violations" in report_text
    assert "Raw Entry JSON:" not in report_text
    assert "Raw Payload JSON:" not in report_text
    assert "{\n" not in report_text


@pytest.mark.smoke
def test_results_panel_topn_footer_toggle_collapses_and_expands(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from sst.ui.panels.results_panel import ResultsPanel
    from sst.ui.adaptive import ViewportClass

    panel = ResultsPanel()
    panel.set_viewport_class(ViewportClass.MEDIUM)
    panel.show()
    QTest.qWait(10)

    entries = [
        {
            "signature": "sig1",
            "soft_penalty_total": 10,
            "solution_id": 1,
            "payload": {"panel_names": ["P1"], "symmetry_line": False, "grid": [["0"]]},
        },
    ]

    panel.update_leaderboard(entries)
    QTest.qWait(10)
    assert panel._topn_footer_widget.isVisible()
    assert panel._leaderboard_group.isVisible()
    assert panel._topn_footer_widget.maximumWidth() >= 420
    assert (
        panel._topn_footer_widget.geometry().x() <= panel._preview_widget.geometry().x()
    )
    assert panel._workspace_splitter is not None

    initial_left_size = panel._workspace_splitter.sizes()[0]
    panel._workspace_splitter.setSizes([640, 400])
    QTest.qWait(10)
    left_size_after_drag = panel._workspace_splitter.sizes()[0]
    assert left_size_after_drag >= max(
        panel._leaderboard_sidebar_min_width(), initial_left_size
    )
    cached_sidebar_width = panel._topn_sidebar_width_px
    if cached_sidebar_width is not None:
        assert abs(cached_sidebar_width - left_size_after_drag) <= 8

    panel._topn_toggle_button.click()
    QTest.qWait(10)
    assert panel._topn_toggle_button.arrowType() == Qt.ArrowType.RightArrow
    assert not panel._leaderboard_group.isVisible()
    assert panel._topn_footer_widget.isVisible()
    assert panel._topn_footer_widget.maximumWidth() <= 64

    panel._topn_toggle_button.click()
    QTest.qWait(10)
    assert panel._topn_toggle_button.arrowType() == Qt.ArrowType.DownArrow
    assert panel._leaderboard_group.isVisible()
    restored_left = panel._workspace_splitter.sizes()[0]
    if cached_sidebar_width is not None:
        assert restored_left >= max(
            panel._leaderboard_sidebar_min_width(), cached_sidebar_width - 8
        )
    else:
        assert restored_left >= panel._leaderboard_sidebar_min_width()


@pytest.mark.smoke
def test_results_panel_zoom_supports_one_percent(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    assert panel._zoom_slider.minimum() == 1
    panel._zoom_slider.setValue(1)
    QTest.qWait(10)

    assert panel._zoom_label.text() == "1%"
    assert panel._zoom_factor == pytest.approx(0.01)
