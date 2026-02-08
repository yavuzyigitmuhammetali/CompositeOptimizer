from __future__ import annotations

import pytest


pytestmark = pytest.mark.unit


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _rule_def(name: str):
    from sst.ui.panels.rule_panel import RULE_DEFINITIONS

    for entry in RULE_DEFINITIONS:
        if entry.get("name") == name:
            return entry
    raise AssertionError(f"Rule definition not found: {name}")


def test_lateral_bending_ui_angle_set_round_trip(qapp):
    from sst.ui.panels.rule_panel import RuleWidget

    widget = RuleWidget(_rule_def("LateralBending"))

    cfg = widget.get_config()
    assert cfg["mode"] == "SOFT"
    assert cfg["params"]["surface_angles"] == ["90"]

    widget.set_config(
        {
            "enabled": True,
            "mode": "SOFT",
            "weight": 7,
            "params": {"surface_angles": ["0", "90"]},
        }
    )
    cfg2 = widget.get_config()
    assert sorted(cfg2["params"]["surface_angles"]) == ["0", "90"]

