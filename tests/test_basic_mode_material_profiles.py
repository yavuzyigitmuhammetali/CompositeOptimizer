from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class _FakeWorkerClient:
    def start(self, *, job_id: str, request: Dict[str, Any]) -> None:
        return None

    def stop(self, *, job_id: str) -> None:
        return None


def _dialog_responses(*values: tuple[str, bool]):
    responses = iter(values)

    def _fake(*_args, **_kwargs):
        try:
            return next(responses)
        except StopIteration:
            return ("", False)

    return _fake


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.mark.smoke
def test_basic_profile_roundtrip_preserves_materials(qapp, monkeypatch, tmp_path: Path):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow

    store_path = tmp_path / "left_ui_profiles.json"
    monkeypatch.setenv("SST_UI_PROFILE_STORE", str(store_path))
    monkeypatch.setattr(
        "PySide6.QtWidgets.QInputDialog.getText",
        _dialog_responses(("Input With Materials", True)),
    )

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(10)

    materials = {
        "units": {"modulus": "GPa", "length": "mm"},
        "cards": [
            {
                "id": "DEFAULT",
                "name": "Default UD",
                "E1": 135.0,
                "E2": 10.0,
                "G12": 5.0,
                "nu12": 0.3,
                "ply_thickness": 0.125,
            },
            {
                "id": "ALT",
                "name": "Alt UD",
                "E1": 150.0,
                "E2": 11.0,
                "G12": 6.0,
                "nu12": 0.28,
                "ply_thickness": 0.2,
            },
        ],
        "global_card_id": "DEFAULT",
        "panel_overrides": [{"panel_name": "P1", "card_id": "ALT"}],
        "ply_overrides": [{"panel_name": "P1", "ply_number": 1, "card_id": "DEFAULT"}],
    }

    window._basic_mode_panel.set_materials(materials)
    window._on_new_basic_profile()
    window._on_save_basic_profile()
    window.close()

    reloaded = MainWindow(worker_client=_FakeWorkerClient())
    reloaded.show()
    QTest.qWait(10)
    restored = reloaded._basic_mode_panel.get_materials()
    assert restored["global_card_id"] == "DEFAULT"
    assert restored["panel_overrides"][0]["card_id"] == "ALT"
    assert restored["ply_overrides"][0]["ply_number"] == 1
    reloaded.close()
