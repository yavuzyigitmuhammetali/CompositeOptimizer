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
def test_configure_panels_dialog_uses_0_45_m45_90_order_and_ratio_column(qapp):
    from sst.ui.panels.basic_mode_panel import ConfigurePanelsDialog

    dialog = ConfigurePanelsDialog(
        [{"name": "P1", "count0": 4, "count90": 4, "count45": 4, "countm45": 4}]
    )

    headers = [
        dialog._table.horizontalHeaderItem(index).text()
        for index in range(dialog._table.columnCount())
    ]
    assert headers == [
        "Panel",
        "0°",
        "+45°",
        "-45°",
        "90°",
        "Total",
        "Ratio % (0/±45/90)",
    ]
    assert dialog._table.item(0, 5).text() == "16"
    assert dialog._table.item(0, 6).text() == "25/50/25"
    assert dialog._table.cellWidget(0, 1).value() == 4
    assert dialog._table.cellWidget(0, 2).value() == 4
    assert dialog._table.cellWidget(0, 3).value() == 4
    assert dialog._table.cellWidget(0, 4).value() == 4


@pytest.mark.smoke
def test_basic_mode_panel_summary_shows_ratio_in_requested_order(qapp):
    from sst.ui.panels.basic_mode_panel import BasicModePanel

    panel = BasicModePanel()
    assert panel.set_panels(
        [{"name": "P1", "count0": 4, "count90": 4, "count45": 4, "countm45": 4}],
        emit_changed=False,
    )

    summary = panel._summary_label.text()
    assert "0:4 +45:4 -45:4 90:4" in summary
    assert "Ratio 0/±45/90=25/50/25" in summary


@pytest.mark.smoke
def test_basic_mode_panel_growth_keeps_generated_angle_targets_paintable(qapp):
    from sst.ui.panels.basic_mode_panel import BasicModePanel

    panel = BasicModePanel()
    panel._on_panel_count_changed(10)

    generated = panel.get_panels()[-1]
    assert generated["count0"] >= 1
    assert generated["count90"] >= 1
    assert generated["count45"] >= 1
    assert generated["countm45"] >= 1
    assert (
        sum(generated[key] for key in ("count0", "count90", "count45", "countm45")) == 4
    )


@pytest.mark.smoke
def test_basic_mode_panel_warns_when_any_ratio_group_drops_below_10_percent(qapp):
    from sst.ui.panels.basic_mode_panel import BasicModePanel

    panel = BasicModePanel()
    assert panel.set_panels(
        [{"name": "P1", "count0": 1, "count90": 7, "count45": 2, "countm45": 2}],
        emit_changed=False,
    )

    label = panel._validation_layout.labelForField(panel._orientation_indicator)
    assert label is not None
    assert label.text() == "0° / ±45° / 90° Ratio:"
    warning = panel._orientation_indicator.text()
    assert "recommended 10% minimum" in warning
    assert "0°=8.3%" in warning


@pytest.mark.smoke
def test_configure_panels_dialog_color_coding_is_checkbox_controlled(qapp):
    from PySide6.QtCore import Qt

    from sst.ui.panels.basic_mode_panel import ConfigurePanelsDialog

    dialog = ConfigurePanelsDialog(
        [{"name": "P1", "count0": 1, "count90": 7, "count45": 2, "countm45": 2}]
    )

    zero_editor = dialog._table.cellWidget(0, 1)
    ratio_item = dialog._table.item(0, 6)

    assert zero_editor is not None
    assert dialog._highlight_checkbox.isChecked() is False
    assert zero_editor.styleSheet() == ""
    assert ratio_item is not None
    assert ratio_item.data(Qt.ItemDataRole.BackgroundRole) is None
    assert "&bull;" in dialog._warnings_label.text()

    dialog._highlight_checkbox.setChecked(True)
    dialog._warnings_toggle.setChecked(True)

    assert "background-color:" in zero_editor.styleSheet()
    assert ratio_item.data(Qt.ItemDataRole.BackgroundRole) is not None
    assert "display:inline-block" in dialog._warnings_label.text()
    assert (
        "0° ratio fell below the recommended 10% minimum"
        in dialog._warnings_label.text()
    )


@pytest.mark.smoke
def test_basic_mode_panel_orientation_warning_explains_what_ratio_means(qapp):
    from sst.ui.panels.basic_mode_panel import BasicModePanel

    panel = BasicModePanel()
    assert panel.set_panels(
        [{"name": "P1", "count0": 8, "count90": 1, "count45": 1, "countm45": 0}],
        emit_changed=False,
    )

    warning = panel._orientation_indicator.text()
    assert "0° / ±45° / 90° ratio is outside the allowed range" in warning
    assert "0°: 8 ply (80.0%) -> above maximum 67%" in warning


@pytest.mark.smoke
def test_configure_panels_dialog_uses_theme_aware_highlight_colors(qapp):
    from PySide6.QtGui import QColor, QPalette

    from sst.ui.panels.basic_mode_panel import ConfigurePanelsDialog
    from sst.ui.theme import THEME_LIGHT, THEME_NIGHT, apply_theme_to_app

    apply_theme_to_app(qapp, THEME_LIGHT)
    light_dialog = ConfigurePanelsDialog(
        [{"name": "P1", "count0": 1, "count90": 7, "count45": 2, "countm45": 2}]
    )
    light_dialog._highlight_checkbox.setChecked(True)
    light_palette = light_dialog._issue_palette("0")

    apply_theme_to_app(qapp, THEME_NIGHT)
    dark_dialog = ConfigurePanelsDialog(
        [{"name": "P1", "count0": 1, "count90": 7, "count45": 2, "countm45": 2}]
    )
    dark_dialog._highlight_checkbox.setChecked(True)
    dark_palette = dark_dialog._issue_palette("0")

    assert light_palette["bg"] != dark_palette["bg"]
    assert light_palette["fg"] != dark_palette["fg"]
    assert (
        "background-color: " + dark_palette["bg"]
        in dark_dialog._table.cellWidget(0, 1).styleSheet()
    )
    assert (
        ConfigurePanelsDialog._contrast_ratio(
            QColor(dark_palette["bg"]),
            QColor(dark_palette["fg"]),
        )
        >= 4.5
    )
    assert (
        ConfigurePanelsDialog._contrast_ratio(
            qapp.palette().color(QPalette.ColorRole.Window),
            QColor(dark_palette["body_fg"]),
        )
        >= 4.5
    )
    assert (
        ConfigurePanelsDialog._contrast_ratio(
            QColor(dark_palette["bg"]),
            QColor(dark_palette["border"]),
        )
        >= 1.2
    )

    light_dialog.close()
    dark_dialog.close()
    apply_theme_to_app(qapp, THEME_LIGHT)
