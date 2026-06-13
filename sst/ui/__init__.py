"""
SST Desktop UI Package
Turkish Aerospace Industries - TUSAŞ

Production-ready PySide6 Desktop UI for the Composite Optimizer.
"""

__all__ = ["main"]


def main():
    """Entry point for the UI application."""
    from sst.ui.app import run_app

    return run_app()
