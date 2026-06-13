from __future__ import annotations

import sys
from pathlib import Path
from typing import List

from PySide6.QtCore import QStandardPaths


def worker_launch_command() -> tuple[str, List[str]]:
    """Return the worker process command for source and frozen runtimes."""
    if bool(getattr(sys, "frozen", False)):
        return str(sys.executable), ["--sst-worker"]
    return str(sys.executable), ["-m", "sst.worker_main"]


def artifacts_base_dir(qstandard_paths=QStandardPaths) -> Path:
    """Return the UI run artifact root for source and frozen runtimes."""
    if bool(getattr(sys, "frozen", False)):
        app_data = qstandard_paths.writableLocation(
            qstandard_paths.StandardLocation.AppDataLocation
        )
        if app_data:
            return Path(app_data) / "ui_runs"
        return (
            Path.home()
            / "Library"
            / "Application Support"
            / "SST Composite Optimizer"
            / "ui_runs"
        )
    return Path("artifacts") / "ui_runs"


__all__ = ["artifacts_base_dir", "worker_launch_command"]
