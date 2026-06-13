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

    # Default remains LIVE (Smart).
    assert panel.get_solve_config()["mode"] == "live_smart"
    assert panel._params_stack.currentIndex() == 6

    # Diversified mode exposes step/max fields (default 0).
    panel._live_diversified_radio.click()
    cfg = panel.get_solve_config()
    assert cfg["mode"] == "live_diversified"
    assert panel._params_stack.currentIndex() == 5
    assert cfg["auto_next_time_step_sec"] == 0
    assert cfg["auto_next_time_max_sec"] == 0
    assert cfg["auto_next_penalty_step"] == 0
    assert cfg["auto_next_penalty_max"] == 0

    # Smart mode keeps no-improve/max-improve timers (Top-N is global from Settings).
    panel._live_smart_radio.click()
    cfg_smart = panel.get_solve_config()
    assert cfg_smart["mode"] == "live_smart"
    assert panel._params_stack.currentIndex() == 6
    assert cfg_smart["top_n"] == 20
    assert cfg_smart["auto_next_time_sec"] == 20
    assert cfg_smart["auto_next_time_max_sec"] == 100
    assert cfg_smart["auto_next_penalty_threshold"] == 0
    assert "auto_next_time_step_sec" not in cfg_smart
    assert "auto_next_penalty_step" not in cfg_smart
    assert "auto_next_penalty_max" not in cfg_smart

    # Switching back to standard LIVE keeps behavior unchanged (no step/max keys).
    panel._live_radio.click()
    cfg2 = panel.get_solve_config()
    assert cfg2["mode"] == "live"
    assert "auto_next_time_step_sec" not in cfg2
    assert "auto_next_time_max_sec" not in cfg2
    assert "auto_next_penalty_step" not in cfg2
    assert "auto_next_penalty_max" not in cfg2


def test_ui_live_smart_help_button_has_hover_hint_and_click_dialog(qapp, monkeypatch):
    from sst.ui.panels.solve_mode_panel import SolveModePanel

    opened_titles = []

    def _fake_exec(dialog):
        opened_titles.append(str(dialog.windowTitle()))
        return 0

    monkeypatch.setattr(
        "sst.ui.widgets.help_hint.ContextHelpDialog.exec", _fake_exec, raising=True
    )

    panel = SolveModePanel()
    help_button = panel._live_smart_help_button
    assert help_button.text() == "?"
    assert help_button.toolTip().strip()

    help_button.click()
    assert opened_titles
    assert opened_titles[-1].strip()
