from __future__ import annotations

import gc
import os
import random
from pathlib import Path

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _qt_import_error():
    try:
        from PySide6.QtWidgets import QApplication  # noqa: F401
    except Exception as exc:
        return exc
    return None


_QT_IMPORT_ERROR = _qt_import_error()


def _item_uses_qt(item: pytest.Item) -> bool:
    path = Path(str(getattr(item, "fspath", "")))
    if not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return False
    return "PySide6" in text


def pytest_collection_modifyitems(config, items):
    if _QT_IMPORT_ERROR is None:
        return
    reason = f"PySide6 unavailable ({_QT_IMPORT_ERROR})"
    skip_marker = pytest.mark.skip(reason=reason)
    for item in items:
        if _item_uses_qt(item):
            item.add_marker(skip_marker)


def pytest_runtest_setup(item):
    random.seed(0)
    try:
        import numpy as np
    except ImportError:
        return
    np.random.seed(0)


@pytest.fixture(autouse=True)
def _qt_widget_cleanup():
    """Prevent leaked Qt widgets from crashing the interpreter on teardown."""
    yield
    try:
        from PySide6.QtWidgets import QApplication
    except Exception:
        return

    app = QApplication.instance()
    if app is None:
        return

    # Close + delete any remaining top-level widgets (tests often show widgets).
    try:
        widgets = list(QApplication.topLevelWidgets())
    except Exception:
        widgets = []
    for widget in widgets:
        try:
            widget.close()
        except Exception:
            pass
        try:
            widget.deleteLater()
        except Exception:
            pass

    try:
        app.processEvents()
    except Exception:
        pass
    gc.collect()
    try:
        app.processEvents()
    except Exception:
        pass
