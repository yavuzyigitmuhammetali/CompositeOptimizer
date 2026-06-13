"""
Main entry point for the SST Composite Optimizer Desktop UI.

Run with: python -m sst.ui_main

Turkish Aerospace Industries - TUSAŞ
"""

from __future__ import annotations

import sys

_WORKER_MODE_ARG = "--sst-worker"


def main() -> int:
    """Main entry point for the UI application."""
    if len(sys.argv) > 1 and sys.argv[1] == _WORKER_MODE_ARG:
        from sst.worker_main import main as run_worker

        return run_worker()

    from sst.ui.app import run_app

    return run_app()


if __name__ == "__main__":
    sys.exit(main())
