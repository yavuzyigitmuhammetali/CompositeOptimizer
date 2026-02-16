from __future__ import annotations

import os

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class _FakeWorkerClient:
    def start(self, *, job_id: str, request):
        return None

    def stop(self, *, job_id: str):
        return None


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.mark.smoke
def test_main_window_keeps_preview_on_right_for_all_viewports(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(20)

    window.resize(900, 700)
    QTest.qWait(20)
    assert window._main_splitter.orientation() == Qt.Orientation.Horizontal
    assert window._solve_mode_panel._compact_mode

    window.resize(1500, 900)
    QTest.qWait(20)
    assert window._main_splitter.orientation() == Qt.Orientation.Horizontal
    assert not window._solve_mode_panel._compact_mode

    window.close()


@pytest.mark.smoke
def test_main_window_allows_narrow_preview_width(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(20)

    window.resize(1300, 820)
    QTest.qWait(20)
    window._main_splitter.setSizes([1200, 100])
    QTest.qWait(20)

    assert window._results_panel.width() <= 180

    window.close()


@pytest.mark.smoke
def test_rule_panel_does_not_embed_nested_scroll_area(qapp):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QScrollArea

    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(20)

    nested_scrolls = window._rule_panel.findChildren(QScrollArea)
    assert nested_scrolls == []

    window.close()


@pytest.mark.smoke
def test_rule_panel_weight_controls_default_to_1000_and_allow_adjustment(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.rule_panel import (
        ABSOLUTE_RULE_WEIGHT_MAX,
        DEFAULT_RULE_WEIGHT_MAX,
        RuleSetPanel,
    )

    panel = RuleSetPanel()
    panel.show()
    QTest.qWait(20)

    rule = panel._rule_widgets["GeneralDisorientation"]
    assert rule._weight_slider is not None
    assert rule._weight_spin is not None
    assert rule._weight_slider.maximum() == DEFAULT_RULE_WEIGHT_MAX
    assert rule._weight_spin.maximum() == DEFAULT_RULE_WEIGHT_MAX

    assert panel._drop_weight_slider is not None
    assert panel._drop_weight_spin is not None
    assert panel._drop_weight_slider.maximum() == DEFAULT_RULE_WEIGHT_MAX
    assert panel._drop_weight_spin.maximum() == DEFAULT_RULE_WEIGHT_MAX

    panel.set_rule_weight_max(ABSOLUTE_RULE_WEIGHT_MAX)
    assert rule._weight_slider.maximum() == ABSOLUTE_RULE_WEIGHT_MAX
    assert rule._weight_spin.maximum() == ABSOLUTE_RULE_WEIGHT_MAX
    rule._weight_spin.setValue(ABSOLUTE_RULE_WEIGHT_MAX)
    assert rule.get_config()["weight"] == ABSOLUTE_RULE_WEIGHT_MAX

    assert panel._drop_weight_slider.maximum() == ABSOLUTE_RULE_WEIGHT_MAX
    assert panel._drop_weight_spin.maximum() == ABSOLUTE_RULE_WEIGHT_MAX
    panel._drop_weight_spin.setValue(ABSOLUTE_RULE_WEIGHT_MAX)
    assert panel.get_drop_off_config()["weight"] == ABSOLUTE_RULE_WEIGHT_MAX

    panel.close()
