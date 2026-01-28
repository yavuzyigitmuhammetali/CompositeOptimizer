"""
Main window for the SST Composite Optimizer UI.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QProcess, QTimer, Signal, Slot, Qt
from PySide6.QtGui import QAction, QPixmap
from PySide6.QtWidgets import (
    QDockWidget,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from sst.ui.panels.rule_panel import RuleSetPanel
from sst.ui.panels.basic_mode_panel import BasicModePanel
from sst.ui.panels.solve_mode_panel import SolveModePanel
from sst.ui.panels.results_panel import ResultsPanel


class MainWindow(QMainWindow):
    """Main application window."""

    # Signals for worker communication
    worker_started = Signal()
    worker_finished = Signal(dict)
    worker_error = Signal(str)
    solution_received = Signal(dict)
    progress_received = Signal(dict)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._worker_process: Optional[QProcess] = None
        self._current_job_id: Optional[str] = None
        self._solve_start_time: Optional[float] = None
        self._solutions: List[Dict[str, Any]] = []
        self._best_score: Optional[int] = None
        self._artifacts_dir: Optional[Path] = None
        self._pending_output: str = ""

        self._setup_ui()
        self._setup_timers()
        self._connect_signals()

    def _setup_ui(self) -> None:
        """Set up the user interface."""
        self.setWindowTitle(self.tr("SST Composite Optimizer - Turkish Aerospace Industries - TUSAŞ"))
        self.setMinimumSize(1200, 800)

        # Create central widget with splitter
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Header bar
        self._header = self._create_header()
        main_layout.addWidget(self._header)

        # Main splitter (left controls, right results)
        self._main_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(self._main_splitter, 1)

        # Left panel (scrollable controls)
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_scroll.setMinimumWidth(350)
        left_scroll.setMaximumWidth(550)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.setSpacing(12)

        # Rule Set Panel
        self._rule_panel = RuleSetPanel()
        left_layout.addWidget(self._rule_panel)

        # Basic Mode Panel
        self._basic_mode_panel = BasicModePanel()
        left_layout.addWidget(self._basic_mode_panel)
        self._rule_panel.changed.connect(self._on_rules_changed)
        self._on_rules_changed()

        # Solve Mode Panel
        self._solve_mode_panel = SolveModePanel()
        left_layout.addWidget(self._solve_mode_panel)

        # Connect start button
        self._solve_mode_panel.start_requested.connect(self._on_start_solve)

        left_layout.addStretch()
        left_scroll.setWidget(left_widget)
        self._main_splitter.addWidget(left_scroll)

        # Right panel (results)
        self._results_panel = ResultsPanel()
        self._main_splitter.addWidget(self._results_panel)

        # Set splitter sizes (30% left, 70% right)
        self._main_splitter.setSizes([350, 850])

        # Log panel (dock widget at bottom)
        self._setup_log_panel()

        # Status bar
        self._setup_status_bar()

        # Menu bar
        self._setup_menu_bar()

    def _create_header(self) -> QFrame:
        """Create the header bar with status indicators."""
        header = QFrame()
        header.setFrameShape(QFrame.Shape.StyledPanel)
        header.setStyleSheet("QFrame { background-color: #f0f0f0; border-bottom: 1px solid #ccc; }")
        header.setFixedHeight(48)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(12, 4, 12, 4)

        # Title
        title = QLabel(self.tr("SST Composite Optimizer"))
        title.setStyleSheet("font-size: 14px; font-weight: bold; color: #333;")
        layout.addWidget(title)

        layout.addSpacing(24)

        # Status label
        self._status_label = QLabel(self.tr("Status: Idle"))
        self._status_label.setStyleSheet("font-size: 12px; color: #666;")
        layout.addWidget(self._status_label)

        layout.addSpacing(16)

        # Elapsed time
        self._elapsed_label = QLabel(self.tr("Elapsed: --"))
        self._elapsed_label.setStyleSheet("font-size: 12px; color: #666;")
        layout.addWidget(self._elapsed_label)

        layout.addSpacing(16)

        # Solutions count
        self._solutions_label = QLabel(self.tr("Solutions: 0"))
        self._solutions_label.setStyleSheet("font-size: 12px; color: #666;")
        layout.addWidget(self._solutions_label)

        layout.addSpacing(16)

        # Best score
        self._best_score_label = QLabel(self.tr("Best Score: --"))
        self._best_score_label.setStyleSheet("font-size: 12px; color: #666;")
        layout.addWidget(self._best_score_label)

        layout.addStretch()

        # Stop button
        self._stop_button = QPushButton(self.tr("STOP"))
        self._stop_button.setStyleSheet(
            "QPushButton { background-color: #dc3545; color: white; font-weight: bold; "
            "padding: 6px 16px; border-radius: 4px; } "
            "QPushButton:hover { background-color: #c82333; } "
            "QPushButton:disabled { background-color: #6c757d; }"
        )
        self._stop_button.setEnabled(False)
        self._stop_button.clicked.connect(self._on_stop_clicked)
        layout.addWidget(self._stop_button)

        return header

    def _setup_log_panel(self) -> None:
        """Set up the log panel as a dock widget."""
        self._log_dock = QDockWidget(self.tr("Log / Messages"), self)
        self._log_dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea)

        self._log_text = QPlainTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumBlockCount(1000)
        self._log_text.setStyleSheet("font-family: monospace; font-size: 11px;")
        self._log_text.setMinimumHeight(100)
        self._log_text.setMaximumHeight(250)

        self._log_dock.setWidget(self._log_text)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self._log_dock)

    def _setup_status_bar(self) -> None:
        """Set up the status bar."""
        self._statusbar = QStatusBar()
        self.setStatusBar(self._statusbar)
        self._statusbar.showMessage(self.tr("Ready"))

    def _setup_menu_bar(self) -> None:
        """Set up the menu bar."""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu(self.tr("&File"))

        export_action = QAction(self.tr("&Export Results..."), self)
        export_action.triggered.connect(self._on_export_results)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        exit_action = QAction(self.tr("E&xit"), self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Help menu
        help_menu = menubar.addMenu(self.tr("&Help"))

        about_action = QAction(self.tr("&About"), self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _setup_timers(self) -> None:
        """Set up timers for UI updates."""
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(100)
        self._elapsed_timer.timeout.connect(self._update_elapsed_time)

    def _connect_signals(self) -> None:
        """Connect internal signals."""
        self.worker_started.connect(self._on_worker_started)
        self.worker_finished.connect(self._on_worker_finished)
        self.worker_error.connect(self._on_worker_error)
        self.solution_received.connect(self._on_solution_received)
        self.progress_received.connect(self._on_progress_received)

    def _on_rules_changed(self) -> None:
        self._basic_mode_panel.set_rules_config(self._rule_panel.get_rules_config())

    def _log(self, message: str) -> None:
        """Add a message to the log panel."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.appendPlainText(f"[{timestamp}] {message}")

    def _build_request(self) -> Dict[str, Any]:
        """Build the solve request from UI state."""
        panels = self._basic_mode_panel.get_panels()
        rules = self._rule_panel.get_rules_config()
        drop_off = self._rule_panel.get_drop_off_config()
        solve = self._solve_mode_panel.get_solve_config()

        # Create artifacts config
        job_id = str(uuid.uuid4())[:8]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._artifacts_dir = Path("artifacts") / "ui_runs" / f"{timestamp}_{job_id}"
        self._artifacts_dir.mkdir(parents=True, exist_ok=True)

        return {
            "panels": panels,
            "rules": rules,
            "drop_off": drop_off,
            "solve": solve,
            "artifacts": {
                "render": True,
                "output_dir": str(self._artifacts_dir),
                "base_name": "solution",
                "include_all_solutions": True,
                "include_json": True,
                "symmetry_line": True,
            },
        }

    @Slot()
    def _on_start_solve(self) -> None:
        """Handle start solve request."""
        # Validate input
        validation = self._basic_mode_panel.validate()
        if not validation["valid"]:
            QMessageBox.warning(
                self,
                self.tr("Validation Error"),
                self.tr("Please fix the following issues:\n\n") + "\n".join(validation["errors"]),
            )
            return

        # Build request
        request = self._build_request()
        self._log(f"Starting solve with {len(request['panels'])} panels, {len(request['rules'])} rules")

        # Save request to artifacts dir
        if self._artifacts_dir:
            request_path = self._artifacts_dir / "request.json"
            with open(request_path, "w", encoding="utf-8") as f:
                json.dump(request, f, indent=2)
            self._log(f"Request saved to {request_path}")

        # Start worker process
        self._start_worker(request)

    def _start_worker(self, request: Dict[str, Any]) -> None:
        """Start the worker process."""
        import sys

        self._current_job_id = str(uuid.uuid4())[:8]
        self._solutions = []
        self._best_score = None
        self._pending_output = ""

        # Create worker process
        self._worker_process = QProcess(self)
        self._worker_process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._worker_process.readyReadStandardOutput.connect(self._on_worker_stdout)
        self._worker_process.readyReadStandardError.connect(self._on_worker_stderr)
        self._worker_process.finished.connect(self._on_worker_process_finished)

        # Start the worker
        self._worker_process.start(sys.executable, ["-m", "sst.worker_main"])

        if not self._worker_process.waitForStarted(5000):
            self._log("Failed to start worker process")
            QMessageBox.critical(self, self.tr("Error"), self.tr("Failed to start worker process"))
            return

        # Send job message
        job_message = {
            "type": "JOB",
            "job_id": self._current_job_id,
            "payload": request,
        }
        message_bytes = (json.dumps(job_message) + "\n").encode("utf-8")
        self._worker_process.write(message_bytes)

        self._solve_start_time = time.monotonic()
        self.worker_started.emit()

    @Slot()
    def _on_worker_stdout(self) -> None:
        """Handle stdout from worker process."""
        if self._worker_process is None:
            return

        data = self._worker_process.readAllStandardOutput().data().decode("utf-8")
        self._pending_output += data

        # Process complete lines
        while "\n" in self._pending_output:
            line, self._pending_output = self._pending_output.split("\n", 1)
            line = line.strip()
            if not line:
                continue

            try:
                message = json.loads(line)
                self._handle_worker_message(message)
            except json.JSONDecodeError:
                self._log(f"Invalid JSON from worker: {line}")

    def _handle_worker_message(self, message: Dict[str, Any]) -> None:
        """Handle a message from the worker."""
        msg_type = message.get("type")
        job_id = message.get("job_id")

        if job_id != self._current_job_id:
            return

        if msg_type == "SOLUTION":
            self.solution_received.emit(message)
        elif msg_type == "PROGRESS":
            self.progress_received.emit(message)
        elif msg_type == "DONE":
            self.worker_finished.emit(message)
        elif msg_type == "ERROR":
            self.worker_error.emit(message.get("message", "Unknown error"))
        elif msg_type == "ACK":
            self._log("Job acknowledged by worker")

    @Slot()
    def _on_worker_stderr(self) -> None:
        """Handle stderr from worker process."""
        if self._worker_process is None:
            return

        data = self._worker_process.readAllStandardError().data().decode("utf-8")
        for line in data.strip().split("\n"):
            if line.strip():
                self._log(f"Worker: {line}")

    @Slot(int, QProcess.ExitStatus)
    def _on_worker_process_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        """Handle worker process finished."""
        self._elapsed_timer.stop()
        self._worker_process = None

        if exit_status == QProcess.ExitStatus.CrashExit:
            self._log(f"Worker process crashed (exit code: {exit_code})")
            self._set_idle_state()
        elif exit_code != 0:
            self._log(f"Worker process exited with code {exit_code}")

    @Slot()
    def _on_worker_started(self) -> None:
        """Handle worker started."""
        self._status_label.setText(self.tr("Status: Solving..."))
        self._stop_button.setEnabled(True)
        self._solve_mode_panel.set_running(True)
        self._elapsed_timer.start()
        self._log("Solve started")

    @Slot(dict)
    def _on_worker_finished(self, message: Dict[str, Any]) -> None:
        """Handle worker finished."""
        payload = message.get("payload", {})
        status = payload.get("status", "UNKNOWN")
        solution_count = payload.get("solution_count", 0)

        self._log(f"Solve completed: status={status}, solutions={solution_count}")
        self._set_idle_state()

        # Load final results from artifacts
        self._load_artifacts()

    @Slot(str)
    def _on_worker_error(self, error_message: str) -> None:
        """Handle worker error."""
        self._log(f"Error: {error_message}")
        self._set_idle_state()
        QMessageBox.warning(self, self.tr("Solve Error"), error_message)

    @Slot(dict)
    def _on_solution_received(self, message: Dict[str, Any]) -> None:
        """Handle solution received."""
        payload = message.get("payload", {})
        summary = payload.get("summary", {})
        grid = payload.get("grid")

        if grid:
            self._solutions.append(payload)
            score = summary.get("objective_value")
            if score is not None:
                if self._best_score is None or score < self._best_score:
                    self._best_score = score
                    self._best_score_label.setText(self.tr(f"Best Score: {score}"))

            self._solutions_label.setText(self.tr(f"Solutions: {len(self._solutions)}"))
            self._log(f"Solution #{len(self._solutions)} received (score: {score})")

    @Slot(dict)
    def _on_progress_received(self, message: Dict[str, Any]) -> None:
        """Handle progress update."""
        stage = message.get("stage", "")
        msg = message.get("msg", "")
        if msg:
            self._log(f"Progress: {stage} - {msg}")

    def _set_idle_state(self) -> None:
        """Set UI to idle state."""
        self._elapsed_timer.stop()
        self._status_label.setText(self.tr("Status: Idle"))
        self._stop_button.setEnabled(False)
        self._solve_mode_panel.set_running(False)
        self._statusbar.showMessage(self.tr("Ready"))

    @Slot()
    def _update_elapsed_time(self) -> None:
        """Update elapsed time display."""
        if self._solve_start_time is not None:
            elapsed = time.monotonic() - self._solve_start_time
            minutes = int(elapsed // 60)
            seconds = elapsed % 60
            self._elapsed_label.setText(self.tr(f"Elapsed: {minutes:02d}:{seconds:05.2f}"))

    @Slot()
    def _on_stop_clicked(self) -> None:
        """Handle stop button click."""
        if self._worker_process is None or self._current_job_id is None:
            return

        self._log("Stop requested")
        self._status_label.setText(self.tr("Status: Stopping..."))

        # Send STOP message
        stop_message = {
            "type": "STOP",
            "job_id": self._current_job_id,
        }
        message_bytes = (json.dumps(stop_message) + "\n").encode("utf-8")
        self._worker_process.write(message_bytes)

        # Wait for graceful shutdown
        QTimer.singleShot(2000, self._force_stop_worker)

    def _force_stop_worker(self) -> None:
        """Force stop the worker if still running."""
        if self._worker_process is not None and self._worker_process.state() == QProcess.ProcessState.Running:
            self._log("Force stopping worker")
            self._worker_process.terminate()
            if not self._worker_process.waitForFinished(1000):
                self._worker_process.kill()

    def _load_artifacts(self) -> None:
        """Load artifacts from the run directory."""
        if self._artifacts_dir is None or not self._artifacts_dir.exists():
            return

        # Load summary JSON
        summary_path = self._artifacts_dir / "solution.json"
        if summary_path.exists():
            try:
                with open(summary_path, "r", encoding="utf-8") as f:
                    summary = json.load(f)
                self._results_panel.load_results(summary, self._artifacts_dir)
            except Exception as e:
                self._log(f"Error loading summary: {e}")

        # Look for solution images
        image_files = sorted(self._artifacts_dir.glob("solution*.png"))
        if image_files:
            self._results_panel.load_images(image_files)

    @Slot()
    def _on_export_results(self) -> None:
        """Export results to file."""
        if self._artifacts_dir and self._artifacts_dir.exists():
            import subprocess
            import sys

            if sys.platform == "darwin":
                subprocess.run(["open", str(self._artifacts_dir)])
            elif sys.platform == "win32":
                os.startfile(str(self._artifacts_dir))
            else:
                subprocess.run(["xdg-open", str(self._artifacts_dir)])

    @Slot()
    def _on_about(self) -> None:
        """Show about dialog."""
        QMessageBox.about(
            self,
            self.tr("About SST Composite Optimizer"),
            self.tr(
                "<h3>SST Composite Optimizer</h3>"
                "<p>Version 1.0.0</p>"
                "<p>A production-ready desktop application for composite laminate optimization.</p>"
                "<p><b>Turkish Aerospace Industries - TUSAŞ</b></p>"
                "<p>This software uses advanced constraint programming to find optimal "
                "stacking sequences for composite laminates while satisfying manufacturing "
                "and design rules.</p>"
            ),
        )

    def closeEvent(self, event) -> None:
        """Handle window close."""
        if self._worker_process is not None and self._worker_process.state() == QProcess.ProcessState.Running:
            reply = QMessageBox.question(
                self,
                self.tr("Confirm Exit"),
                self.tr("A solve is currently running. Are you sure you want to exit?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                event.ignore()
                return

            self._force_stop_worker()

        event.accept()
