"""
Main application entry point and QApplication setup.
"""
from __future__ import annotations

import logging
import sys
from importlib import metadata
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

from sst.ui.main_window import MainWindow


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


def _setup_translator(app: QApplication) -> QTranslator:
    """Set up Qt translation infrastructure."""
    translator = QTranslator(app)

    # Try to load translations from i18n folder
    i18n_path = Path(__file__).parent.parent.parent / "i18n"
    locale = QLocale.system().name()

    # Try application-specific translations first
    if i18n_path.exists():
        translator.load(f"sst_{locale}", str(i18n_path))

    # Also load Qt's built-in translations
    qt_translator = QTranslator(app)
    qt_translations_path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    qt_translator.load(f"qtbase_{locale}", qt_translations_path)
    app.installTranslator(qt_translator)

    app.installTranslator(translator)
    return translator


def run_app() -> int:
    """Run the application and return exit code."""
    _log_runtime_versions()
    app = QApplication(sys.argv)
    app.setApplicationName("SST Composite Optimizer")
    app.setOrganizationName("Turkish Aerospace Industries - TUSAŞ")
    app.setApplicationVersion("1.0.0")

    _setup_translator(app)

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(run_app())
