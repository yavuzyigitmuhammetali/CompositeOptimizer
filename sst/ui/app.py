"""
Main application entry point and QApplication setup.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

from sst.ui.main_window import MainWindow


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
