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
def test_solve_mode_panel_deprecated_modes_disabled_and_labeled(qapp):
    from sst.ui.panels.solve_mode_panel import SolveModePanel

    panel = SolveModePanel()

    assert "(Deprecated)" in panel._single_best_radio.text()
    assert "(Deprecated)" in panel._timed_radio.text()
    assert "(Deprecated)" in panel._n_best_radio.text()
    assert not panel._single_best_radio.isEnabled()
    assert not panel._timed_radio.isEnabled()
    assert not panel._n_best_radio.isEnabled()

    # Default mode should be LIVE (Smart) streaming.
    assert panel.get_solve_config()["mode"] == "live_smart"
