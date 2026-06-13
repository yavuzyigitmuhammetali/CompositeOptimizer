from __future__ import annotations

import json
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


def test_profile_repository_migrates_legacy_left_ui_store(tmp_path: Path):
    from sst.ui.profiles import (
        PROFILE_SCOPE_BASIC_INPUTS,
        PROFILE_SCOPE_RULE_SET,
        UiProfilesRepository,
    )

    store_path = tmp_path / "left_ui_profiles.json"
    legacy_raw = {
        "version": 1,
        "active_profile_name": "Legacy",
        "profiles": {
            "Legacy": {
                "name": "Legacy",
                "payload": {
                    "panels": [
                        {
                            "name": "P1",
                            "count0": 10,
                            "count90": 10,
                            "count45": 5,
                            "countm45": 5,
                        }
                    ],
                    "rules": [
                        {
                            "key": "Balance",
                            "enabled": True,
                            "mode": "SOFT",
                            "weight": 111,
                        }
                    ],
                    "drop_off": {
                        "enabled": True,
                        "strategy_id": "FAST",
                        "weight": 9,
                        "params": {},
                    },
                    "solve": {"mode": "test", "top_n": 3},
                },
                "created_at_ms": 1000,
                "updated_at_ms": 1200,
            }
        },
    }
    store_path.write_text(json.dumps(legacy_raw, ensure_ascii=False), encoding="utf-8")
    repository = UiProfilesRepository(path=store_path)
    store = repository.load()

    rule_scope = store.scope(PROFILE_SCOPE_RULE_SET)
    basic_scope = store.scope(PROFILE_SCOPE_BASIC_INPUTS)
    assert rule_scope.active_profile_name == "Legacy"
    assert basic_scope.active_profile_name == "Legacy"
    assert "Legacy" in rule_scope.profiles
    assert "Legacy" in basic_scope.profiles

    rule_payload = rule_scope.profiles["Legacy"].payload
    assert isinstance(rule_payload.get("rules"), list)
    assert int((rule_payload.get("drop_off") or {}).get("weight")) == 9
    basic_payload = basic_scope.profiles["Legacy"].payload
    assert isinstance(basic_payload.get("panels"), list)
    assert len(basic_payload["panels"]) == 1


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.mark.smoke
def test_split_profiles_new_save_reload_roundtrip(qapp, monkeypatch, tmp_path: Path):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow

    store_path = tmp_path / "left_ui_profiles.json"
    monkeypatch.setenv("SST_UI_PROFILE_STORE", str(store_path))
    monkeypatch.setattr(
        "PySide6.QtWidgets.QInputDialog.getText",
        _dialog_responses(("Rule Alpha", True), ("Input Alpha", True)),
    )

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(10)

    current_rules = window._rule_panel.get_rules_config()
    assert current_rules
    selected_rule = dict(current_rules[0])
    selected_rule["enabled"] = True
    if "weight" in selected_rule:
        selected_rule["weight"] = 321
    assert window._rule_panel.set_profile_config(
        rules=[selected_rule],
        drop_off={"enabled": True, "strategy_id": "FAST", "weight": 17, "params": {}},
        emit_changed=True,
    )

    window._on_new_rule_profile()
    assert window._active_rule_profile_name == "Rule Alpha"
    assert window._rule_profile_dirty is True
    window._on_save_rule_profile()
    assert window._rule_profile_dirty is False

    assert window._basic_mode_panel.set_panels(
        [
            {"name": "P1", "count0": 12, "count90": 12, "count45": 6, "countm45": 6},
            {"name": "P2", "count0": 8, "count90": 8, "count45": 4, "countm45": 4},
        ]
    )
    assert window._basic_mode_panel.set_explicit_paint_cells(
        [{"row": 0, "panel": 0, "value": "90"}],
        emit_changed=False,
    )
    window._on_new_basic_profile()
    assert window._active_basic_profile_name == "Input Alpha"
    assert window._basic_profile_dirty is True
    window._on_save_basic_profile()
    assert window._basic_profile_dirty is False

    assert store_path.exists()
    saved_raw = json.loads(store_path.read_text(encoding="utf-8"))
    scopes = saved_raw.get("scopes") or {}
    assert "Rule Alpha" in (((scopes.get("rule_set") or {}).get("profiles")) or {})
    assert "Input Alpha" in (((scopes.get("basic_inputs") or {}).get("profiles")) or {})
    basic_payload = (
        ((scopes.get("basic_inputs") or {}).get("profiles") or {}).get("Input Alpha")
        or {}
    ).get("payload") or {}
    paint_payload = basic_payload.get("paint") or {}
    assert paint_payload.get("version") == 1
    assert isinstance(paint_payload.get("explicit_cells"), list)
    assert paint_payload.get("explicit_cells")
    window.close()

    reloaded = MainWindow(worker_client=_FakeWorkerClient())
    reloaded.show()
    QTest.qWait(10)
    assert reloaded._active_rule_profile_name == "Rule Alpha"
    assert reloaded._active_basic_profile_name == "Input Alpha"
    assert len(reloaded._basic_mode_panel.get_panels()) == 2
    assert reloaded._basic_mode_panel.get_explicit_paint_cells()
    assert reloaded._basic_mode_panel.get_derived_locks()
    drop_cfg = reloaded._rule_panel.get_drop_off_config()
    assert int(drop_cfg["weight"]) == 17
    reloaded.close()


@pytest.mark.smoke
def test_split_profiles_dirty_tracking_is_independent(
    qapp, monkeypatch, tmp_path: Path
):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow

    store_path = tmp_path / "left_ui_profiles.json"
    monkeypatch.setenv("SST_UI_PROFILE_STORE", str(store_path))
    monkeypatch.setattr(
        "PySide6.QtWidgets.QInputDialog.getText",
        _dialog_responses(("Rule Beta", True), ("Input Beta", True)),
    )

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(10)

    window._on_new_rule_profile()
    window._on_save_rule_profile()
    window._on_new_basic_profile()
    window._on_save_basic_profile()

    current_rules = window._rule_panel.get_rules_config()
    assert current_rules
    selected_rule = dict(current_rules[0])
    selected_rule["enabled"] = True
    if "weight" in selected_rule:
        selected_rule["weight"] = 222
    assert window._rule_panel.set_profile_config(
        rules=[selected_rule],
        drop_off=window._rule_panel.get_drop_off_config(),
        emit_changed=True,
    )
    QTest.qWait(10)
    assert window._rule_profile_dirty is True
    assert window._basic_profile_dirty is False
    assert "Unsaved" in window._rule_profiles_status_label.text()
    assert "Saved" in window._basic_profiles_status_label.text()

    assert window._basic_mode_panel.set_panels(
        [{"name": "P1", "count0": 5, "count90": 5, "count45": 2, "countm45": 2}]
    )
    QTest.qWait(10)
    assert window._basic_profile_dirty is True
    assert "Unsaved" in window._basic_profiles_status_label.text()

    window._on_save_rule_profile()
    window._on_save_basic_profile()
    assert window._rule_profile_dirty is False
    assert window._basic_profile_dirty is False
    window.close()
