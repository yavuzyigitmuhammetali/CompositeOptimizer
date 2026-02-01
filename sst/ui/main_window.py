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
    QCheckBox,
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
from sst.ipc_validation import validate_run_event, validate_worker_message
from sst.run_controller import RunController
from sst.run_modes import RunMode


class _QtWorkerClient:
    def __init__(self, window: "MainWindow") -> None:
        self._window = window

    def start(self, *, job_id: str, request: Dict[str, Any]) -> None:
        # Defer to avoid starting/stopping QProcess from within readyRead handlers.
        QTimer.singleShot(
            0,
            lambda: self._window._start_worker_job(
                job_id=job_id, request=dict(request), controller_mode=True
            ),
        )

    def stop(self, *, job_id: str) -> None:
        self._window._request_stop(job_id=job_id)


class MainWindow(QMainWindow):
    """Main application window."""

    # Signals for worker communication
    worker_started = Signal()
    worker_finished = Signal(dict)
    worker_error = Signal(str)
    solution_received = Signal(dict)
    progress_received = Signal(dict)
    run_event_received = Signal(dict)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        worker_client: Optional[Any] = None,
    ) -> None:
        super().__init__(parent)

        self._worker_process: Optional[QProcess] = None
        self._current_job_id: Optional[str] = None
        self._solve_start_time: Optional[float] = None
        self._solutions: List[Dict[str, Any]] = []
        self._best_score: Optional[int] = None
        self._artifacts_dir: Optional[Path] = None
        self._pending_output: str = ""
        self._controller_mode_active: bool = False
        self._controller_run_mode: Optional[RunMode] = None
        self._controller_run_start_ms: Optional[int] = None
        self._controller_first_solution_ms: Optional[int] = None
        self._controller_seen_signatures: set[str] = set()
        self._controller_best_penalty: Optional[int] = None
        self._controller_solutions_total: int = 0
        self._pending_stop_job_id: Optional[str] = None
        self._last_controller_ui_refresh_s: float = 0.0
        self._controller_pending_restart: bool = False
        self._force_stop_target: Optional[tuple[str, int]] = None
        self._dev_mode_enabled: bool = False

        self.run_event_received.connect(self._on_run_event)
        worker = worker_client if worker_client is not None else _QtWorkerClient(self)
        self._run_controller = RunController(worker=worker, emit=self.run_event_received.emit)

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
        self._solve_mode_panel.stop_requested.connect(self._on_stop_clicked)
        self._solve_mode_panel.next_requested.connect(self._on_next_clicked)
        self._solve_mode_panel.autonext_set_requested.connect(self._on_autonext_set_requested)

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

        # Unique solutions count
        self._unique_label = QLabel(self.tr("Unique: 0"))
        self._unique_label.setStyleSheet("font-size: 12px; color: #666;")
        layout.addWidget(self._unique_label)

        layout.addSpacing(16)

        # Best score
        self._best_score_label = QLabel(self.tr("Best Score: --"))
        self._best_score_label.setStyleSheet("font-size: 12px; color: #666;")
        layout.addWidget(self._best_score_label)

        layout.addSpacing(16)

        # Live phase
        self._phase_label = QLabel(self.tr("Phase: --"))
        self._phase_label.setStyleSheet("font-size: 12px; color: #666;")
        layout.addWidget(self._phase_label)

        layout.addStretch()

        # Developer Mode toggle (top-right)
        self._dev_mode_checkbox = QCheckBox(self.tr("Developer Mode"))
        self._dev_mode_checkbox.setChecked(False)
        self._dev_mode_checkbox.toggled.connect(self._on_dev_mode_toggled)
        layout.addWidget(self._dev_mode_checkbox)

        # Stop button
        self._stop_button = QPushButton(self.tr("STOP"))
        self._stop_button.setStyleSheet(
            "QPushButton { background-color: #dc3545; color: white; font-weight: bold; "
            "padding: 6px 16px; border-radius: 4px; } "
            "QPushButton:hover { background-color: #c82333; } "
            "QPushButton:disabled { background-color: #6c757d; }"
        )
        self._stop_button.setEnabled(False)
        self._stop_button.setVisible(False)
        self._stop_button.clicked.connect(self._on_stop_clicked)
        layout.addWidget(self._stop_button)

        return header

    def _on_dev_mode_toggled(self, enabled: bool) -> None:
        self._dev_mode_enabled = bool(enabled)
        self._stop_button.setVisible(self._dev_mode_enabled)
        running = bool(getattr(self._solve_mode_panel, "_is_running", False))
        self._set_global_stop_enabled(running)
        self._log("Developer Mode enabled" if self._dev_mode_enabled else "Developer Mode disabled")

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

        self._live_tick_timer = QTimer(self)
        self._live_tick_timer.setInterval(200)
        self._live_tick_timer.timeout.connect(self._run_controller.tick)

        self._force_stop_timer = QTimer(self)
        self._force_stop_timer.setSingleShot(True)
        self._force_stop_timer.timeout.connect(self._on_force_stop_timeout)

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

    def _debug_log(self, message: str) -> None:
        if self._dev_mode_enabled:
            self._log(f"DEV: {message}")

    def _set_global_stop_enabled(self, enabled: bool) -> None:
        self._stop_button.setEnabled(bool(enabled) and self._dev_mode_enabled)

    def _on_run_event(self, event: Dict[str, Any]) -> None:
        ok, error = validate_run_event(event)
        if not ok:
            try:
                self._log(f"Invalid run event: {error}")
            except Exception:
                pass
            return

        event_type = str(event.get("type", ""))
        payload = event.get("payload", {})
        if not isinstance(payload, dict):
            payload = {}

        if event_type in {"TEST_RUN_STARTED", "LIVE_RUN_STARTED"}:
            was_pending_restart = bool(self._controller_pending_restart)
            self._controller_mode_active = True
            self._controller_pending_restart = False
            if event_type == "TEST_RUN_STARTED":
                self._controller_run_mode = RunMode.TEST
            else:
                mode_raw = payload.get("mode")
                if isinstance(mode_raw, str) and mode_raw:
                    try:
                        self._controller_run_mode = RunMode(mode_raw)
                    except Exception:
                        self._controller_run_mode = RunMode.LIVE
                else:
                    self._controller_run_mode = RunMode.LIVE
            self._controller_run_start_ms = int(payload.get("start_time_ms") or 0) or None
            self._controller_first_solution_ms = None
            self._controller_seen_signatures = set()
            self._controller_best_penalty = None
            self._controller_solutions_total = 0
            self._last_controller_ui_refresh_s = 0.0
            self._solve_start_time = time.monotonic()

            self._solutions_label.setText(self.tr("Solutions: 0"))
            self._unique_label.setText(self.tr("Unique: 0"))
            self._best_score_label.setText(self.tr("Best Score: --"))
            note = payload.get("note")
            if isinstance(note, str) and note:
                self._log(note)
            if self._controller_run_mode in (RunMode.LIVE, RunMode.LIVE_DIVERSIFIED):
                try:
                    if not was_pending_restart:
                        self._results_panel.reset_session()
                    self._results_panel.on_live_run_started(
                        run_id=int(payload.get("run_id") or 0),
                        seed=int(payload.get("seed") or 0),
                        mode=str(payload.get("mode") or "LIVE"),
                        next_count=payload.get("next_count") if payload.get("next_count") is not None else None,
                        ban_count=payload.get("ban_count") if payload.get("ban_count") is not None else None,
                        effective_auto_next_time_sec=payload.get("auto_next_time_sec"),
                        effective_auto_next_penalty=payload.get("auto_next_penalty"),
                        bans_applied=payload.get("bans_applied") if payload.get("bans_applied") is not None else None,
                    )
                except Exception:
                    pass
            else:
                try:
                    self._results_panel.clear_leaderboard()
                except Exception:
                    pass

            if self._controller_run_mode in (RunMode.LIVE, RunMode.LIVE_DIVERSIFIED):
                self._phase_label.setText(self.tr("Phase: FINDING_FIRST"))
                self._live_tick_timer.start()
                self._status_label.setText(self.tr("Status: LIVE"))
            else:
                self._phase_label.setText(self.tr("Phase: --"))
                self._live_tick_timer.stop()
                self._status_label.setText(self.tr("Status: TEST"))

            self._set_global_stop_enabled(True)
            self._solve_mode_panel.set_running(True)
            self._elapsed_timer.start()
            return

        if event_type == "LIVE_PHASE_CHANGED":
            phase = str(payload.get("phase", ""))
            if phase:
                self._phase_label.setText(self.tr(f"Phase: {phase}"))
            return

        if event_type == "LIVE_IDLE":
            status = payload.get("status")
            msg = "Status: LIVE (Idle)" if not status else f"Status: LIVE (Idle: {status})"
            self._status_label.setText(self.tr(msg))
            self._statusbar.showMessage(self.tr("Live: idle (waiting for Next/Stop)"))
            return

        if event_type in {"TEST_SOLUTION_FOUND", "LIVE_SOLUTION_FOUND"}:
            self._controller_solutions_total += 1

            signature = payload.get("signature")
            if isinstance(signature, str) and signature:
                self._controller_seen_signatures.add(signature)

            penalty = payload.get("soft_penalty_total")
            improved = False
            if penalty is not None:
                penalty_i = int(penalty)
                if self._controller_best_penalty is None or penalty_i < self._controller_best_penalty:
                    self._controller_best_penalty = penalty_i
                    improved = True

            timestamp_ms = payload.get("timestamp_ms")
            if self._controller_first_solution_ms is None and timestamp_ms is not None:
                self._controller_first_solution_ms = int(timestamp_ms)
                if self._controller_run_start_ms:
                    ttf_ms = self._controller_first_solution_ms - self._controller_run_start_ms
                    self._log(f"Time to first solution: {ttf_ms / 1000.0:.3f}s")

            leaderboard = payload.get("leaderboard")
            now_s = time.monotonic()
            should_refresh = bool(leaderboard is not None) or improved or (now_s - self._last_controller_ui_refresh_s) >= 0.05
            if should_refresh:
                self._last_controller_ui_refresh_s = now_s
                self._solutions_label.setText(
                    self.tr(f"Solutions: {self._controller_solutions_total}")
                )
                self._unique_label.setText(
                    self.tr(f"Unique: {len(self._controller_seen_signatures)}")
                )
                if self._controller_best_penalty is not None:
                    self._best_score_label.setText(
                        self.tr(f"Best Score: {self._controller_best_penalty}")
                    )
            if leaderboard is not None:
                try:
                    if self._controller_run_mode in (RunMode.LIVE, RunMode.LIVE_DIVERSIFIED):
                        self._results_panel.update_live_leaderboard(
                            run_id=int(payload.get("run_id") or 0),
                            entries=leaderboard,
                        )
                    else:
                        self._results_panel.update_leaderboard(leaderboard)
                except Exception:
                    pass
            return

        if event_type == "LIVE_NEXT_TRIGGERED":
            reason = payload.get("reason")
            seed_new = payload.get("seed_new")
            self._log(f"LIVE Next triggered: reason={reason}, seed_new={seed_new}")
            try:
                self._results_panel.archive_run(
                    run_id=int(payload.get("from_run_id") or 0),
                    seed=int(payload.get("seed_old") or 0),
                )
            except Exception:
                pass
            self._controller_pending_restart = True
            if seed_new is not None:
                try:
                    self._solve_mode_panel.set_seed(int(seed_new))
                except Exception:
                    pass
            return

        if event_type in {"TEST_RUN_STOPPED", "LIVE_RUN_STOPPED"}:
            if event_type == "LIVE_RUN_STOPPED" and self._controller_pending_restart:
                # This stop is part of an immediate Next->restart sequence; avoid UI flicker.
                return
            self._controller_pending_restart = False
            self._live_tick_timer.stop()
            self._set_idle_state()
            self._controller_mode_active = False
            return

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
        solve_cfg = request.get("solve", {}) if isinstance(request, dict) else {}
        mode = str((solve_cfg.get("mode") or "")).strip().lower()
        self._log(f"Starting solve with {len(request['panels'])} panels, {len(request['rules'])} rules")

        # Save request to artifacts dir
        if self._artifacts_dir:
            request_path = self._artifacts_dir / "request.json"
            with open(request_path, "w", encoding="utf-8") as f:
                json.dump(request, f, indent=2)
            self._log(f"Request saved to {request_path}")

        # Start worker process
        if mode == "test":
            self._controller_mode_active = True
            self._controller_pending_restart = False
            self._controller_run_mode = RunMode.TEST
            self._controller_run_start_ms = None
            self._controller_first_solution_ms = None
            self._controller_seen_signatures = set()
            self._controller_best_penalty = None
            self._run_controller.start_test(
                base_request=request,
                top_n=int(solve_cfg.get("top_n", 10)),
                seed=int(solve_cfg.get("random_seed", 1)),
            )
        elif mode == "live":
            self._controller_mode_active = True
            self._controller_pending_restart = False
            self._controller_run_mode = RunMode.LIVE
            self._controller_run_start_ms = None
            self._controller_first_solution_ms = None
            self._controller_seen_signatures = set()
            self._controller_best_penalty = None
            self._run_controller.start_live(
                base_request=request,
                top_n=int(solve_cfg.get("top_n", 10)),
                seed=int(solve_cfg.get("random_seed", 1)),
                auto_next_time_sec=int(solve_cfg.get("auto_next_time_sec", 0)),
                auto_next_penalty_threshold=int(solve_cfg.get("auto_next_penalty_threshold", 0)),
            )
        elif mode == "live_diversified":
            self._controller_mode_active = True
            self._controller_pending_restart = False
            self._controller_run_mode = RunMode.LIVE_DIVERSIFIED
            self._controller_run_start_ms = None
            self._controller_first_solution_ms = None
            self._controller_seen_signatures = set()
            self._controller_best_penalty = None
            self._run_controller.start_live_diversified(
                base_request=request,
                top_n=int(solve_cfg.get("top_n", 10)),
                seed=int(solve_cfg.get("random_seed", 1)),
                auto_next_time_base_sec=int(solve_cfg.get("auto_next_time_base_sec", solve_cfg.get("auto_next_time_sec", 0))),
                auto_next_time_step_sec=int(solve_cfg.get("auto_next_time_step_sec", 0)),
                auto_next_time_max_sec=int(solve_cfg.get("auto_next_time_max_sec", 0)),
                auto_next_penalty_base=int(solve_cfg.get("auto_next_penalty_base", solve_cfg.get("auto_next_penalty_threshold", 0))),
                auto_next_penalty_step=int(solve_cfg.get("auto_next_penalty_step", 0)),
                auto_next_penalty_max=int(solve_cfg.get("auto_next_penalty_max", 0)),
            )
        else:
            self._controller_run_mode = None
            self._controller_mode_active = False
            self._start_worker(request)

    def _start_worker(self, request: Dict[str, Any]) -> None:
        """Start the worker process (legacy modes)."""
        job_id = str(uuid.uuid4())[:8]
        self._start_worker_process(job_id=job_id, request=request, controller_mode=False)

    def _ensure_worker_process_running(self) -> bool:
        import sys

        if self._worker_process is not None and self._worker_process.state() == QProcess.ProcessState.Running:
            self._debug_log(f"Worker already running pid={int(self._worker_process.processId())}")
            return True

        # Clean up any previous process handle.
        self._worker_process = None

        self._debug_log("Starting worker process")
        self._worker_process = QProcess(self)
        self._worker_process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._worker_process.readyReadStandardOutput.connect(self._on_worker_stdout)
        self._worker_process.readyReadStandardError.connect(self._on_worker_stderr)
        self._worker_process.finished.connect(self._on_worker_process_finished)
        self._worker_process.start(sys.executable, ["-m", "sst.worker_main"])

        if not self._worker_process.waitForStarted(5000):
            self._log("Failed to start worker process")
            QMessageBox.critical(self, self.tr("Error"), self.tr("Failed to start worker process"))
            self._worker_process = None
            return False

        self._debug_log(f"Worker started pid={int(self._worker_process.processId())}")
        return True

    def _start_worker_job(self, *, job_id: str, request: Dict[str, Any], controller_mode: bool) -> None:
        """Start a new job in the existing worker process (preferred for streaming modes)."""
        if not self._ensure_worker_process_running():
            return

        self._cancel_force_stop()

        self._current_job_id = job_id
        self._pending_output = ""
        self._controller_mode_active = bool(controller_mode)

        if not controller_mode:
            self._solutions = []
            self._best_score = None

        solve_cfg = request.get("solve") if isinstance(request, dict) else {}
        mode = solve_cfg.get("mode") if isinstance(solve_cfg, dict) else None
        seed = solve_cfg.get("random_seed") if isinstance(solve_cfg, dict) else None
        self._debug_log(
            f"IPC -> JOB job_id={self._current_job_id} pid={int(self._worker_process.processId())} "
            f"mode={mode} seed={seed} controller_mode={controller_mode}"
        )
        job_message = {
            "type": "JOB",
            "job_id": self._current_job_id,
            "payload": request,
        }
        message_bytes = (json.dumps(job_message) + "\n").encode("utf-8")
        self._worker_process.write(message_bytes)

        if self._pending_stop_job_id == self._current_job_id:
            self._pending_stop_job_id = None
            self._request_stop(job_id=self._current_job_id)

        self._solve_start_time = time.monotonic()
        if not controller_mode:
            self.worker_started.emit()

    def _start_worker_process(self, *, job_id: str, request: Dict[str, Any], controller_mode: bool) -> None:
        """Start the worker process with an explicit job id."""
        import sys

        if self._worker_process is not None and self._worker_process.state() == QProcess.ProcessState.Running:
            self._debug_log(
                f"Shutting down existing worker pid={int(self._worker_process.processId())} before new process"
            )
            self._shutdown_worker_process()

        self._current_job_id = job_id
        self._pending_output = ""
        self._controller_mode_active = bool(controller_mode)

        if not controller_mode:
            self._solutions = []
            self._best_score = None

        # Create worker process
        self._worker_process = QProcess(self)
        self._worker_process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._worker_process.readyReadStandardOutput.connect(self._on_worker_stdout)
        self._worker_process.readyReadStandardError.connect(self._on_worker_stderr)
        self._worker_process.finished.connect(self._on_worker_process_finished)

        # Start the worker
        self._debug_log("Starting worker process (legacy)")
        self._worker_process.start(sys.executable, ["-m", "sst.worker_main"])

        if not self._worker_process.waitForStarted(5000):
            self._log("Failed to start worker process")
            QMessageBox.critical(self, self.tr("Error"), self.tr("Failed to start worker process"))
            self._worker_process = None
            return
        self._debug_log(f"Worker started pid={int(self._worker_process.processId())}")

        # Send job message
        solve_cfg = request.get("solve") if isinstance(request, dict) else {}
        mode = solve_cfg.get("mode") if isinstance(solve_cfg, dict) else None
        seed = solve_cfg.get("random_seed") if isinstance(solve_cfg, dict) else None
        self._debug_log(f"IPC -> JOB job_id={self._current_job_id} pid={int(self._worker_process.processId())} mode={mode} seed={seed}")
        job_message = {
            "type": "JOB",
            "job_id": self._current_job_id,
            "payload": request,
        }
        message_bytes = (json.dumps(job_message) + "\n").encode("utf-8")
        self._worker_process.write(message_bytes)

        if self._pending_stop_job_id == self._current_job_id:
            self._pending_stop_job_id = None
            self._request_stop(job_id=self._current_job_id)

        self._solve_start_time = time.monotonic()
        self.worker_started.emit()

    def _shutdown_worker_process(self) -> None:
        """Best-effort graceful shutdown of the worker process."""
        self._cancel_force_stop()
        if self._worker_process is None:
            return
        if self._worker_process.state() != QProcess.ProcessState.Running:
            self._worker_process = None
            return
        pid = int(self._worker_process.processId())
        self._debug_log(f"Shutting down worker process pid={pid}")
        try:
            self._worker_process.closeWriteChannel()
        except Exception:
            pass
        self._debug_log(f"terminate() -> pid={pid}")
        self._worker_process.terminate()
        if not self._worker_process.waitForFinished(500):
            self._debug_log(f"kill() -> pid={pid} (terminate timeout)")
            self._worker_process.kill()
            self._worker_process.waitForFinished(500)
        self._worker_process = None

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
                ok, error = validate_worker_message(message)
                if not ok:
                    self._log(f"Invalid worker message: {error}")
                    continue
                self._handle_worker_message(message)
            except json.JSONDecodeError:
                self._log(f"Invalid JSON from worker: {line}")

    def _handle_worker_message(self, message: Dict[str, Any]) -> None:
        """Handle a message from the worker."""
        msg_type = message.get("type")
        job_id = message.get("job_id")

        if job_id != self._current_job_id:
            return

        self._debug_log(f"IPC <- {msg_type} job_id={job_id}")

        if msg_type == "ACK":
            self._debug_log("ACK received")
            return

        if self._controller_mode_active:
            self._run_controller.on_worker_message(message)
            return

        if msg_type == "SOLUTION":
            self.solution_received.emit(message)
        elif msg_type == "PROGRESS":
            self.progress_received.emit(message)
        elif msg_type == "DONE":
            self.worker_finished.emit(message)
        elif msg_type == "ERROR":
            self.worker_error.emit(message.get("message", "Unknown error"))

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

        self._debug_log(f"Worker process finished exit_code={exit_code} exit_status={exit_status}")
        if exit_status == QProcess.ExitStatus.CrashExit:
            self._log(f"Worker process crashed (exit code: {exit_code})")
            self._set_idle_state()
        elif exit_code != 0:
            self._log(f"Worker process exited with code {exit_code}")

    @Slot()
    def _on_worker_started(self) -> None:
        """Handle worker started."""
        self._status_label.setText(self.tr("Status: Solving..."))
        self._set_global_stop_enabled(True)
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
        self._shutdown_worker_process()

        # Load final results from artifacts
        self._load_artifacts()

    @Slot(str)
    def _on_worker_error(self, error_message: str) -> None:
        """Handle worker error."""
        self._log(f"Error: {error_message}")
        self._set_idle_state()
        self._shutdown_worker_process()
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
            self._debug_log(f"Progress: {stage} - {msg}")

    def _set_idle_state(self) -> None:
        """Set UI to idle state."""
        self._elapsed_timer.stop()
        self._status_label.setText(self.tr("Status: Idle"))
        self._set_global_stop_enabled(False)
        self._solve_mode_panel.set_running(False)
        self._phase_label.setText(self.tr("Phase: --"))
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
        if self._controller_mode_active and self._run_controller.is_running():
            self._log("Stop requested (controller)")
            self._status_label.setText(self.tr("Status: Stopping..."))
            self._controller_pending_restart = False
            self._run_controller.stop()
            return
        if self._worker_process is None or self._current_job_id is None:
            return

        self._log("Stop requested")
        self._status_label.setText(self.tr("Status: Stopping..."))
        self._request_stop(job_id=self._current_job_id)

    def _request_stop(self, *, job_id: str) -> None:
        if self._worker_process is None or self._worker_process.state() != QProcess.ProcessState.Running:
            self._pending_stop_job_id = job_id
            return
        pid = int(self._worker_process.processId())
        self._debug_log(f"IPC -> STOP job_id={job_id} pid={pid}")
        stop_message = {"type": "STOP", "job_id": job_id}
        message_bytes = (json.dumps(stop_message) + "\n").encode("utf-8")
        self._worker_process.write(message_bytes)
        self._force_stop_target = (job_id, pid)
        self._force_stop_timer.start(2000)
        self._debug_log(f"Force-stop timer scheduled job_id={job_id} pid={pid} timeout_ms=2000")

    @Slot()
    def _on_next_clicked(self) -> None:
        if not self._controller_mode_active or self._run_controller.current_mode() not in (RunMode.LIVE, RunMode.LIVE_DIVERSIFIED):
            return
        if not self._run_controller.is_running():
            return
        self._log("Next requested")
        self._run_controller.next()

    @Slot(int, int)
    def _on_autonext_set_requested(self, auto_next_time_sec: int, auto_next_penalty_threshold: int) -> None:
        if not self._controller_mode_active or self._run_controller.current_mode() not in (RunMode.LIVE, RunMode.LIVE_DIVERSIFIED):
            return
        if not self._run_controller.is_running():
            return
        self._log(
            f"AutoNext updated: time={int(auto_next_time_sec)}s, penalty≤{int(auto_next_penalty_threshold)}"
        )
        if self._run_controller.current_mode() == RunMode.LIVE_DIVERSIFIED:
            cfg = self._solve_mode_panel.get_live_diversified_autonext_config()
            self._run_controller.update_live_diversified_autonext(
                auto_next_time_base_sec=int(cfg.get("auto_next_time_base_sec", auto_next_time_sec)),
                auto_next_time_step_sec=int(cfg.get("auto_next_time_step_sec", 0)),
                auto_next_time_max_sec=int(cfg.get("auto_next_time_max_sec", 0)),
                auto_next_penalty_base=int(cfg.get("auto_next_penalty_base", auto_next_penalty_threshold)),
                auto_next_penalty_step=int(cfg.get("auto_next_penalty_step", 0)),
                auto_next_penalty_max=int(cfg.get("auto_next_penalty_max", 0)),
            )
            try:
                self._results_panel.apply_live_diversified_autonext_settings(
                    auto_next_time_base_sec=int(cfg.get("auto_next_time_base_sec", auto_next_time_sec)),
                    auto_next_time_step_sec=int(cfg.get("auto_next_time_step_sec", 0)),
                    auto_next_time_max_sec=int(cfg.get("auto_next_time_max_sec", 0)),
                    auto_next_penalty_base=int(cfg.get("auto_next_penalty_base", auto_next_penalty_threshold)),
                    auto_next_penalty_step=int(cfg.get("auto_next_penalty_step", 0)),
                    auto_next_penalty_max=int(cfg.get("auto_next_penalty_max", 0)),
                )
            except Exception:
                pass
        else:
            self._run_controller.update_live_autonext(
                auto_next_time_sec=int(auto_next_time_sec),
                auto_next_penalty_threshold=int(auto_next_penalty_threshold),
            )

    def _cancel_force_stop(self) -> None:
        if self._force_stop_target is not None:
            self._debug_log(f"Force-stop timer cancelled target={self._force_stop_target}")
        self._force_stop_target = None
        if hasattr(self, "_force_stop_timer") and self._force_stop_timer.isActive():
            self._force_stop_timer.stop()

    def _on_force_stop_timeout(self) -> None:
        """Force stop the worker if still running for the same (job_id, pid)."""
        target = self._force_stop_target
        self._force_stop_target = None
        if target is None:
            return
        if self._worker_process is None or self._worker_process.state() != QProcess.ProcessState.Running:
            self._debug_log(f"Force-stop timer fired but worker not running target={target}")
            return
        job_id, pid = target
        if self._current_job_id != job_id:
            self._debug_log(
                f"Force-stop timer fired but job changed target_job={job_id} current_job={self._current_job_id}"
            )
            return
        if int(self._worker_process.processId()) != int(pid):
            self._debug_log(
                f"Force-stop timer fired but pid changed target_pid={pid} current_pid={int(self._worker_process.processId())}"
            )
            return

        self._log("Force stopping worker")
        self._debug_log(f"terminate() -> pid={pid} (force-stop)")
        self._worker_process.terminate()
        if not self._worker_process.waitForFinished(1000):
            self._debug_log(f"kill() -> pid={pid} (force-stop terminate timeout)")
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

            # Process-level fallback on exit.
            self._force_stop_target = (self._current_job_id or "", int(self._worker_process.processId()))
            self._on_force_stop_timeout()

        event.accept()
