from __future__ import annotations

import pytest


pytestmark = pytest.mark.smoke


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_ui_live_diversified_fields_visible_only_in_diversified(qapp):
    from sst.ui.panels.solve_mode_panel import SolveModePanel

    panel = SolveModePanel()

    # Default remains LIVE (standard).
    assert panel.get_solve_config()["mode"] == "live"
    assert panel._params_stack.currentIndex() == 4

    # Diversified mode exposes step/max fields (default 0).
    panel._live_diversified_radio.click()
    cfg = panel.get_solve_config()
    assert cfg["mode"] == "live_diversified"
    assert panel._params_stack.currentIndex() == 5
    assert cfg["auto_next_time_step_sec"] == 0
    assert cfg["auto_next_time_max_sec"] == 0
    assert cfg["auto_next_penalty_step"] == 0
    assert cfg["auto_next_penalty_max"] == 0

    # Switching back to standard LIVE keeps behavior unchanged (no step/max keys).
    panel._live_radio.click()
    cfg2 = panel.get_solve_config()
    assert cfg2["mode"] == "live"
    assert "auto_next_time_step_sec" not in cfg2
    assert "auto_next_time_max_sec" not in cfg2
    assert "auto_next_penalty_step" not in cfg2
    assert "auto_next_penalty_max" not in cfg2
