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
