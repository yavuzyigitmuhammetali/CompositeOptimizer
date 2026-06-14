"""
Main entry point for the SST Composite Optimizer Desktop UI.

Run with: python -m sst.ui_main

Turkish Aerospace Industries - TUSAŞ
"""

from __future__ import annotations

import importlib
import sys

_WORKER_MODE_ARG = "--sst-worker"
_IMPORT_SMOKE_ARG = "--sst-import-smoke"
_IMPORT_SMOKE_MODULES = (
    "sst.ui.app",
    "sst.ui.main_window",
    "sst.ui.panels.rule_panel",
    "sst.ui.rule_weight_limits",
    "sst.worker_main",
    "ortools.sat.python.cp_model",
)


def main() -> int:
    """Main entry point for the UI application."""
    if len(sys.argv) > 1 and sys.argv[1] == _WORKER_MODE_ARG:
        from sst.worker_main import main as run_worker

        return run_worker()

    if len(sys.argv) > 1 and sys.argv[1] == _IMPORT_SMOKE_ARG:
        return _run_import_smoke()

    from sst.ui.app import run_app

    return run_app()


def _run_import_smoke() -> int:
    try:
        for module_name in _IMPORT_SMOKE_MODULES:
            importlib.import_module(module_name)
    except Exception as exc:
        print(f"SST_IMPORT_SMOKE_FAILED: {exc}", file=sys.stderr)
        return 1
    print("SST_IMPORT_SMOKE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
