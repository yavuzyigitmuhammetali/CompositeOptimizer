from __future__ import annotations

import os
from typing import Any, Dict

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class _FakeWorkerClient:
    def start(self, *, job_id: str, request: Dict[str, Any]) -> None:
        return None

    def stop(self, *, job_id: str) -> None:
        return None


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.mark.smoke
def test_paint_grid_dialog_click_flow(qapp):
    from sst.ui.panels.paint_grid_dialog import PaintGridDialog
    from sst.ui.panels.paint_lock_logic import PAINT_TOOLS

    panels = [
        {
            "name": "P1",
            "count0": 2,
            "count90": 2,
            "count45": 0,
            "countm45": 0,
            "thickness": 4,
        },
        {
            "name": "P2",
            "count0": 1,
            "count90": 1,
            "count45": 0,
            "countm45": 0,
            "thickness": 2,
        },
    ]
    dialog = PaintGridDialog(rows=4, panels=panels, rules_config=[], explicit_cells=[])
    assert all(
        dialog._tool_buttons[tool].parentWidget() is dialog._tool_group
        for tool in PAINT_TOOLS
    )
    assert dialog._details_toggle is not None
    assert dialog._details_scroll is not None
    assert not dialog._details_toggle.isChecked()
    assert dialog._details_scroll.isHidden()
    dialog._details_toggle.setChecked(True)
    assert not dialog._details_scroll.isHidden()

    dialog._on_tool_selected("90")
    dialog._on_cell_clicked(0, 1)
    explicit = dialog.explicit_cells()
    locks = dialog.derived_locks()
    assert explicit
    assert any(
        entry["row"] == 0 and entry["panel"] == 1 and entry["value"] == "90"
        for entry in explicit
    )
    assert any(
        entry["row"] == 0 and entry["panel"] == 0 and entry["value"] == "90"
        for entry in locks
    )
    assert any(
        entry["row"] == 0 and entry["panel"] == 1 and entry["value"] == "90"
        for entry in locks
    )


@pytest.mark.smoke
def test_paint_grid_rejected_click_feedback_stays_visible(qapp):
    from sst.ui.panels.paint_grid_dialog import PaintGridDialog

    panels = [
        {
            "name": "P1",
            "count0": 4,
            "count90": 0,
            "count45": 0,
            "countm45": 0,
            "thickness": 4,
        },
    ]
    dialog = PaintGridDialog(rows=4, panels=panels, rules_config=[], explicit_cells=[])
    assert dialog._details_scroll is not None
    assert dialog._details_scroll.isHidden()
    assert dialog._status_label is not None
    assert dialog.layout().indexOf(dialog._status_label) >= 0

    dialog._on_tool_selected("90")
    dialog._on_cell_clicked(0, 0)

    assert dialog.explicit_cells() == []
    assert "exceeds target" in dialog._status_label.text()


@pytest.mark.smoke
def test_paint_grid_can_paint_generated_panel_after_panel_count_growth(qapp):
    from sst.ui.panels.basic_mode_panel import BasicModePanel
    from sst.ui.panels.paint_grid_dialog import PaintGridDialog

    panel = BasicModePanel()
    panel._panel_count_spin.setValue(10)
    rows, _panel_count = panel._panel_dimensions()

    dialog = PaintGridDialog(
        rows=rows,
        panels=panel.get_panels(),
        rules_config=[],
        explicit_cells=[],
    )
    dialog._on_tool_selected("0")
    dialog._on_cell_clicked(0, 9)

    explicit = dialog.explicit_cells()
    assert explicit == [{"row": 0, "panel": 9, "value": "0"}]
    assert "Paint updated" in dialog._status_label.text()


@pytest.mark.smoke
def test_main_window_build_request_includes_locks(qapp):
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=_FakeWorkerClient())
    try:
        assert window._basic_mode_panel.set_panels(
            [
                {"name": "P1", "count0": 2, "count90": 2, "count45": 0, "countm45": 0},
                {"name": "P2", "count0": 1, "count90": 1, "count45": 0, "countm45": 0},
            ],
            emit_changed=False,
        )
        window._basic_mode_panel.set_rules_config([])
        assert window._basic_mode_panel.set_explicit_paint_cells(
            [{"row": 0, "panel": 1, "value": "90"}],
            emit_changed=False,
        )

        request = window._build_request()
        locks = request.get("locks")
        assert isinstance(locks, list)
        assert locks
        assert any(
            int(entry.get("row", -1)) == 0
            and int(entry.get("panel", -1)) == 1
            and str(entry.get("value")) == "90"
            for entry in locks
        )
    finally:
        window.close()
