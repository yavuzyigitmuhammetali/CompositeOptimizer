#!/usr/bin/env python3
"""
Entry Point for the Composite Optimizer GUI.
Launches the PySide6 Desktop Application.

Usage:
    python main_gui.py
"""
import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from ui.main_window import MainWindow


def main():
    """Initialize and run the Qt application."""
    # Enable High DPI scaling for modern displays
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    # Create application instance
    app = QApplication(sys.argv)

    # Set application metadata
    app.setApplicationName("Aerospace Composite Optimizer")
    app.setOrganizationName("CompositeEngineering")
    app.setApplicationVersion("1.0.0")

    # Apply modern dark theme (optional - can be customized)
    app.setStyle("Fusion")

    # Create and show main window
    window = MainWindow()
    window.show()

    # Start event loop
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
