"""Cross-platform desktop helpers."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


def open_path_in_file_manager(path: Path) -> bool:
    """Open the given path in the OS file manager.

    Returns True on best-effort success, False otherwise.
    """
    target = Path(path)
    if not target.exists():
        return False

    # Prefer Qt-native opening in normal GUI sessions.
    if os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
        try:
            if QDesktopServices.openUrl(QUrl.fromLocalFile(str(target.resolve()))):
                return True
        except Exception:
            pass

    # Fallbacks for environments where desktop services are unavailable.
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", str(target)], check=False)
        elif sys.platform == "win32":
            startfile = getattr(os, "startfile", None)
            if startfile is None:
                return False
            startfile(str(target))
        else:
            subprocess.run(["xdg-open", str(target)], check=False)
        return True
    except Exception:
        return False


def open_url(url: str) -> bool:
    """Open an external URL in the user's default browser."""
    target = str(url or "").strip()
    if not target:
        return False

    if os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
        try:
            if QDesktopServices.openUrl(QUrl(target)):
                return True
        except Exception:
            pass

    try:
        if sys.platform == "darwin":
            subprocess.run(["open", target], check=False)
        elif sys.platform == "win32":
            startfile = getattr(os, "startfile", None)
            if startfile is None:
                return False
            startfile(target)
        else:
            subprocess.run(["xdg-open", target], check=False)
        return True
    except Exception:
        return False
