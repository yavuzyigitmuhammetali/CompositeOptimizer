"""
Main application entry point and QApplication setup.
"""

from __future__ import annotations

import logging
import sys
from importlib import metadata

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication

from sst.version import APP_NAME, APP_VERSION
from sst.ui.i18n import get_translation_manager
from sst.ui.main_window import MainWindow
from sst.ui.theme import DEFAULT_THEME, apply_theme_to_app, normalize_theme_id


def _startup_logger() -> logging.Logger:
    logger = logging.getLogger("sst.ui.startup")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        handler.setFormatter(formatter)
        handler.setLevel(logging.INFO)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def _package_version(package: str) -> str:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return "not installed"


def _log_runtime_versions() -> None:
    logger = _startup_logger()
    python_version = sys.version.replace("\n", " ")
    logger.info("Python version: %s", python_version)
    for package in ("PySide6", "ortools", "matplotlib"):
        logger.info("%s version: %s", package, _package_version(package))


def run_app() -> int:
    """Run the application and return exit code."""
    _log_runtime_versions()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs, True)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Turkish Aerospace Industries - TUSAŞ")
    app.setApplicationVersion(APP_VERSION)
    theme_value = QSettings().value("ui/theme", DEFAULT_THEME)
    theme_id = normalize_theme_id(str(theme_value or DEFAULT_THEME))
    apply_theme_to_app(app, theme_id)

    translation_manager = get_translation_manager(app)
    translation_manager.apply_startup_language()

    window = MainWindow(translation_manager=translation_manager)
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(run_app())
