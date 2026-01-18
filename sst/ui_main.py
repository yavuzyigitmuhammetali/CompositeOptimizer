"""
Main entry point for the SST Composite Optimizer Desktop UI.

Run with: python -m sst.ui_main

Turkish Aerospace Industries - TUSAŞ
"""
from __future__ import annotations

import sys


def main() -> int:
    """Main entry point for the UI application."""
    from sst.ui.app import run_app
    return run_app()


if __name__ == "__main__":
    sys.exit(main())
