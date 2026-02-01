from __future__ import annotations

import gc
import os
import random

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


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
