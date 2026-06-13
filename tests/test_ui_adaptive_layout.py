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
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QScrollArea

    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(20)

    nested_scrolls = window._rule_panel.findChildren(QScrollArea)
    assert len(nested_scrolls) == 1
    cards_scroll = nested_scrolls[0]
    assert (
        cards_scroll.horizontalScrollBarPolicy()
        == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )
    assert (
        cards_scroll.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded
    )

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


@pytest.mark.smoke
def test_rule_panel_sawtooth_angle_shows_angle_valley_weight_controls(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.rule_panel import RuleSetPanel

    panel = RuleSetPanel()
    panel.show()
    QTest.qWait(20)

    assert panel._drop_strategy_combo is not None
    assert panel._drop_angle_valley_count_spin is not None
    assert panel._drop_angle_valley_depth_spin is not None

    saw_idx = panel._drop_strategy_combo.findData("SAWTOOTH")
    assert saw_idx >= 0
    panel._drop_strategy_combo.setCurrentIndex(saw_idx)
    QTest.qWait(20)
    assert not panel._drop_angle_valley_count_spin.isVisible()
    assert not panel._drop_angle_valley_depth_spin.isVisible()

    angle_idx = panel._drop_strategy_combo.findData("SAWTOOTH_ANGLE")
    assert angle_idx >= 0
    panel._drop_strategy_combo.setCurrentIndex(angle_idx)
    QTest.qWait(20)
    assert panel._drop_angle_valley_count_spin.isVisible()
    assert panel._drop_angle_valley_depth_spin.isVisible()

    panel._drop_angle_valley_count_spin.setValue(7)
    panel._drop_angle_valley_depth_spin.setValue(9)
    cfg = panel.get_drop_off_config()
    params = cfg.get("params") or {}
    assert cfg.get("strategy_id") == "SAWTOOTH_ANGLE"
    assert int(params.get("angle_valley_count_weight")) == 7
    assert int(params.get("angle_valley_depth_weight")) == 9

    assert panel.set_profile_config(
        rules=[],
        drop_off={
            "enabled": True,
            "strategy_id": "SAWTOOTH_ANGLE",
            "weight": 10,
            "params": {
                "valley_count_weight": 2,
                "valley_depth_weight": 3,
                "angle_valley_count_weight": 11,
                "angle_valley_depth_weight": 13,
            },
        },
        emit_changed=False,
    )
    cfg = panel.get_drop_off_config()
    params = cfg.get("params") or {}
    assert int(params.get("valley_count_weight")) == 2
    assert int(params.get("valley_depth_weight")) == 3
    assert int(params.get("angle_valley_count_weight")) == 11
    assert int(params.get("angle_valley_depth_weight")) == 13

    panel.close()


@pytest.mark.smoke
def test_rule_panel_ply_drop_alternation_shows_cross_weight_control(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.rule_panel import RuleSetPanel

    panel = RuleSetPanel()
    panel.show()
    QTest.qWait(20)

    assert panel._drop_strategy_combo is not None
    assert panel._drop_cross_boundary_spin is not None
    assert panel._drop_same_angle_order_window_spin is not None
    assert panel._drop_valley_count_spin is not None
    assert panel._drop_valley_depth_spin is not None

    alt_idx = panel._drop_strategy_combo.findData("PLY_DROP_ALTERNATION")
    assert alt_idx >= 0
    panel._drop_strategy_combo.setCurrentIndex(alt_idx)
    QTest.qWait(20)
    assert panel._drop_cross_boundary_spin.isVisible()
    assert not panel._drop_same_angle_order_window_spin.isVisible()
    assert not panel._drop_valley_count_spin.isVisible()
    assert not panel._drop_valley_depth_spin.isVisible()

    panel._drop_cross_boundary_spin.setValue(6)
    cfg = panel.get_drop_off_config()
    params = cfg.get("params") or {}
    assert cfg.get("strategy_id") == "PLY_DROP_ALTERNATION"
    assert int(params.get("cross_boundary_weight")) == 6
    assert "valley_count_weight" not in params

    assert panel.set_profile_config(
        rules=[],
        drop_off={
            "enabled": True,
            "strategy_id": "SAWTOOTH_CROSS",
            "weight": 10,
            "params": {"cross_boundary_weight": 12},
        },
        emit_changed=False,
    )
    cfg = panel.get_drop_off_config()
    params = cfg.get("params") or {}
    assert cfg.get("strategy_id") == "PLY_DROP_ALTERNATION"
    assert int(params.get("cross_boundary_weight")) == 12

    panel.close()


@pytest.mark.smoke
def test_rule_panel_same_angle_order_break_shows_cross_weight_control(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.rule_panel import RuleSetPanel

    panel = RuleSetPanel()
    panel.show()
    QTest.qWait(20)

    assert panel._drop_strategy_combo is not None
    assert panel._drop_cross_boundary_spin is not None
    assert panel._drop_same_angle_order_window_spin is not None

    idx = panel._drop_strategy_combo.findData("SAME_ANGLE_ORDER_BREAK")
    assert idx >= 0
    panel._drop_strategy_combo.setCurrentIndex(idx)
    QTest.qWait(20)
    assert panel._drop_cross_boundary_spin.isVisible()
    assert panel._drop_same_angle_order_window_spin.isVisible()
    assert not panel._drop_valley_count_spin.isVisible()
    assert not panel._drop_valley_depth_spin.isVisible()

    panel._drop_cross_boundary_spin.setValue(8)
    panel._drop_same_angle_order_window_spin.setValue(5)
    cfg = panel.get_drop_off_config()
    params = cfg.get("params") or {}
    assert cfg.get("strategy_id") == "SAME_ANGLE_ORDER_BREAK"
    assert int(params.get("cross_boundary_weight")) == 8
    assert int(params.get("same_angle_order_window")) == 5

    assert panel.set_profile_config(
        rules=[],
        drop_off={
            "enabled": True,
            "strategy_id": "SAME_ANGLE_ORDER_BREAK",
            "weight": 10,
            "params": {
                "cross_boundary_weight": 12,
                "same_angle_order_window": 6,
            },
        },
        emit_changed=False,
    )
    cfg = panel.get_drop_off_config()
    params = cfg.get("params") or {}
    assert int(params.get("cross_boundary_weight")) == 12
    assert int(params.get("same_angle_order_window")) == 6

    panel.close()


@pytest.mark.smoke
def test_rule_panel_cards_drive_detail_editor_and_selection(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from sst.ui.panels.rule_panel import DROP_OFF_CARD_KEY, FlowLayout, RuleSetPanel

    panel = RuleSetPanel()
    panel.show()
    QTest.qWait(20)

    assert panel._rule_cards
    assert panel._rule_detail_stack is not None
    assert panel._rules_splitter is not None
    assert panel._rules_layout is not None
    assert isinstance(panel._rules_layout, FlowLayout)
    assert panel._rule_detail_group is not None
    assert panel._rule_detail_group.maximumWidth() <= 520

    assert DROP_OFF_CARD_KEY in panel._rule_cards
    card_size_constraints = {
        (
            card.minimumWidth(),
            card.maximumWidth(),
            card.minimumHeight(),
            card.maximumHeight(),
        )
        for card in panel._rule_cards.values()
    }
    assert len(card_size_constraints) == 1
    drop_card = panel._rule_cards[DROP_OFF_CARD_KEY]
    assert drop_card._enabled_toggle is not None
    QTest.mouseClick(drop_card, Qt.MouseButton.LeftButton)
    QTest.qWait(10)
    assert panel._selected_rule_name == DROP_OFF_CARD_KEY
    assert panel._rule_detail_stack.currentWidget() == panel._drop_group
    drop_card._enabled_toggle.setChecked(False)
    QTest.qWait(10)
    assert not bool(panel.get_drop_off_config().get("enabled"))
    drop_card._enabled_toggle.setChecked(True)
    QTest.qWait(10)
    assert bool(panel.get_drop_off_config().get("enabled"))
    assert drop_card._weight_spin is not None
    drop_card._weight_spin.setValue(222)
    QTest.qWait(10)
    assert int(panel.get_drop_off_config().get("weight", -1)) == 222

    target_name = "GeneralDisorientation"
    card = panel._rule_cards[target_name]
    widget = panel._rule_widgets[target_name]

    QTest.mouseClick(card, Qt.MouseButton.LeftButton)
    QTest.qWait(10)
    assert panel._selected_rule_name == target_name
    assert panel._rule_detail_stack.currentWidget() == widget
    assert card._enabled_toggle is not None
    card._enabled_toggle.setChecked(False)
    QTest.qWait(10)
    assert widget.get_config()["enabled"] is False
    card._enabled_toggle.setChecked(True)
    QTest.qWait(10)
    assert widget.get_config()["enabled"] is True

    assert card._mode_combo is not None
    card._mode_combo.setCurrentIndex(0)  # HARD
    QTest.qWait(10)
    assert widget.get_config()["mode"] == "HARD"

    card._mode_combo.setCurrentIndex(1)  # SOFT
    QTest.qWait(10)
    assert widget.get_config()["mode"] == "SOFT"
    assert card._weight_spin is not None
    card._weight_spin.setValue(321)
    QTest.qWait(10)
    assert int(widget.get_config()["weight"]) == 321

    widget._enabled_checkbox.setChecked(False)
    QTest.qWait(10)
    assert widget._mode_combo is not None
    assert widget._mode_combo.isEnabled()
    assert widget._weight_spin is not None
    assert widget._weight_spin.isEnabled()
    widget._mode_combo.setCurrentIndex(0)
    widget._weight_spin.setValue(123)
    QTest.qWait(10)
    assert widget.get_config()["mode"] == "HARD"
    assert int(widget.get_config()["weight"]) == 123
    assert "(Disabled)" in card._title_label.text()

    panel.close()


@pytest.mark.smoke
def test_rule_panel_detail_help_button_has_hover_and_full_props_dialog(
    qapp, monkeypatch
):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from sst.ui.i18n import LANGUAGE_EN_US, get_translation_manager
    from sst.ui.panels.rule_panel import RuleSetPanel

    opened = []

    def _fake_exec(dialog):
        content = getattr(dialog, "_content", None)
        opened.append(
            {
                "title": str(dialog.windowTitle()),
                "detail_lines": tuple(getattr(content, "detail_lines", ())),
            }
        )
        return 0

    monkeypatch.setattr(
        "sst.ui.widgets.help_hint.ContextHelpDialog.exec", _fake_exec, raising=True
    )

    manager = get_translation_manager(qapp)
    manager.set_language(LANGUAGE_EN_US, persist=False)

    panel = RuleSetPanel()
    panel.show()
    QTest.qWait(20)

    assert panel._rule_detail_help_button is not None
    help_button = panel._rule_detail_help_button
    assert help_button.text() == "?"
    assert help_button.isVisible()
    assert "click for strategy meanings" in help_button.toolTip().lower()

    # Drop-Off card is selected by default; help should include strategy props.
    help_button.click()
    assert opened
    assert "Drop-Off Strategy" in opened[-1]["title"]
    assert any("strategy_id" in line for line in opened[-1]["detail_lines"])
    assert any("valley_count_weight" in line for line in opened[-1]["detail_lines"])

    # Switch to a regular rule and confirm per-rule param props are shown.
    card = panel._rule_cards["GeneralDisorientation"]
    QTest.mouseClick(card, Qt.MouseButton.LeftButton)
    QTest.qWait(10)
    assert (
        "limits orientation jumps between neighboring plies"
        in help_button.toolTip().lower()
    )

    help_button.click()
    assert "Adjacent Angle Change" in opened[-1]["title"]
    assert any("max_delta_deg" in line for line in opened[-1]["detail_lines"])
    assert any("allow_pm45_adjacency" in line for line in opened[-1]["detail_lines"])
    assert any("Current selection" in line for line in opened[-1]["detail_lines"])
    assert not any(
        "Tikla" in line or "Kisa ozet" in line for line in opened[-1]["detail_lines"]
    )

    # Every rule card should provide a short hover hint when selected.
    for rule_key, rule_card in panel._rule_cards.items():
        QTest.mouseClick(rule_card, Qt.MouseButton.LeftButton)
        QTest.qWait(5)
        assert panel._selected_rule_name == rule_key
        assert help_button.toolTip().strip()

    panel.close()


@pytest.mark.smoke
def test_context_help_dialog_uses_scroll_layout_and_fits_screen(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from sst.ui.widgets.help_hint import ContextHelpContent, ContextHelpDialog

    dialog = ContextHelpDialog(
        content=ContextHelpContent(
            short_hint="hint",
            title="Rule Details",
            intro_text="A long-form explanation should remain readable on smaller screens.",
            detail_lines=(
                "Purpose:",
                "Explain the rule in plain language.",
                "Parameters:",
                "Alpha: First setting.",
                "Beta: Second setting.",
                "Technical keys:",
                "rule_id=demo",
                "param_alpha=true",
            )
            * 8,
            visual_title="At a glance",
            visual_lines=("Short summary", "Actionable next step"),
            closing_note="Closing note",
        )
    )
    dialog.show()
    QTest.qWait(20)

    assert dialog._scroll_area is not None
    assert dialog._scroll_area.widgetResizable()
    assert (
        dialog._scroll_area.horizontalScrollBarPolicy()
        == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )
    available = dialog._available_geometry()
    assert dialog.width() <= available.width()
    assert dialog.height() <= available.height()

    dialog.close()


@pytest.mark.smoke
def test_configure_panels_dialog_collapses_warning_details_by_default(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from sst.ui.panels.basic_mode_panel import ConfigurePanelsDialog

    dialog = ConfigurePanelsDialog(
        panels=[
            {
                "name": "P1",
                "count0": 2,
                "count90": 0,
                "count45": 1,
                "countm45": 0,
            }
        ]
    )
    dialog.show()
    QTest.qWait(20)

    assert dialog._warnings_container.isVisible()
    assert not dialog._warnings_scroll.isVisible()
    assert (
        dialog._warnings_scroll.verticalScrollBarPolicy()
        == Qt.ScrollBarPolicy.ScrollBarAsNeeded
    )
    assert dialog._warnings_toggle.text().startswith("Warnings (")
    assert "&bull;" in dialog._warnings_label.text()

    dialog._warnings_toggle.setChecked(True)
    QTest.qWait(10)
    assert dialog._warnings_scroll.isVisible()
    assert dialog._warnings_label.isVisible()

    dialog.close()
