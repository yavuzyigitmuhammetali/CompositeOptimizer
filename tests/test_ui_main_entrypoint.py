from __future__ import annotations

import sys
import types


def test_ui_main_dispatches_worker_mode(monkeypatch):
    import sst.ui_main as ui_main

    worker_module = types.ModuleType("sst.worker_main")
    worker_module.main = lambda: 13

    monkeypatch.setitem(sys.modules, "sst.worker_main", worker_module)
    monkeypatch.setattr(ui_main.sys, "argv", ["ui_main.py", "--sst-worker"])

    assert ui_main.main() == 13


def test_ui_main_dispatches_ui_mode(monkeypatch):
    import sst.ui_main as ui_main

    app_module = types.ModuleType("sst.ui.app")
    app_module.run_app = lambda: 17

    monkeypatch.setitem(sys.modules, "sst.ui.app", app_module)
    monkeypatch.setattr(ui_main.sys, "argv", ["ui_main.py"])

    assert ui_main.main() == 17


def test_ui_main_import_smoke_imports_packaged_modules(monkeypatch):
    import sst.ui_main as ui_main

    imported: list[str] = []

    def fake_import_module(name: str):
        imported.append(name)
        return types.ModuleType(name)

    monkeypatch.setattr(ui_main.importlib, "import_module", fake_import_module)
    monkeypatch.setattr(ui_main.sys, "argv", ["ui_main.py", "--sst-import-smoke"])

    assert ui_main.main() == 0
    assert "sst.ui.rule_weight_limits" in imported
    assert "ortools.sat.python.cp_model" in imported


def test_ui_main_import_smoke_reports_import_failure(monkeypatch):
    import sst.ui_main as ui_main

    def fake_import_module(name: str):
        if name == "sst.ui.rule_weight_limits":
            raise ModuleNotFoundError("No module named 'sst.ui.rule_weight_limits'")
        return types.ModuleType(name)

    monkeypatch.setattr(ui_main.importlib, "import_module", fake_import_module)
    monkeypatch.setattr(ui_main.sys, "argv", ["ui_main.py", "--sst-import-smoke"])

    assert ui_main.main() == 1


def test_rule_weight_max_normalizes_invalid_values():
    from sst.ui.rule_weight_limits import (
        DEFAULT_RULE_WEIGHT_MAX,
        normalize_rule_weight_max,
    )

    assert normalize_rule_weight_max("not-a-number") == DEFAULT_RULE_WEIGHT_MAX
