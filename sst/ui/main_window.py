"""
Main window for the SST Composite Optimizer UI.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QProcess, QSettings, QStandardPaths, QTimer, Signal, Slot, Qt
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDockWidget,
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from sst.version import ALL_VERSIONS_URL, APP_NAME, APP_VERSION, update_manifest_url
from sst.ui.panels.rule_panel import (
    ABSOLUTE_RULE_WEIGHT_MAX,
    DEFAULT_RULE_WEIGHT_MAX,
    RuleSetPanel,
    normalize_rule_weight_max,
)
from sst.ui.panels.basic_mode_panel import BasicModePanel
from sst.ui.panels.solve_mode_panel import SolveModePanel
from sst.ui.panels.results_panel import ResultsPanel
from sst.ui.dialogs.settings_dialog import SettingsDialog, SettingsDialogValues
from sst.ui.dialogs.test_pipeline_dialog import TestPipelineDialog
from sst.ui.test_pipeline.types import TestStepId
from sst.ui.adaptive import (
    AdaptiveMetrics,
    ViewportClass,
    horizontal_split_sizes,
    measure_viewport,
)
from sst.ui.i18n import (
    LANGUAGE_EN_US,
    LANGUAGE_OPTIONS,
    LANGUAGE_SYSTEM,
    LANGUAGE_TR_TR,
    TranslationManager,
    get_translation_manager,
)
from sst.ui.platform import open_path_in_file_manager, open_url
from sst.ui.profiles import (
    PROFILE_SCOPE_BASIC_INPUTS,
    PROFILE_SCOPE_RULE_SET,
    ProfileScopeStore,
    UiProfile,
    UiProfilesRepository,
    UiProfilesStore,
)
from sst.ui.runtime_paths import artifacts_base_dir, worker_launch_command
from sst.ui.theme import (
    DEFAULT_THEME,
    THEME_EMBER,
    THEME_GRAPHITE,
    THEME_LIGHT,
    THEME_NIGHT,
    THEME_OBSIDIAN,
    apply_theme_to_app,
    available_theme_ids,
    normalize_theme_id,
    polish_window_surface,
)
from sst.ui.update_checker import (
    UpdateCheckResult,
    UpdateInfo,
    check_for_update,
    current_update_platform,
    versions_page_url,
)
from sst.ui.widgets import MetricCard as _MetricCard
from sst.ui.widgets import WorkflowStepper
from sst.ui.worker_client import QtWorkerClient as _QtWorkerClient
from sst.ui.workflow import (
    DEFAULT_GLOBAL_TOP_N,
    SOLVE_LAST_CONFIG_SETTINGS_KEY,
    WORKFLOW_VARIANT_CLASSIC,
    WORKFLOW_VARIANT_STAGED,
    WorkflowStep,
)
from sst.ipc_validation import validate_run_event, validate_worker_message
from sst.leaderboard import signature_from_payload
from sst.run_controller import RunController
from sst.run_modes import RunMode


class MainWindow(QMainWindow):
    """Main application window."""

    # Signals for worker communication
    worker_started = Signal()
    worker_finished = Signal(dict)
    worker_error = Signal(str)
    solution_received = Signal(dict)
    progress_received = Signal(dict)
    run_event_received = Signal(dict)
    update_check_finished = Signal(object, bool)
    _FORCE_STOP_TIMEOUT_MS = 2000
    _FORCE_STOP_RESTART_TIMEOUT_MS = 8000

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        worker_client: Optional[Any] = None,
        translation_manager: Optional[TranslationManager] = None,
    ) -> None:
        super().__init__(parent)

        self._worker_process: Optional[QProcess] = None
        self._current_job_id: Optional[str] = None
        self._legacy_job_active: bool = False
        self._solve_start_time: Optional[float] = None
        self._session_start_time: Optional[float] = None
        self._solutions: List[Dict[str, Any]] = []
        self._best_score: Optional[int] = None
        self._artifacts_dir: Optional[Path] = None
        self._pending_output: str = ""
        self._controller_mode_active: bool = False
        self._controller_run_mode: Optional[RunMode] = None
        self._controller_current_run_id: Optional[int] = None
        self._controller_run_start_ms: Optional[int] = None
        self._controller_first_solution_ms: Optional[int] = None
        self._controller_seen_signatures: set[str] = set()
        self._session_seen_signatures: set[str] = set()
        self._controller_best_penalty: Optional[int] = None
        self._controller_solutions_total: int = 0
        self._pending_stop_job_id: Optional[str] = None
        self._last_controller_ui_refresh_s: float = 0.0
        self._controller_pending_restart: bool = False
        self._force_stop_target: Optional[tuple[str, int]] = None
        self._worker_shutdown_expected: bool = False
        self._user_stop_requested: bool = False
        self._dev_mode_enabled: bool = False
        self._status_value: str = "Idle"
        self._elapsed_value: str = "--"
        self._total_time_value: str = "--"
        self._solutions_value: int = 0
        self._unique_value: int = 0
        self._best_score_value: Optional[int] = None
        self._all_runs_best_score_value: Optional[int] = None
        self._all_runs_best_run_id: Optional[int] = None
        self._phase_value: str = "--"
        self._phase_value_raw: str = "--"
        self._ui_state: str = "idle"
        self._ui_state_mode: Optional[RunMode] = None
        self._ui_state_extra: Optional[str] = None
        self._ui_state_note: str = ""
        self._status_message_override: str = ""
        self._header_subtitle_allowed: bool = True
        self._footer_detail_allowed: bool = True
        self._adaptive_metrics: Optional[AdaptiveMetrics] = None
        self._last_viewport: Optional[ViewportClass] = None
        self._language_actions: Dict[str, QAction] = {}
        self._theme_actions: Dict[str, QAction] = {}
        self._profile_repository = UiProfilesRepository()
        self._ui_profiles_store = UiProfilesStore.empty()
        self._rule_profiles: Dict[str, UiProfile] = {}
        self._basic_input_profiles: Dict[str, UiProfile] = {}
        self._active_rule_profile_name: Optional[str] = None
        self._active_basic_profile_name: Optional[str] = None
        self._rule_profile_dirty: bool = False
        self._basic_profile_dirty: bool = False
        self._rule_profile_applying: bool = False
        self._basic_profile_applying: bool = False
        self._current_step: int = int(WorkflowStep.INPUTS)
        self._is_config_locked_for_run: bool = False
        self._settings = QSettings()
        dev_mode_value = (
            str(self._settings.value("ui/developer_mode", "false")).strip().lower()
        )
        self._dev_mode_enabled = dev_mode_value in {"1", "true", "yes", "on"}
        console_value = (
            str(self._settings.value("ui/console_visible", "true")).strip().lower()
        )
        self._console_visible_preference = console_value in {"1", "true", "yes", "on"}
        self._workflow_variant = self._detect_workflow_variant()
        theme_value = self._settings.value("ui/theme", DEFAULT_THEME)
        self._current_theme = normalize_theme_id(str(theme_value or DEFAULT_THEME))
        rule_weight_max_value = self._settings.value(
            "ui/rule_weight_max", DEFAULT_RULE_WEIGHT_MAX
        )
        self._rule_weight_max = normalize_rule_weight_max(rule_weight_max_value)
        top_n_value = self._settings.value("solve/top_n", DEFAULT_GLOBAL_TOP_N)
        self._global_top_n = self._normalize_top_n(top_n_value)
        self._workflow_stepper: Optional[WorkflowStepper] = None
        self._workflow_stack: Optional[QStackedWidget] = None
        self._test_lab_dialog: Optional[TestPipelineDialog] = None
        self._update_check_in_progress: bool = False

        app = QApplication.instance()
        self._translation_manager: Optional[TranslationManager] = translation_manager
        if self._translation_manager is None and isinstance(app, QApplication):
            self._translation_manager = get_translation_manager(app)

        self.run_event_received.connect(self._on_run_event)
        self.update_check_finished.connect(self._on_update_check_finished)
        worker = worker_client if worker_client is not None else _QtWorkerClient(self)
        self._run_controller = RunController(
            worker=worker, emit=self.run_event_received.emit
        )
        if self._translation_manager is not None:
            self._translation_manager.language_changed.connect(
                self._on_language_changed
            )

        self._setup_ui()
        self._setup_timers()
        self._connect_signals()
        self._load_ui_profiles()
        self._apply_adaptive_layout(force=True)
        self._schedule_startup_update_check()

    def _detect_workflow_variant(self) -> str:
        env_value = str(os.getenv("SST_UI_WORKFLOW_VARIANT", "") or "").strip().lower()
        if env_value in {WORKFLOW_VARIANT_STAGED, WORKFLOW_VARIANT_CLASSIC}:
            return env_value
        settings_value = (
            str(
                self._settings.value("ui/workflow_variant", WORKFLOW_VARIANT_STAGED)
                or WORKFLOW_VARIANT_STAGED
            )
            .strip()
            .lower()
        )
        if settings_value in {WORKFLOW_VARIANT_STAGED, WORKFLOW_VARIANT_CLASSIC}:
            return settings_value
        return WORKFLOW_VARIANT_STAGED

    def _is_staged_workflow(self) -> bool:
        return self._workflow_variant == WORKFLOW_VARIANT_STAGED

    @staticmethod
    def _normalize_workflow_step(step: int) -> WorkflowStep:
        try:
            value = int(step)
        except Exception:
            value = int(WorkflowStep.INPUTS)
        value = max(int(WorkflowStep.INPUTS), min(int(WorkflowStep.RESULTS), value))
        return WorkflowStep(value)

    @Slot(int)
    def _on_workflow_step_requested(self, step: int) -> None:
        self._go_to_step(step, source="stepper")

    def _go_to_step(self, step: int, *, source: str) -> None:
        del source  # Reserved for future telemetry.
        if not self._is_staged_workflow():
            self._current_step = int(self._normalize_workflow_step(step))
            return
        normalized = self._normalize_workflow_step(step)
        self._current_step = int(normalized)
        if self._workflow_stepper is not None:
            self._workflow_stepper.set_current_step(int(normalized))
        if self._workflow_stack is not None and normalized in (
            WorkflowStep.INPUTS,
            WorkflowStep.RULES,
            WorkflowStep.SOLVE,
        ):
            self._workflow_stack.setCurrentIndex(int(normalized) - 1)
        if normalized == WorkflowStep.RULES and hasattr(self, "_rule_panel"):
            refresh = getattr(self._rule_panel, "refresh_cards_layout", None)
            if callable(refresh):
                QTimer.singleShot(0, refresh)
                QTimer.singleShot(50, refresh)
        self._apply_step_layout()

    def _apply_step_layout(self) -> None:
        if not self._is_staged_workflow():
            return
        if self._main_splitter is None:
            return
        results_step = self._current_step == int(WorkflowStep.RESULTS)
        self._left_scroll.setVisible(not results_step)
        self._results_panel.setVisible(results_step)
        if self._current_step == int(WorkflowStep.RESULTS):
            self._left_scroll.setMinimumWidth(0)
        else:
            viewport = (
                self._adaptive_metrics.viewport
                if self._adaptive_metrics is not None
                else None
            )
            if viewport == ViewportClass.SMALL:
                self._left_scroll.setMinimumWidth(180)
            elif viewport == ViewportClass.MEDIUM:
                self._left_scroll.setMinimumWidth(220)
            else:
                self._left_scroll.setMinimumWidth(240)
        self._left_scroll.setMaximumWidth(16777215)
        total = max(2, int(self._main_splitter.width()) or int(self.width()) or 2)
        if results_step:
            left = 0
            right = max(1, total - left)
        else:
            right = 0
            left = max(1, total - right)
        self._main_splitter.setSizes([left, right])

    def _set_workflow_read_only_for_run(self, locked: bool) -> None:
        self._is_config_locked_for_run = bool(locked)
        if not self._is_staged_workflow():
            return
        if self._workflow_stepper is not None:
            self._workflow_stepper.set_step_read_only(
                int(WorkflowStep.INPUTS), self._is_config_locked_for_run
            )
            self._workflow_stepper.set_step_read_only(
                int(WorkflowStep.RULES), self._is_config_locked_for_run
            )
            self._workflow_stepper.set_step_read_only(
                int(WorkflowStep.SOLVE), self._is_config_locked_for_run
            )
            self._workflow_stepper.set_step_read_only(int(WorkflowStep.RESULTS), False)
        editable = not self._is_config_locked_for_run
        if hasattr(self, "_basic_profiles_frame"):
            self._basic_profiles_frame.setEnabled(editable)
        if hasattr(self, "_basic_mode_panel"):
            self._basic_mode_panel.setEnabled(editable)
        if hasattr(self, "_rule_profiles_frame"):
            self._rule_profiles_frame.setEnabled(editable)
        if hasattr(self, "_rule_panel"):
            self._rule_panel.setEnabled(editable)
        if hasattr(self, "_solve_mode_panel"):
            self._solve_mode_panel.set_config_editable(editable)

    def _configure_staged_workflow(
        self, *, main_layout: QVBoxLayout, left_layout: QVBoxLayout
    ) -> None:
        self._workflow_stepper = WorkflowStepper()
        self._workflow_stepper.step_requested.connect(self._on_workflow_step_requested)
        main_layout.insertWidget(1, self._workflow_stepper)
        self._left_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        while left_layout.count():
            item = left_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)

        self._workflow_stack = QStackedWidget()
        self._workflow_stack.setObjectName("workflowStack")

        inputs_content = QWidget()
        inputs_layout = QVBoxLayout(inputs_content)
        inputs_layout.setContentsMargins(0, 0, 0, 0)
        inputs_layout.setSpacing(10)
        inputs_layout.addWidget(self._basic_profiles_frame)
        inputs_layout.addWidget(self._basic_mode_panel)
        inputs_layout.addStretch()
        inputs_page = QScrollArea()
        inputs_page.setWidgetResizable(True)
        inputs_page.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inputs_page.setFrameShape(QFrame.Shape.NoFrame)
        inputs_page.setWidget(inputs_content)

        rules_content = QWidget()
        rules_layout = QVBoxLayout(rules_content)
        rules_layout.setContentsMargins(0, 0, 0, 0)
        rules_layout.setSpacing(10)
        rules_layout.addWidget(self._rule_profiles_frame)
        self._rule_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        rules_layout.addWidget(self._rule_panel, 1)
        rules_content.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        solve_content = QWidget()
        solve_layout = QVBoxLayout(solve_content)
        solve_layout.setContentsMargins(0, 0, 0, 0)
        solve_layout.setSpacing(10)
        solve_layout.addWidget(self._solve_mode_panel)
        solve_layout.addStretch()
        solve_page = QScrollArea()
        solve_page.setWidgetResizable(True)
        solve_page.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        solve_page.setFrameShape(QFrame.Shape.NoFrame)
        solve_page.setWidget(solve_content)

        self._workflow_stack.addWidget(inputs_page)
        self._workflow_stack.addWidget(rules_content)
        self._workflow_stack.addWidget(solve_page)
        left_layout.addWidget(self._workflow_stack)
        self._go_to_step(int(WorkflowStep.INPUTS), source="init")

    def _setup_ui(self) -> None:
        """Set up the user interface."""
        self.setWindowTitle(
            self.tr("SST Composite Optimizer - Turkish Aerospace Industries - TUSAŞ")
        )
        self.setMinimumSize(880, 620)

        # Create central widget with splitter
        central_widget = QWidget()
        central_widget.setObjectName("centralRoot")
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
        self._left_scroll = QScrollArea()
        self._left_scroll.setWidgetResizable(True)
        self._left_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._left_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._left_scroll.setMinimumWidth(280)
        self._left_scroll.setMaximumWidth(16777215)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.setSpacing(10)

        # Rule set profiles
        self._rule_profiles_frame = QFrame()
        self._rule_profiles_frame.setObjectName("ruleProfilesFrame")
        rule_profiles_layout = QHBoxLayout(self._rule_profiles_frame)
        rule_profiles_layout.setContentsMargins(0, 0, 0, 0)
        rule_profiles_layout.setSpacing(6)

        self._rule_profiles_label = QLabel(self.tr("Rule Profile:"))
        self._rule_profiles_label.setProperty("variant", "muted")
        rule_profiles_layout.addWidget(self._rule_profiles_label)

        self._rule_profiles_combo = QComboBox()
        self._rule_profiles_combo.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self._rule_profiles_combo.currentIndexChanged.connect(
            self._on_rule_profile_selected
        )
        rule_profiles_layout.addWidget(self._rule_profiles_combo, 1)

        self._rule_profiles_new_button = QPushButton(self.tr("New"))
        self._rule_profiles_new_button.setProperty("role", "info")
        self._rule_profiles_new_button.setProperty("compactAction", True)
        self._rule_profiles_new_button.clicked.connect(self._on_new_rule_profile)
        rule_profiles_layout.addWidget(self._rule_profiles_new_button)

        self._rule_profiles_save_button = QPushButton(self.tr("Save"))
        self._rule_profiles_save_button.setProperty("role", "primary")
        self._rule_profiles_save_button.setProperty("compactAction", True)
        self._rule_profiles_save_button.clicked.connect(self._on_save_rule_profile)
        rule_profiles_layout.addWidget(self._rule_profiles_save_button)

        self._rule_profiles_status_label = QLabel("")
        self._rule_profiles_status_label.setProperty("variant", "muted")
        rule_profiles_layout.addWidget(self._rule_profiles_status_label)

        # Rule Set Panel
        self._rule_panel = RuleSetPanel()
        self._rule_panel.set_rule_weight_max(self._rule_weight_max, emit_changed=False)
        left_layout.addWidget(self._rule_panel)
        rule_panel_layout = self._rule_panel.layout()
        if isinstance(rule_panel_layout, QVBoxLayout):
            rule_panel_layout.insertWidget(0, self._rule_profiles_frame)
        else:
            self._rule_profiles_frame.setParent(self._rule_panel)

        # Basic input profiles
        self._basic_profiles_frame = QFrame()
        self._basic_profiles_frame.setObjectName("basicProfilesFrame")
        basic_profiles_layout = QHBoxLayout(self._basic_profiles_frame)
        basic_profiles_layout.setContentsMargins(0, 0, 0, 0)
        basic_profiles_layout.setSpacing(6)

        self._basic_profiles_label = QLabel(self.tr("Input Profile:"))
        self._basic_profiles_label.setProperty("variant", "muted")
        basic_profiles_layout.addWidget(self._basic_profiles_label)

        self._basic_profiles_combo = QComboBox()
        self._basic_profiles_combo.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self._basic_profiles_combo.currentIndexChanged.connect(
            self._on_basic_profile_selected
        )
        basic_profiles_layout.addWidget(self._basic_profiles_combo, 1)

        self._basic_profiles_new_button = QPushButton(self.tr("New"))
        self._basic_profiles_new_button.setProperty("role", "info")
        self._basic_profiles_new_button.setProperty("compactAction", True)
        self._basic_profiles_new_button.clicked.connect(self._on_new_basic_profile)
        basic_profiles_layout.addWidget(self._basic_profiles_new_button)

        self._basic_profiles_save_button = QPushButton(self.tr("Save"))
        self._basic_profiles_save_button.setProperty("role", "primary")
        self._basic_profiles_save_button.setProperty("compactAction", True)
        self._basic_profiles_save_button.clicked.connect(self._on_save_basic_profile)
        basic_profiles_layout.addWidget(self._basic_profiles_save_button)

        self._basic_profiles_status_label = QLabel("")
        self._basic_profiles_status_label.setProperty("variant", "muted")
        basic_profiles_layout.addWidget(self._basic_profiles_status_label)

        # Basic Mode Panel
        self._basic_mode_panel = BasicModePanel()
        left_layout.addWidget(self._basic_mode_panel)
        basic_panel_layout = self._basic_mode_panel.layout()
        if isinstance(basic_panel_layout, QVBoxLayout):
            basic_panel_layout.insertWidget(0, self._basic_profiles_frame)
        else:
            self._basic_profiles_frame.setParent(self._basic_mode_panel)
        self._rule_panel.changed.connect(self._on_rules_changed)
        self._rule_panel.changed.connect(self._on_rule_profile_controls_changed)
        self._on_rules_changed()

        # Solve Mode Panel
        self._solve_mode_panel = SolveModePanel()
        self._solve_mode_panel.set_global_top_n(self._global_top_n)
        self._restore_solve_config_from_settings()
        left_layout.addWidget(self._solve_mode_panel)
        self._basic_mode_panel.panels_changed.connect(
            self._on_basic_profile_controls_changed
        )

        # Connect start button
        self._solve_mode_panel.start_requested.connect(self._on_start_solve)
        self._solve_mode_panel.stop_requested.connect(self._on_stop_clicked)
        self._solve_mode_panel.next_requested.connect(self._on_next_clicked)
        self._solve_mode_panel.autonext_set_requested.connect(
            self._on_autonext_set_requested
        )
        self._solve_mode_panel.config_changed.connect(
            self._on_solve_panel_config_changed
        )
        self._solve_mode_panel.set_action_controls_visible(False)
        self._rule_panel.test_lab_requested.connect(self._on_open_test_lab)

        left_layout.addStretch()
        self._left_scroll.setWidget(left_widget)
        self._main_splitter.addWidget(self._left_scroll)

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
        if self._is_staged_workflow():
            self._configure_staged_workflow(
                main_layout=main_layout, left_layout=left_layout
            )
        self._setup_tab_order()
        self._apply_theme(self._current_theme, persist=False)
        self._sync_header_solve_actions()
        self._set_workflow_read_only_for_run(False)
        self._set_ui_state("idle")

    def _create_header(self) -> QFrame:
        """Create the header bar with status indicators."""
        header = QFrame()
        header.setObjectName("headerBar")
        header.setProperty("surfaceState", self._ui_state)
        header.setFrameShape(QFrame.Shape.StyledPanel)
        header.setMinimumHeight(92)

        layout = QVBoxLayout(header)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(10)

        utility_group = QFrame()
        utility_group.setObjectName("headerUtilityGroup")
        utility_layout = QHBoxLayout(utility_group)
        utility_layout.setContentsMargins(0, 0, 0, 0)
        utility_layout.setSpacing(6)

        self._header_settings_button = QPushButton(self.tr("Settings"))
        self._header_settings_button.setProperty("role", "info")
        self._header_settings_button.clicked.connect(
            self._on_open_settings_action_triggered
        )
        utility_layout.addWidget(self._header_settings_button)

        self._header_info_button = QPushButton(self.tr("Info"))
        self._header_info_button.setObjectName("headerInfoButton")
        self._header_info_button.setToolTip(self.tr("Application information"))
        self._header_info_button.setAccessibleName(self.tr("Application information"))
        self._header_info_button.clicked.connect(self._on_application_info_requested)
        utility_layout.addWidget(self._header_info_button)

        top_row.addWidget(utility_group, 0, Qt.AlignmentFlag.AlignVCenter)

        title_block = QFrame()
        title_block.setObjectName("headerTitleBlock")
        title_layout = QVBoxLayout(title_block)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)

        self._title_label = QLabel(self.tr("SST Composite Optimizer"))
        self._title_label.setObjectName("headerTitleLabel")
        title_layout.addWidget(self._title_label)

        self._header_subtitle_label = QLabel()
        self._header_subtitle_label.setObjectName("headerSubtitleLabel")
        self._header_subtitle_label.setWordWrap(True)
        title_layout.addWidget(self._header_subtitle_label)
        top_row.addWidget(title_block, 1)

        self._header_summary_strip = QFrame()
        self._header_summary_strip.setObjectName("headerSummaryStrip")
        summary_layout = QHBoxLayout(self._header_summary_strip)
        summary_layout.setContentsMargins(0, 0, 0, 0)
        summary_layout.setSpacing(6)

        self._header_mode_pill = QLabel()
        self._header_mode_pill.setProperty("summaryPill", True)
        summary_layout.addWidget(self._header_mode_pill)

        self._header_best_pill = QLabel()
        self._header_best_pill.setProperty("summaryPill", True)
        summary_layout.addWidget(self._header_best_pill)

        self._header_phase_pill = QLabel()
        self._header_phase_pill.setProperty("summaryPill", True)
        summary_layout.addWidget(self._header_phase_pill)

        self._header_elapsed_pill = QLabel()
        self._header_elapsed_pill.setProperty("summaryPill", True)
        summary_layout.addWidget(self._header_elapsed_pill)

        top_row.addWidget(self._header_summary_strip, 0, Qt.AlignmentFlag.AlignVCenter)

        self._header_state_chip = QLabel()
        self._header_state_chip.setProperty("stateChip", True)
        self._header_state_chip.setProperty("surfaceState", self._ui_state)
        top_row.addWidget(self._header_state_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        action_group = QFrame()
        action_group.setObjectName("headerActionGroup")
        action_layout = QHBoxLayout(action_group)
        action_layout.setContentsMargins(8, 6, 8, 6)
        action_layout.setSpacing(8)

        self._header_start_button = QPushButton(self.tr("START"))
        self._header_start_button.setProperty("role", "primary")
        self._header_start_button.clicked.connect(self._on_header_start_clicked)
        action_layout.addWidget(self._header_start_button)

        self._header_stop_button = QPushButton(self.tr("Stop"))
        self._header_stop_button.setProperty("role", "danger")
        self._header_stop_button.clicked.connect(self._on_header_stop_clicked)
        action_layout.addWidget(self._header_stop_button)

        self._header_next_button = QPushButton(self.tr("Next"))
        self._header_next_button.setProperty("role", "info")
        self._header_next_button.clicked.connect(self._on_header_next_clicked)
        action_layout.addWidget(self._header_next_button)
        top_row.addWidget(action_group, 0, Qt.AlignmentFlag.AlignRight)

        # Developer Mode toggle (top-right)
        self._dev_mode_checkbox = QCheckBox(self.tr("Developer Mode"))
        self._dev_mode_checkbox.setChecked(self._dev_mode_enabled)
        self._dev_mode_checkbox.toggled.connect(self._on_dev_mode_toggled)
        self._dev_mode_checkbox.setVisible(False)
        top_row.addWidget(self._dev_mode_checkbox, 0, Qt.AlignmentFlag.AlignRight)

        metrics_row = QHBoxLayout()
        metrics_row.setContentsMargins(0, 0, 0, 0)
        metrics_row.setSpacing(8)

        self._status_card = _MetricCard(self.tr("Status"))
        metrics_row.addWidget(self._status_card)

        self._elapsed_card = _MetricCard(self.tr("Elapsed"))
        metrics_row.addWidget(self._elapsed_card)

        self._solutions_card = _MetricCard(self.tr("Solutions"))
        metrics_row.addWidget(self._solutions_card)

        self._unique_card = _MetricCard(self.tr("Unique"))
        metrics_row.addWidget(self._unique_card)

        self._best_score_card = _MetricCard(self.tr("Best Score"))
        metrics_row.addWidget(self._best_score_card)

        self._all_runs_card = _MetricCard(self.tr("All Runs"))
        metrics_row.addWidget(self._all_runs_card)

        self._phase_card = _MetricCard(self.tr("Phase"))
        metrics_row.addWidget(self._phase_card)

        layout.addLayout(top_row)
        layout.addLayout(metrics_row)

        self._refresh_metric_captions()
        self._set_status_value(self._status_value)
        self._set_elapsed_value(self._elapsed_value)
        self._set_solutions_value(self._solutions_value)
        self._set_unique_value(self._unique_value)
        self._set_best_score_value(self._best_score_value)
        self._set_phase_value(self._phase_value_raw)
        self._refresh_header_summary()
        self._refresh_surface_widgets()

        return header

    def _on_dev_mode_toggled(self, enabled: bool) -> None:
        self._dev_mode_enabled = bool(enabled)
        self._set_persistent_value("ui/developer_mode", bool(self._dev_mode_enabled))
        if hasattr(self, "_developer_mode_action"):
            self._developer_mode_action.blockSignals(True)
            self._developer_mode_action.setChecked(self._dev_mode_enabled)
            self._developer_mode_action.blockSignals(False)

    def _setup_log_panel(self) -> None:
        """Set up the log panel as a dock widget."""
        self._log_dock = QDockWidget(self.tr("Log / Messages"), self)
        self._log_dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea)

        self._log_text = QPlainTextEdit()
        self._log_text.setObjectName("logPanel")
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumBlockCount(1000)
        self._log_text.setMinimumHeight(100)
        self._log_text.setMaximumHeight(250)

        self._log_dock.setWidget(self._log_text)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self._log_dock)
        self._log_dock.setVisible(self._console_visible_preference)

    def _setup_status_bar(self) -> None:
        """Set up the status bar."""
        self._statusbar = QStatusBar()
        self._statusbar.setSizeGripEnabled(False)
        self.setStatusBar(self._statusbar)
        self._status_message_timer = QTimer(self)
        self._status_message_timer.setSingleShot(True)
        self._status_message_timer.timeout.connect(self._clear_status_message_override)

        self._status_surface = QFrame()
        self._status_surface.setObjectName("statusSurface")
        self._status_surface.setProperty("surfaceState", self._ui_state)

        layout = QHBoxLayout(self._status_surface)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(10)

        self._status_state_chip = QLabel()
        self._status_state_chip.setProperty("stateChip", True)
        self._status_state_chip.setProperty("surfaceState", self._ui_state)
        layout.addWidget(self._status_state_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        self._status_message_label = QLabel()
        self._status_message_label.setObjectName("statusMessageLabel")
        self._status_message_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        layout.addWidget(self._status_message_label, 1)

        self._status_progress = QProgressBar()
        self._status_progress.setObjectName("statusProgress")
        self._status_progress.setProperty("surfaceState", self._ui_state)
        self._status_progress.setTextVisible(False)
        self._status_progress.setFixedWidth(144)
        self._status_progress.setVisible(False)
        layout.addWidget(self._status_progress, 0, Qt.AlignmentFlag.AlignVCenter)

        self._status_detail_label = QLabel()
        self._status_detail_label.setObjectName("statusDetailLabel")
        self._status_detail_label.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred
        )
        layout.addWidget(self._status_detail_label, 0, Qt.AlignmentFlag.AlignVCenter)

        self._statusbar.addPermanentWidget(self._status_surface, 1)
        self._refresh_surface_widgets()

    def _setup_menu_bar(self) -> None:
        """Set up the menu bar."""
        menubar = self.menuBar()
        menubar.clear()

        # File menu
        self._file_menu = menubar.addMenu(self.tr("&File"))

        self._export_action = QAction(self.tr("&Export Results..."), self)
        self._export_action.triggered.connect(self._on_export_results)
        self._file_menu.addAction(self._export_action)

        self._file_menu.addSeparator()

        self._exit_action = QAction(self.tr("E&xit"), self)
        self._exit_action.setShortcut("Ctrl+Q")
        self._exit_action.triggered.connect(self.close)
        self._file_menu.addAction(self._exit_action)

        self._settings_menu = menubar.addMenu(self.tr("&Settings"))
        self._open_settings_action = QAction(self.tr("Open Settings..."), self)
        self._open_settings_action.triggered.connect(
            self._on_open_settings_action_triggered
        )
        self._settings_menu.addAction(self._open_settings_action)
        self._settings_menu.addSeparator()

        self._developer_mode_action = QAction(self.tr("Developer Mode"), self)
        self._developer_mode_action.setCheckable(True)
        self._developer_mode_action.setChecked(self._dev_mode_enabled)
        self._developer_mode_action.toggled.connect(
            self._on_developer_mode_action_toggled
        )
        self._settings_menu.addAction(self._developer_mode_action)

        self._console_visible_action = QAction(self.tr("Show Console"), self)
        self._console_visible_action.setCheckable(True)
        self._console_visible_action.setChecked(self._log_dock.isVisible())
        self._console_visible_action.toggled.connect(
            self._on_console_visibility_toggled
        )
        self._settings_menu.addAction(self._console_visible_action)
        self._log_dock.visibilityChanged.connect(self._on_log_dock_visibility_changed)

        self._rule_weight_max_action = QAction("", self)
        self._rule_weight_max_action.triggered.connect(
            self._on_rule_weight_max_action_triggered
        )
        self._settings_menu.addAction(self._rule_weight_max_action)
        self._refresh_rule_weight_max_menu_label()

        self._theme_menu = self._settings_menu.addMenu(self.tr("Theme"))
        self._theme_action_group = QActionGroup(self)
        self._theme_action_group.setExclusive(True)
        self._theme_actions = {}
        for theme_id in available_theme_ids():
            action = QAction(self._theme_label(theme_id), self)
            action.setCheckable(True)
            action.setData(theme_id)
            action.toggled.connect(self._on_theme_action_triggered)
            self._theme_action_group.addAction(action)
            self._theme_menu.addAction(action)
            self._theme_actions[theme_id] = action

        self._language_menu = menubar.addMenu(self.tr("&Language"))
        self._language_action_group = QActionGroup(self)
        self._language_action_group.setExclusive(True)
        self._language_actions = {}
        for option in LANGUAGE_OPTIONS:
            action = QAction(self._language_label(option.code), self)
            action.setCheckable(True)
            action.setData(option.code)
            action.triggered.connect(self._on_language_action_triggered)
            self._language_action_group.addAction(action)
            self._language_menu.addAction(action)
            self._language_actions[option.code] = action

        # Help menu
        self._help_menu = menubar.addMenu(self.tr("&Help"))

        self._check_updates_action = QAction(self.tr("Check for Updates..."), self)
        self._check_updates_action.triggered.connect(
            lambda: self._start_update_check(manual=True)
        )
        self._help_menu.addAction(self._check_updates_action)
        self._help_menu.addSeparator()

        self._about_action = QAction(self.tr("&About"), self)
        self._about_action.triggered.connect(self._on_about)
        self._help_menu.addAction(self._about_action)
        self._refresh_language_menu_checks()
        self._refresh_theme_menu_checks()

    def _setup_tab_order(self) -> None:
        if self._is_staged_workflow() and self._workflow_stepper is not None:
            self.setTabOrder(self._header_settings_button, self._header_info_button)
            self.setTabOrder(self._header_info_button, self._workflow_stepper)
            self.setTabOrder(self._workflow_stepper, self._basic_profiles_combo)
        self.setTabOrder(self._rule_profiles_combo, self._rule_profiles_new_button)
        self.setTabOrder(
            self._rule_profiles_new_button, self._rule_profiles_save_button
        )
        self.setTabOrder(self._rule_profiles_save_button, self._rule_panel)
        self.setTabOrder(self._rule_panel, self._basic_profiles_combo)
        self.setTabOrder(self._basic_profiles_combo, self._basic_profiles_new_button)
        self.setTabOrder(
            self._basic_profiles_new_button, self._basic_profiles_save_button
        )
        self.setTabOrder(self._basic_profiles_save_button, self._basic_mode_panel)
        self.setTabOrder(self._basic_mode_panel, self._solve_mode_panel)
        self.setTabOrder(self._solve_mode_panel, self._results_panel)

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

    @staticmethod
    def _clone_json_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            encoded = json.dumps(payload, ensure_ascii=False)
            decoded = json.loads(encoded)
            return decoded if isinstance(decoded, dict) else {}
        except Exception:
            return {}

    def _collect_rule_profile_payload(self) -> Dict[str, Any]:
        payload = {
            "rules": self._rule_panel.get_rules_config(),
            "drop_off": self._rule_panel.get_drop_off_config(),
        }
        return self._clone_json_payload(payload)

    def _apply_rule_profile_payload(self, payload: Dict[str, Any]) -> bool:
        if not isinstance(payload, dict):
            return False
        rules = payload.get("rules") if isinstance(payload.get("rules"), list) else []
        drop_off = (
            payload.get("drop_off") if isinstance(payload.get("drop_off"), dict) else {}
        )
        self._rule_profile_applying = True
        try:
            applied = self._rule_panel.set_profile_config(
                rules=rules,
                drop_off=drop_off,
                emit_changed=False,
            )
            if not applied:
                return False
            self._on_rules_changed()
        finally:
            self._rule_profile_applying = False
        return True

    def _collect_basic_profile_payload(self) -> Dict[str, Any]:
        payload = {
            "panels": self._basic_mode_panel.get_panels(),
            "materials": self._basic_mode_panel.get_materials(),
            "paint": {
                "version": 1,
                "explicit_cells": self._basic_mode_panel.get_explicit_paint_cells(),
            },
        }
        return self._clone_json_payload(payload)

    def _apply_basic_profile_payload(self, payload: Dict[str, Any]) -> bool:
        if not isinstance(payload, dict):
            return False
        panels = (
            payload.get("panels") if isinstance(payload.get("panels"), list) else []
        )
        materials = (
            payload.get("materials")
            if isinstance(payload.get("materials"), dict)
            else None
        )
        paint = payload.get("paint") if isinstance(payload.get("paint"), dict) else {}
        explicit_cells = (
            paint.get("explicit_cells")
            if isinstance(paint.get("explicit_cells"), list)
            else []
        )
        self._basic_profile_applying = True
        try:
            applied = self._basic_mode_panel.set_panels(
                panels,
                emit_changed=False,
            )
            if not applied:
                return False
            self._basic_mode_panel.set_materials(materials, emit_changed=False)
            if explicit_cells:
                applied_paint = self._basic_mode_panel.set_explicit_paint_cells(
                    explicit_cells,
                    emit_changed=False,
                )
                if not applied_paint:
                    return False
            else:
                self._basic_mode_panel.set_explicit_paint_cells([], emit_changed=False)
        finally:
            self._basic_profile_applying = False
        return True

    @staticmethod
    def _normalized_profile_name(name: str) -> str:
        return str(name or "").strip().lower()

    def _profile_name_exists(
        self, name: str, *, profiles: Dict[str, UiProfile]
    ) -> Optional[str]:
        target = self._normalized_profile_name(name)
        if not target:
            return None
        for existing in profiles.keys():
            if self._normalized_profile_name(existing) == target:
                return existing
        return None

    def _refresh_profile_combo(
        self,
        combo: QComboBox,
        *,
        profiles: Dict[str, UiProfile],
        active_profile_name: Optional[str],
    ) -> None:
        combo.blockSignals(True)
        try:
            combo.clear()
            combo.addItem(self.tr("Select profile..."), None)
            for name in sorted(profiles.keys(), key=lambda item: item.lower()):
                combo.addItem(name, name)
            if active_profile_name:
                idx = combo.findData(active_profile_name)
                combo.setCurrentIndex(idx if idx >= 0 else 0)
            else:
                combo.setCurrentIndex(0)
        finally:
            combo.blockSignals(False)

    def _refresh_rule_profile_combo(self) -> None:
        self._refresh_profile_combo(
            self._rule_profiles_combo,
            profiles=self._rule_profiles,
            active_profile_name=self._active_rule_profile_name,
        )

    def _refresh_basic_profile_combo(self) -> None:
        self._refresh_profile_combo(
            self._basic_profiles_combo,
            profiles=self._basic_input_profiles,
            active_profile_name=self._active_basic_profile_name,
        )

    def _set_rule_profile_dirty(self, dirty: bool) -> None:
        self._rule_profile_dirty = bool(dirty)
        has_active = bool(self._active_rule_profile_name)
        self._rule_profiles_save_button.setEnabled(has_active)
        self._update_rule_profile_status_text()

    def _set_basic_profile_dirty(self, dirty: bool) -> None:
        self._basic_profile_dirty = bool(dirty)
        has_active = bool(self._active_basic_profile_name)
        self._basic_profiles_save_button.setEnabled(has_active)
        self._update_basic_profile_status_text()

    def _update_rule_profile_status_text(self) -> None:
        if not self._active_rule_profile_name:
            self._rule_profiles_status_label.setText(self.tr("No profile selected"))
            return
        if self._rule_profile_dirty:
            self._rule_profiles_status_label.setText(self.tr("Unsaved changes"))
            return
        self._rule_profiles_status_label.setText(self.tr("Saved"))

    def _update_basic_profile_status_text(self) -> None:
        if not self._active_basic_profile_name:
            self._basic_profiles_status_label.setText(self.tr("No profile selected"))
            return
        if self._basic_profile_dirty:
            self._basic_profiles_status_label.setText(self.tr("Unsaved changes"))
            return
        self._basic_profiles_status_label.setText(self.tr("Saved"))

    def _persist_ui_profile_store(self) -> bool:
        try:
            store = UiProfilesStore(
                scopes={
                    PROFILE_SCOPE_RULE_SET: ProfileScopeStore(
                        profiles=dict(self._rule_profiles),
                        active_profile_name=self._active_rule_profile_name,
                    ),
                    PROFILE_SCOPE_BASIC_INPUTS: ProfileScopeStore(
                        profiles=dict(self._basic_input_profiles),
                        active_profile_name=self._active_basic_profile_name,
                    ),
                }
            )
            self._profile_repository.save(store)
            self._ui_profiles_store = store
            return True
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr("Profile Save Error"),
                self.tr("Failed to persist profiles: {error}").format(error=exc),
            )
            return False

    def _save_active_rule_profile(self, *, show_feedback: bool) -> bool:
        profile_name = self._active_rule_profile_name
        if not profile_name:
            QMessageBox.warning(
                self,
                self.tr("Save Rule Profile"),
                self.tr("Select or create a profile first."),
            )
            return False
        payload = self._collect_rule_profile_payload()
        now_ms = int(time.time() * 1000)
        existing = self._rule_profiles.get(profile_name)
        created_at_ms = existing.created_at_ms if existing is not None else now_ms
        self._rule_profiles[profile_name] = UiProfile(
            name=profile_name,
            payload=payload,
            created_at_ms=created_at_ms,
            updated_at_ms=now_ms,
        )
        if not self._persist_ui_profile_store():
            return False
        self._set_rule_profile_dirty(False)
        if show_feedback:
            self._show_status_message(self.tr("Rule profile saved"), 2500)
        return True

    def _save_active_basic_profile(self, *, show_feedback: bool) -> bool:
        profile_name = self._active_basic_profile_name
        if not profile_name:
            QMessageBox.warning(
                self,
                self.tr("Save Input Profile"),
                self.tr("Select or create a profile first."),
            )
            return False
        payload = self._collect_basic_profile_payload()
        now_ms = int(time.time() * 1000)
        existing = self._basic_input_profiles.get(profile_name)
        created_at_ms = existing.created_at_ms if existing is not None else now_ms
        self._basic_input_profiles[profile_name] = UiProfile(
            name=profile_name,
            payload=payload,
            created_at_ms=created_at_ms,
            updated_at_ms=now_ms,
        )
        if not self._persist_ui_profile_store():
            return False
        self._set_basic_profile_dirty(False)
        if show_feedback:
            self._show_status_message(self.tr("Input profile saved"), 2500)
        return True

    def _confirm_unsaved_rule_profile_changes(self) -> bool:
        if not self._rule_profile_dirty or not self._active_rule_profile_name:
            return True
        choice = QMessageBox.question(
            self,
            self.tr("Unsaved Rule Profile Changes"),
            self.tr("Save changes to rule profile '{name}' before switching?").format(
                name=self._active_rule_profile_name
            ),
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if choice == QMessageBox.StandardButton.Save:
            return self._save_active_rule_profile(show_feedback=False)
        if choice == QMessageBox.StandardButton.Discard:
            return True
        return False

    def _confirm_unsaved_basic_profile_changes(self) -> bool:
        if not self._basic_profile_dirty or not self._active_basic_profile_name:
            return True
        choice = QMessageBox.question(
            self,
            self.tr("Unsaved Input Profile Changes"),
            self.tr("Save changes to input profile '{name}' before switching?").format(
                name=self._active_basic_profile_name
            ),
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if choice == QMessageBox.StandardButton.Save:
            return self._save_active_basic_profile(show_feedback=False)
        if choice == QMessageBox.StandardButton.Discard:
            return True
        return False

    def _load_ui_profiles(self) -> None:
        store = self._profile_repository.load()
        self._ui_profiles_store = store
        rule_scope = store.scope(PROFILE_SCOPE_RULE_SET)
        basic_scope = store.scope(PROFILE_SCOPE_BASIC_INPUTS)
        self._rule_profiles = dict(rule_scope.profiles)
        self._basic_input_profiles = dict(basic_scope.profiles)

        self._active_rule_profile_name = None
        self._active_basic_profile_name = None
        self._set_rule_profile_dirty(False)
        self._set_basic_profile_dirty(False)
        self._refresh_rule_profile_combo()
        self._refresh_basic_profile_combo()

        rule_target = rule_scope.active_profile_name
        if rule_target is None and self._rule_profiles:
            rule_target = sorted(
                self._rule_profiles.keys(), key=lambda item: item.lower()
            )[0]
        if rule_target:
            self._load_rule_profile(rule_target, persist=False)

        basic_target = basic_scope.active_profile_name
        if basic_target is None and self._basic_input_profiles:
            basic_target = sorted(
                self._basic_input_profiles.keys(), key=lambda item: item.lower()
            )[0]
        if basic_target:
            self._load_basic_profile(basic_target, persist=False)

    def _load_rule_profile(self, profile_name: str, *, persist: bool) -> bool:
        profile = self._rule_profiles.get(profile_name)
        if profile is None:
            return False
        if not self._apply_rule_profile_payload(profile.payload):
            return False
        self._active_rule_profile_name = profile_name
        self._refresh_rule_profile_combo()
        if persist and not self._persist_ui_profile_store():
            return False
        self._set_rule_profile_dirty(False)
        return True

    def _load_basic_profile(self, profile_name: str, *, persist: bool) -> bool:
        profile = self._basic_input_profiles.get(profile_name)
        if profile is None:
            return False
        if not self._apply_basic_profile_payload(profile.payload):
            return False
        self._active_basic_profile_name = profile_name
        self._refresh_basic_profile_combo()
        if persist and not self._persist_ui_profile_store():
            return False
        self._set_basic_profile_dirty(False)
        return True

    def _on_new_rule_profile(self) -> None:
        if not self._confirm_unsaved_rule_profile_changes():
            return

        name, ok = QInputDialog.getText(
            self,
            self.tr("New Rule Profile"),
            self.tr("Rule profile name:"),
            text=self.tr("New Rule Profile"),
        )
        if not ok:
            return
        profile_name = str(name or "").strip()
        if not profile_name:
            QMessageBox.warning(
                self,
                self.tr("New Rule Profile"),
                self.tr("Profile name cannot be empty."),
            )
            return
        existing = self._profile_name_exists(profile_name, profiles=self._rule_profiles)
        if existing is not None:
            QMessageBox.information(
                self,
                self.tr("New Rule Profile"),
                self.tr("A profile named '{name}' already exists.").format(
                    name=existing
                ),
            )
            self._active_rule_profile_name = existing
            self._refresh_rule_profile_combo()
            self._set_rule_profile_dirty(False)
            return

        now_ms = int(time.time() * 1000)
        self._rule_profiles[profile_name] = UiProfile(
            name=profile_name,
            payload=self._collect_rule_profile_payload(),
            created_at_ms=now_ms,
            updated_at_ms=now_ms,
        )
        self._active_rule_profile_name = profile_name
        self._refresh_rule_profile_combo()
        self._set_rule_profile_dirty(True)
        self._show_status_message(
            self.tr(
                "Rule profile '{name}' created. Adjust settings and click Save."
            ).format(name=profile_name),
            3500,
        )

    def _on_new_basic_profile(self) -> None:
        if not self._confirm_unsaved_basic_profile_changes():
            return

        name, ok = QInputDialog.getText(
            self,
            self.tr("New Input Profile"),
            self.tr("Input profile name:"),
            text=self.tr("New Input Profile"),
        )
        if not ok:
            return
        profile_name = str(name or "").strip()
        if not profile_name:
            QMessageBox.warning(
                self,
                self.tr("New Input Profile"),
                self.tr("Profile name cannot be empty."),
            )
            return
        existing = self._profile_name_exists(
            profile_name, profiles=self._basic_input_profiles
        )
        if existing is not None:
            QMessageBox.information(
                self,
                self.tr("New Input Profile"),
                self.tr("A profile named '{name}' already exists.").format(
                    name=existing
                ),
            )
            self._active_basic_profile_name = existing
            self._refresh_basic_profile_combo()
            self._set_basic_profile_dirty(False)
            return

        now_ms = int(time.time() * 1000)
        self._basic_input_profiles[profile_name] = UiProfile(
            name=profile_name,
            payload=self._collect_basic_profile_payload(),
            created_at_ms=now_ms,
            updated_at_ms=now_ms,
        )
        self._active_basic_profile_name = profile_name
        self._refresh_basic_profile_combo()
        self._set_basic_profile_dirty(True)
        self._show_status_message(
            self.tr(
                "Input profile '{name}' created. Adjust settings and click Save."
            ).format(name=profile_name),
            3500,
        )

    def _on_save_rule_profile(self) -> None:
        self._save_active_rule_profile(show_feedback=True)

    def _on_save_basic_profile(self) -> None:
        self._save_active_basic_profile(show_feedback=True)

    def _on_rule_profile_selected(self, _index: int) -> None:
        if self._rule_profile_applying:
            return

        selected = self._rule_profiles_combo.currentData()
        selected_name = str(selected).strip() if isinstance(selected, str) else None
        current_name = self._active_rule_profile_name

        if selected_name == current_name:
            return

        if not self._confirm_unsaved_rule_profile_changes():
            self._refresh_rule_profile_combo()
            return

        if not selected_name:
            self._active_rule_profile_name = None
            if self._persist_ui_profile_store():
                self._set_rule_profile_dirty(False)
            return

        if not self._load_rule_profile(selected_name, persist=True):
            QMessageBox.warning(
                self,
                self.tr("Rule Profile Load Error"),
                self.tr("Failed to apply profile '{name}'.").format(name=selected_name),
            )
            self._refresh_rule_profile_combo()
            return

    def _on_basic_profile_selected(self, _index: int) -> None:
        if self._basic_profile_applying:
            return

        selected = self._basic_profiles_combo.currentData()
        selected_name = str(selected).strip() if isinstance(selected, str) else None
        current_name = self._active_basic_profile_name

        if selected_name == current_name:
            return

        if not self._confirm_unsaved_basic_profile_changes():
            self._refresh_basic_profile_combo()
            return

        if not selected_name:
            self._active_basic_profile_name = None
            if self._persist_ui_profile_store():
                self._set_basic_profile_dirty(False)
            return

        if not self._load_basic_profile(selected_name, persist=True):
            QMessageBox.warning(
                self,
                self.tr("Input Profile Load Error"),
                self.tr("Failed to apply profile '{name}'.").format(name=selected_name),
            )
            self._refresh_basic_profile_combo()
            return

    def _on_rule_profile_controls_changed(self) -> None:
        if self._rule_profile_applying:
            return
        if not self._active_rule_profile_name:
            return
        self._set_rule_profile_dirty(True)

    def _on_basic_profile_controls_changed(self) -> None:
        if self._basic_profile_applying:
            return
        if not self._active_basic_profile_name:
            return
        self._set_basic_profile_dirty(True)

    def _log(self, message: str) -> None:
        """Add a message to the log panel."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.appendPlainText(f"[{timestamp}] {message}")

    def _debug_log(self, message: str) -> None:
        if self._dev_mode_enabled:
            self._log(f"DEV: {message}")

    @staticmethod
    def _refresh_widget_style(widget: Optional[QWidget]) -> None:
        if widget is None:
            return
        style = widget.style()
        if style is not None:
            style.unpolish(widget)
            style.polish(widget)
        widget.update()

    @staticmethod
    def _set_dynamic_property(widget: Optional[QWidget], name: str, value: Any) -> bool:
        if widget is None:
            return False
        if widget.property(name) == value:
            return False
        widget.setProperty(name, value)
        return True

    def _format_run_mode_label(self, mode: Optional[RunMode]) -> str:
        if mode == RunMode.TEST:
            return self.tr("Test")
        if mode == RunMode.LIVE:
            return self.tr("Live")
        if mode == RunMode.LIVE_DIVERSIFIED:
            return self.tr("Live Diversified")
        if mode == RunMode.LIVE_SMART:
            return self.tr("Live Smart")
        return ""

    @staticmethod
    def _resolve_requested_run_mode(mode: Any) -> Optional[RunMode]:
        value = str(mode or "").strip().lower()
        if value == "test":
            return RunMode.TEST
        if value == "live":
            return RunMode.LIVE
        if value == "live_diversified":
            return RunMode.LIVE_DIVERSIFIED
        if value == "live_smart":
            return RunMode.LIVE_SMART
        return None

    def _format_solver_status_label(self, status: Any) -> str:
        value = str(status or "").strip().upper()
        if not value:
            return ""
        if value == "FEASIBLE":
            return self.tr("Feasible")
        if value == "OPTIMAL":
            return self.tr("Optimal")
        if value == "INFEASIBLE":
            return self.tr("Infeasible")
        if value == "UNKNOWN":
            return self.tr("Unknown")
        if value == "STOPPED":
            return self.tr("Stopped")
        if value == "CANCELLED":
            return self.tr("Cancelled")
        if value == "ERROR":
            return self.tr("Error")
        return value

    def _display_phase_text(self, phase: str) -> str:
        value = str(phase or "").strip().upper()
        if not value or value == "--":
            return "--"
        if value == "FINDING_FIRST":
            return self.tr("Finding First")
        if value == "IMPROVING_CURRENT":
            return self.tr("Improving Current")
        if value == "STOPPED":
            return self.tr("Stopped")
        return value.replace("_", " ")

    def _display_status_text(self) -> str:
        state = str(self._ui_state or "idle").strip().lower()
        extra_label = self._format_solver_status_label(self._ui_state_extra)
        extra_value = str(self._ui_state_extra or "").strip().upper()
        mode_label = self._format_run_mode_label(self._ui_state_mode)
        if state == "idle":
            return self.tr("Ready")
        if state == "running":
            if mode_label:
                return self.tr("{mode} Run").format(mode=mode_label)
            return self.tr("Solving")
        if state == "waiting":
            if extra_label:
                return self.tr("Waiting ({status})").format(status=extra_label)
            return self.tr("Waiting")
        if state == "stopping":
            return self.tr("Stopping")
        if state == "success":
            if extra_value in {"STOPPED", "CANCELLED"}:
                return self.tr("Stopped")
            if extra_label:
                return self.tr("Completed ({status})").format(status=extra_label)
            return self.tr("Completed")
        if state == "warning":
            if extra_label:
                return self.tr("Attention ({status})").format(status=extra_label)
            return self.tr("Attention")
        if state == "error":
            return self.tr("Error")
        if state == "infeasible":
            return self.tr("Infeasible")
        return str(self._status_value or "")

    def _surface_state_label(self) -> str:
        state = str(self._ui_state or "idle").strip().lower()
        extra_value = str(self._ui_state_extra or "").strip().upper()
        if state == "running":
            return self.tr("RUNNING")
        if state == "waiting":
            return self.tr("WAITING")
        if state == "stopping":
            return self.tr("STOPPING")
        if state == "success":
            if extra_value in {"STOPPED", "CANCELLED"}:
                return self.tr("STOPPED")
            return self.tr("DONE")
        if state == "warning":
            return self.tr("CHECK")
        if state == "error":
            return self.tr("ERROR")
        if state == "infeasible":
            return self.tr("INFEASIBLE")
        return self.tr("READY")

    def _surface_primary_message(self) -> str:
        state = str(self._ui_state or "idle").strip().lower()
        mode_label = self._format_run_mode_label(self._ui_state_mode)
        extra_value = str(self._ui_state_extra or "").strip().upper()
        if state == "running":
            if mode_label:
                return self.tr("{mode} solve in progress").format(mode=mode_label)
            return self.tr("Solve in progress")
        if state == "waiting":
            return self.tr("Live run is waiting")
        if state == "stopping":
            return self.tr("Stopping current solve")
        if state == "success":
            if extra_value in {"STOPPED", "CANCELLED"}:
                return self.tr("Solve stopped")
            return self.tr("Solve completed")
        if state == "warning":
            return self.tr("Solve finished with warnings")
        if state == "error":
            return self.tr("Solve failed")
        if state == "infeasible":
            return self.tr("No feasible solution found")
        return self.tr("Ready")

    def _has_any_solutions(self) -> bool:
        return int(self._solutions_value or 0) > 0

    def _completion_ui_state(self, status: Any) -> str:
        value = str(status or "").strip().upper()
        if value == "INFEASIBLE":
            return "infeasible"
        if value in {"ERROR", "CRASHED"}:
            return "error"
        if value == "UNKNOWN":
            return "warning"
        if value in {"FEASIBLE", "OPTIMAL"}:
            return "success"
        if value in {"STOPPED", "CANCELLED"}:
            return "success"
        if not value:
            return "success" if self._has_any_solutions() else "idle"
        return "warning"

    def _surface_detail_message(self) -> str:
        if self._ui_state_note:
            return str(self._ui_state_note)

        state = str(self._ui_state or "idle").strip().lower()
        extra_label = self._format_solver_status_label(self._ui_state_extra)
        extra_value = str(self._ui_state_extra or "").strip().upper()

        if state == "idle":
            return self.tr(
                "Configure inputs, rules, and solve mode to start a new run."
            )

        if state == "running":
            parts: List[str] = []
            mode_label = self._format_run_mode_label(self._ui_state_mode)
            if mode_label:
                parts.append(self.tr("Mode: {mode}").format(mode=mode_label))
            if self._phase_value != "--":
                parts.append(self.tr("Phase: {phase}").format(phase=self._phase_value))
            parts.append(
                self.tr("Solutions: {count}").format(count=int(self._solutions_value))
            )
            if self._best_score_value is not None:
                parts.append(
                    self.tr("Best: {score}").format(score=int(self._best_score_value))
                )
            if self._total_time_value != "--":
                parts.append(
                    self.tr("Total Time: {elapsed}").format(
                        elapsed=self._total_time_value
                    )
                )
            return " | ".join(parts)

        if state == "waiting":
            parts = []
            if extra_label:
                parts.append(
                    self.tr("Solver status: {status}").format(status=extra_label)
                )
            parts.append(
                self.tr(
                    "Use Next to continue exploring or Stop to finish the live session."
                )
            )
            return " | ".join(parts)

        if state == "stopping":
            return self.tr(
                "The worker is shutting down. Controls will unlock as soon as it exits."
            )

        if state == "success":
            if extra_value in {"STOPPED", "CANCELLED"}:
                parts = []
                if self._has_any_solutions():
                    parts.append(
                        self.tr("Stopped after collecting {count} solutions.").format(
                            count=int(self._solutions_value)
                        )
                    )
                else:
                    parts.append(
                        self.tr(
                            "The solve was stopped before a final result was collected."
                        )
                    )
                if self._best_score_value is not None:
                    parts.append(
                        self.tr("Best score so far: {score}.").format(
                            score=int(self._best_score_value)
                        )
                    )
                return " ".join(parts)
            parts = []
            if self._has_any_solutions():
                parts.append(
                    self.tr("Collected {count} solutions.").format(
                        count=int(self._solutions_value)
                    )
                )
            if self._best_score_value is not None:
                parts.append(
                    self.tr("Best score: {score}.").format(
                        score=int(self._best_score_value)
                    )
                )
            if extra_label:
                parts.append(
                    self.tr("Solver status: {status}.").format(status=extra_label)
                )
            if not parts:
                return self.tr("The solve completed successfully.")
            return " ".join(parts)

        if state == "warning":
            if extra_label:
                return self.tr(
                    "Solver status: {status}. Review the log for more detail."
                ).format(status=extra_label)
            return self.tr("Review the log and exported artifacts for more detail.")

        if state == "error":
            return self.tr("Check the log / Messages panel for details.")

        if state == "infeasible":
            return self.tr("Relax rules or counts to continue.")

        return ""

    def _set_ui_state(
        self,
        state: str,
        *,
        mode: Optional[RunMode] = None,
        extra: Optional[Any] = None,
        note: Optional[str] = None,
    ) -> None:
        self._ui_state = str(state or "idle").strip().lower() or "idle"
        self._ui_state_mode = mode
        extra_text = str(extra or "").strip()
        self._ui_state_extra = extra_text or None
        self._ui_state_note = str(note or "").strip()
        self._set_status_value(self._display_status_text())
        self._refresh_surface_widgets()

    def _show_status_message(self, message: str, timeout_ms: int = 0) -> None:
        self._status_message_override = str(message or "").strip()
        if hasattr(self, "_status_message_timer"):
            self._status_message_timer.stop()
            if timeout_ms > 0 and self._status_message_override:
                self._status_message_timer.start(int(timeout_ms))
        self._refresh_surface_widgets()

    def _clear_status_message_override(self) -> None:
        self._status_message_override = ""
        self._refresh_surface_widgets()

    def _refresh_surface_widgets(self) -> None:
        state = str(self._ui_state or "idle").strip().lower() or "idle"
        chip_text = self._surface_state_label()
        primary_message = (
            self._status_message_override or self._surface_primary_message()
        )
        detail_message = self._surface_detail_message()
        busy = state in {"running", "stopping"}

        if hasattr(self, "_header"):
            header_changed = self._set_dynamic_property(
                self._header, "surfaceState", state
            )
            chip_changed = self._set_dynamic_property(
                self._header_state_chip, "surfaceState", state
            )
            self._header_state_chip.setText(chip_text)
            self._header_subtitle_label.setText(detail_message or primary_message)
            self._header_subtitle_label.setVisible(
                bool(detail_message or primary_message)
                and bool(self._header_subtitle_allowed)
            )
            if header_changed:
                self._refresh_widget_style(self._header)
            if chip_changed:
                self._refresh_widget_style(self._header_state_chip)

        if hasattr(self, "_status_surface"):
            surface_changed = self._set_dynamic_property(
                self._status_surface, "surfaceState", state
            )
            status_chip_changed = self._set_dynamic_property(
                self._status_state_chip, "surfaceState", state
            )
            progress_changed = self._set_dynamic_property(
                self._status_progress, "surfaceState", state
            )
            self._status_state_chip.setText(chip_text)
            self._status_message_label.setText(primary_message)
            self._status_detail_label.setText(detail_message)
            self._status_detail_label.setVisible(
                bool(detail_message) and bool(self._footer_detail_allowed)
            )
            self._status_progress.setVisible(busy)
            if busy:
                self._status_progress.setRange(0, 0)
            else:
                self._status_progress.setRange(0, 100)
                self._status_progress.setValue(0)
            if surface_changed:
                self._refresh_widget_style(self._status_surface)
            if status_chip_changed:
                self._refresh_widget_style(self._status_state_chip)
            if progress_changed:
                self._refresh_widget_style(self._status_progress)

        if hasattr(self, "_status_card"):
            self._status_card.set_value(self._status_value)
            self._status_card.set_value_tooltip(detail_message)
        self._refresh_header_summary()

    def _refresh_metric_captions(self) -> None:
        if not hasattr(self, "_status_card"):
            return
        self._status_card.set_caption(self.tr("Status"))
        self._elapsed_card.set_caption(self.tr("Elapsed"))
        self._solutions_card.set_caption(self.tr("Solutions"))
        self._unique_card.set_caption(self.tr("Unique"))
        self._best_score_card.set_caption(self.tr("Run Best"))
        self._all_runs_card.set_caption(self.tr("Session Best"))
        self._phase_card.set_caption(self.tr("Phase"))

    def _refresh_header_summary(self) -> None:
        if not hasattr(self, "_header_summary_strip"):
            return
        mode_label = self._format_run_mode_label(self._ui_state_mode) or self.tr(
            "Not Started"
        )
        phase_label = (
            self._phase_value if self._phase_value != "--" else self.tr("Idle")
        )
        total_time_label = (
            self._total_time_value
            if self._total_time_value != "--"
            else self.tr("00:00.00")
        )
        if self._all_runs_best_score_value is None:
            session_best_label = "--"
        elif self._all_runs_best_run_id is None:
            session_best_label = str(int(self._all_runs_best_score_value))
        else:
            session_best_label = self.tr("{score} (Run {run_id})").format(
                score=int(self._all_runs_best_score_value),
                run_id=int(self._all_runs_best_run_id),
            )
        session_unique_count = len(self._session_seen_signatures)

        self._header_mode_pill.setText(
            self.tr("Mode: {value}").format(value=mode_label)
        )
        self._header_best_pill.setText(
            self.tr("Session Best: {value} | Unique: {count}").format(
                value=session_best_label,
                count=session_unique_count,
            )
        )
        self._header_phase_pill.setText(
            self.tr("Phase: {value}").format(value=phase_label)
        )
        self._header_elapsed_pill.setText(
            self.tr("Total Time: {value}").format(value=total_time_label)
        )

    def _record_session_signature(
        self, payload: Dict[str, Any], signature: Optional[str] = None
    ) -> bool:
        signature_value = str(signature or "").strip()
        if not signature_value:
            try:
                signature_value = str(signature_from_payload(payload))
            except Exception:
                signature_value = ""
        if not signature_value or signature_value in self._session_seen_signatures:
            return False
        self._session_seen_signatures.add(signature_value)
        return True

    def _set_status_value(self, status: str) -> None:
        self._status_value = str(status or "")
        if hasattr(self, "_status_card"):
            self._status_card.set_value(self._status_value)

    def _set_elapsed_value(self, elapsed: str) -> None:
        self._elapsed_value = str(elapsed or "--")
        if hasattr(self, "_elapsed_card"):
            self._elapsed_card.set_value(self._elapsed_value)
        self._refresh_surface_widgets()

    def _set_total_time_value(self, elapsed: str) -> None:
        self._total_time_value = str(elapsed or "--")
        self._refresh_surface_widgets()

    def _set_solutions_value(self, count: int) -> None:
        self._solutions_value = int(count)
        if hasattr(self, "_solutions_card"):
            self._solutions_card.set_value(str(self._solutions_value))
        self._refresh_surface_widgets()

    def _set_unique_value(self, count: int) -> None:
        self._unique_value = int(count)
        if hasattr(self, "_unique_card"):
            self._unique_card.set_value(str(self._unique_value))

    @staticmethod
    def _normalize_run_id(value: Any) -> Optional[int]:
        try:
            run_id = int(value)
        except Exception:
            return None
        return run_id if run_id > 0 else None

    @staticmethod
    def _format_duration_value(elapsed_seconds: float) -> str:
        elapsed = max(0.0, float(elapsed_seconds))
        minutes = int(elapsed // 60)
        seconds = elapsed % 60
        return f"{minutes:02d}:{seconds:05.2f}"

    def _format_all_runs_best_value(self) -> str:
        if self._all_runs_best_score_value is None:
            return "--"
        score_text = str(self._all_runs_best_score_value)
        if self._all_runs_best_run_id is None:
            return score_text
        return self.tr("Run {run_id}: {score}").format(
            run_id=self._all_runs_best_run_id,
            score=score_text,
        )

    def _clear_best_scores(self, *, include_all_runs: bool) -> None:
        self._best_score_value = None
        if include_all_runs:
            self._all_runs_best_score_value = None
            self._all_runs_best_run_id = None
        self._set_best_score_value(None)

    def _update_all_runs_best_score(self, score: int, *, run_id: Optional[int]) -> None:
        score_i = int(score)
        if (
            self._all_runs_best_score_value is None
            or score_i < self._all_runs_best_score_value
        ):
            self._all_runs_best_score_value = score_i
            self._all_runs_best_run_id = run_id

    def _set_best_score_value(self, score: Optional[int]) -> None:
        self._best_score_value = score if score is None else int(score)
        current_value = (
            "--" if self._best_score_value is None else str(self._best_score_value)
        )
        all_runs_value = self._format_all_runs_best_value()
        if hasattr(self, "_best_score_card"):
            self._best_score_card.set_value(current_value)
        if hasattr(self, "_all_runs_card"):
            self._all_runs_card.set_value(all_runs_value)
        self._refresh_surface_widgets()

    def _set_phase_value(self, phase: str) -> None:
        self._phase_value_raw = str(phase or "--")
        self._phase_value = self._display_phase_text(self._phase_value_raw)
        if hasattr(self, "_phase_card"):
            self._phase_card.set_value(self._phase_value)
        self._refresh_surface_widgets()

    def _on_header_start_clicked(self) -> None:
        self._solve_mode_panel._start_button.click()

    def _on_header_stop_clicked(self) -> None:
        self._solve_mode_panel._stop_button.click()

    def _on_header_next_clicked(self) -> None:
        self._solve_mode_panel._next_button.click()

    def _dispose_test_lab_dialog(self) -> None:
        dialog = self._test_lab_dialog
        self._test_lab_dialog = None
        if dialog is None:
            return
        try:
            dialog.shutdown()
        except Exception:
            pass
        try:
            dialog.close()
        except Exception:
            pass
        try:
            dialog.deleteLater()
        except Exception:
            pass

    def _open_test_lab_dialog(
        self, *, auto_start_step: Optional[TestStepId] = None
    ) -> None:
        self._dispose_test_lab_dialog()
        self._test_lab_dialog = TestPipelineDialog(
            request_builder=self._build_test_lab_request,
            apply_recommendations_handler=self._apply_test_lab_recommendations,
            apply_layout_suggestion_handler=self._apply_test_lab_layout_suggestion,
            disable_rules_handler=self._disable_test_lab_rules,
            rule_weight_max=int(self._rule_weight_max),
            parent=self,
        )
        try:
            self._test_lab_dialog.set_request(self._build_test_lab_request())
        except Exception as exc:
            self._log(f"Failed to prepare Test Lab request: {exc}")
        self._test_lab_dialog.show()
        self._test_lab_dialog.raise_()
        self._test_lab_dialog.activateWindow()
        if auto_start_step is not None:
            QTimer.singleShot(
                0, lambda: self._test_lab_dialog.start_step(auto_start_step)
            )

    def _on_open_test_lab(self) -> None:
        # Always open a fresh Test Lab session.
        self._open_test_lab_dialog()

    def _apply_test_lab_recommendations(
        self, recommendations: List[Dict[str, Any]]
    ) -> bool:
        if not isinstance(recommendations, list) or not recommendations:
            return False

        suggested_by_name: Dict[str, int] = {}
        for item in recommendations:
            if not isinstance(item, dict):
                continue
            name = str(item.get("rule_name", "")).strip()
            if not name:
                continue
            try:
                suggested = int(item.get("suggested_weight", 0) or 0)
            except Exception:
                continue
            if suggested <= 0:
                continue
            suggested_by_name[name] = suggested
        if not suggested_by_name:
            return False

        weight_max = int(self._rule_panel.rule_weight_max())
        rules = self._rule_panel.get_rules_config()
        drop_off = self._rule_panel.get_drop_off_config()

        changed_count = 0
        updated_rules: List[Dict[str, Any]] = []
        for config in rules:
            if not isinstance(config, dict):
                continue
            item = dict(config)
            name = str(item.get("name", "")).strip()
            mode = str(item.get("mode", "SOFT")).upper()
            enabled = bool(item.get("enabled", True))
            if enabled and mode == "SOFT" and name in suggested_by_name:
                previous = int(item.get("weight", 1) or 1)
                new_weight = max(1, min(weight_max, int(suggested_by_name[name])))
                if new_weight != previous:
                    item["weight"] = int(new_weight)
                    changed_count += 1
            updated_rules.append(item)

        updated_drop_off = dict(drop_off) if isinstance(drop_off, dict) else {}
        if (
            updated_drop_off
            and bool(updated_drop_off.get("enabled", True))
            and "DropOffStrategy" in suggested_by_name
        ):
            try:
                prev_drop_weight = int(updated_drop_off.get("weight", 10) or 0)
            except Exception:
                prev_drop_weight = 10
            new_drop_weight = max(
                0, min(weight_max, int(suggested_by_name["DropOffStrategy"]))
            )
            if new_drop_weight != prev_drop_weight:
                updated_drop_off["weight"] = int(new_drop_weight)
                changed_count += 1

        if changed_count <= 0:
            return False

        applied = self._rule_panel.set_profile_config(
            rules=updated_rules,
            drop_off=updated_drop_off,
            emit_changed=True,
        )
        if not applied:
            return False

        self._log(f"Test Lab applied {changed_count} recommended soft-weight updates.")
        return True

    def _apply_test_lab_layout_suggestion(self, suggestion: Dict[str, Any]) -> bool:
        if not isinstance(suggestion, dict):
            return False
        panel_counts = suggestion.get("panel_counts")
        if not isinstance(panel_counts, list) or not panel_counts:
            return False

        current_panels = self._basic_mode_panel.get_panels()
        if len(panel_counts) != len(current_panels):
            return False

        updated_panels: List[Dict[str, Any]] = []
        changed_count = 0
        for idx, current_panel in enumerate(current_panels):
            item = panel_counts[idx]
            if not isinstance(item, dict):
                return False
            updated_panel = dict(current_panel)
            for field in ("count0", "count90", "count45", "countm45"):
                try:
                    value = int(item.get(field, 0) or 0)
                except Exception:
                    value = 0
                if int(updated_panel.get(field, 0) or 0) != max(0, value):
                    changed_count += 1
                updated_panel[field] = max(0, value)
            updated_panels.append(updated_panel)

        if changed_count <= 0:
            return False

        applied = self._basic_mode_panel.set_panels(updated_panels, emit_changed=True)
        if not applied:
            return False

        self._go_to_step(int(WorkflowStep.INPUTS), source="layout_suggestion_applied")
        self._log(
            f"Test Lab applied the selected count suggestion: deviation={suggestion.get('total_deviation', 'N/A')}."
        )
        return True

    def _disable_test_lab_rules(self, rule_names: List[str]) -> bool:
        normalized_names = {
            str(name).strip() for name in (rule_names or []) if str(name).strip()
        }
        if not normalized_names:
            return False

        rules = self._rule_panel.get_rules_config()
        drop_off = self._rule_panel.get_drop_off_config()
        changed = 0
        updated_rules: List[Dict[str, Any]] = []
        for config in rules:
            if not isinstance(config, dict):
                continue
            item = dict(config)
            name = str(item.get("name", "")).strip()
            if name in normalized_names and bool(item.get("enabled", True)):
                item["enabled"] = False
                changed += 1
            updated_rules.append(item)

        if changed <= 0:
            return False

        applied = self._rule_panel.set_profile_config(
            rules=updated_rules,
            drop_off=dict(drop_off) if isinstance(drop_off, dict) else {},
            emit_changed=True,
        )
        if not applied:
            return False

        self._go_to_step(int(WorkflowStep.RULES), source="infeasible_rule_relaxed")
        joined = ", ".join(sorted(normalized_names))
        self._log(f"Test Lab disabled selected rules: {joined}.")
        return True

    def _sync_header_solve_actions(self) -> None:
        self._header_start_button.setText(self._solve_mode_panel.start_button_text())
        self._header_start_button.setEnabled(
            self._solve_mode_panel._start_button.isEnabled()
        )
        self._header_stop_button.setEnabled(
            self._solve_mode_panel._stop_button.isEnabled()
        )
        self._header_next_button.setEnabled(
            self._solve_mode_panel._next_button.isEnabled()
        )

    def _on_solve_panel_config_changed(self) -> None:
        self._sync_header_solve_actions()
        self._persist_solve_config_to_settings()

    def _theme_label(self, theme_id: str) -> str:
        if theme_id == THEME_LIGHT:
            return self.tr("Light")
        if theme_id == THEME_GRAPHITE:
            return self.tr("Graphite")
        if theme_id == THEME_NIGHT:
            return self.tr("Night")
        if theme_id == THEME_OBSIDIAN:
            return self.tr("Obsidian")
        if theme_id == THEME_EMBER:
            return self.tr("Ember")
        return str(theme_id)

    def _refresh_theme_menu_checks(self) -> None:
        for theme_id, action in self._theme_actions.items():
            action.blockSignals(True)
            action.setText(self._theme_label(theme_id))
            action.setChecked(theme_id == self._current_theme)
            action.blockSignals(False)

    def _refresh_rule_weight_max_menu_label(self) -> None:
        if hasattr(self, "_rule_weight_max_action"):
            self._rule_weight_max_action.setText(
                self.tr("Rule Weight Max ({value})...").format(
                    value=int(self._rule_weight_max)
                )
            )

    def _apply_theme(self, theme_id: str, *, persist: bool) -> None:
        normalized = normalize_theme_id(theme_id)
        self._current_theme = normalized
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme_to_app(app, normalized)
        if persist:
            self._set_persistent_value("ui/theme", normalized)
        self._refresh_theme_menu_checks()
        self._refresh_surface_widgets()

    def _on_theme_action_triggered(self, checked: bool) -> None:
        if not checked:
            return
        sender = self.sender()
        if not isinstance(sender, QAction):
            return
        theme_id = str(sender.data() or DEFAULT_THEME)
        self._apply_theme(theme_id, persist=True)

    def _language_options_for_settings_dialog(self) -> List[tuple[str, str]]:
        options: List[tuple[str, str]] = []
        for option in LANGUAGE_OPTIONS:
            options.append((str(option.code), self._language_label(str(option.code))))
        return options

    @staticmethod
    def _normalize_top_n(value: Any) -> int:
        try:
            candidate = int(value)
        except Exception:
            candidate = int(DEFAULT_GLOBAL_TOP_N)
        return max(1, min(100, int(candidate)))

    def _set_persistent_value(self, key: str, value: Any) -> None:
        self._settings.setValue(key, value)
        self._settings.sync()

    def _create_settings_dialog(self) -> SettingsDialog:
        current_language = (
            self._translation_manager.current_language()
            if self._translation_manager is not None
            else LANGUAGE_SYSTEM
        )
        theme_options = [
            (theme_id, self._theme_label(theme_id))
            for theme_id in available_theme_ids()
        ]
        language_options = self._language_options_for_settings_dialog()
        return SettingsDialog(
            theme_options=theme_options,
            language_options=language_options,
            theme_label_resolver=self._theme_label,
            language_label_resolver=self._language_label,
            current_theme=self._current_theme,
            current_language=str(current_language),
            developer_mode=self._dev_mode_enabled,
            console_visible=bool(self._log_dock.isVisible()),
            rule_weight_max=int(self._rule_weight_max),
            top_n=int(self._global_top_n),
            parent=self,
        )

    def _apply_settings_from_dialog(self, values: SettingsDialogValues) -> None:
        self._developer_mode_action.setChecked(bool(values.developer_mode))
        self._console_visible_action.setChecked(bool(values.console_visible))
        self._set_rule_weight_max(int(values.rule_weight_max), persist=True)
        self._set_global_top_n(int(values.top_n), persist=True)
        self._apply_theme(str(values.theme_id), persist=True)
        self._apply_language_selection(str(values.language_code), persist=True)

    def _set_global_top_n(self, value: int, *, persist: bool) -> None:
        normalized = self._normalize_top_n(value)
        self._global_top_n = normalized
        self._solve_mode_panel.set_global_top_n(normalized, emit_changed=True)
        if persist:
            self._set_persistent_value("solve/top_n", int(normalized))

    def _on_open_settings_action_triggered(self) -> None:
        dialog = self._create_settings_dialog()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._apply_settings_from_dialog(dialog.settings_values())

    def _set_rule_weight_max(self, value: int, *, persist: bool) -> None:
        normalized = normalize_rule_weight_max(value)
        self._rule_weight_max = normalized
        self._rule_panel.set_rule_weight_max(normalized, emit_changed=True)
        if self._test_lab_dialog is not None:
            try:
                self._test_lab_dialog.set_rule_weight_max(int(normalized))
            except Exception:
                pass
        if persist:
            self._set_persistent_value("ui/rule_weight_max", normalized)
        self._refresh_rule_weight_max_menu_label()

    def _on_rule_weight_max_action_triggered(self) -> None:
        value, ok = QInputDialog.getInt(
            self,
            self.tr("Rule Weight Limit"),
            self.tr("Maximum rule weight:"),
            int(self._rule_weight_max),
            1,
            ABSOLUTE_RULE_WEIGHT_MAX,
            1,
        )
        if not ok:
            return
        self._set_rule_weight_max(value, persist=True)

    def _on_developer_mode_action_toggled(self, enabled: bool) -> None:
        self._dev_mode_checkbox.setChecked(bool(enabled))

    def _on_console_visibility_toggled(self, visible: bool) -> None:
        self._log_dock.setVisible(bool(visible))

    def _on_log_dock_visibility_changed(self, visible: bool) -> None:
        self._console_visible_preference = bool(visible)
        self._set_persistent_value(
            "ui/console_visible", self._console_visible_preference
        )
        if hasattr(self, "_console_visible_action"):
            self._console_visible_action.blockSignals(True)
            self._console_visible_action.setChecked(bool(visible))
            self._console_visible_action.blockSignals(False)

    def _refresh_language_menu_checks(self) -> None:
        current = (
            self._translation_manager.current_language()
            if self._translation_manager is not None
            else LANGUAGE_SYSTEM
        )
        for code, action in self._language_actions.items():
            action.blockSignals(True)
            action.setText(self._language_label(code))
            action.setChecked(code == current)
            action.blockSignals(False)

    def _language_label(self, code: str) -> str:
        if code == LANGUAGE_SYSTEM:
            return self.tr("System")
        if code == LANGUAGE_EN_US:
            return self.tr("English")
        if code == LANGUAGE_TR_TR:
            return self.tr("Türkçe")
        return str(code)

    def _is_solve_running(self) -> bool:
        if self._controller_mode_active and self._run_controller.is_running():
            return True
        if self._worker_process is None or not self._legacy_job_active:
            return False
        return self._worker_process.state() == QProcess.ProcessState.Running

    def _apply_language_selection(self, code: str, *, persist: bool) -> bool:
        if self._translation_manager is None:
            self._refresh_language_menu_checks()
            return False
        if self._is_solve_running():
            QMessageBox.warning(
                self,
                self.tr("Language Change"),
                self.tr("Stop the active solve before switching language."),
            )
            self._refresh_language_menu_checks()
            return False
        self._translation_manager.set_language(
            str(code or LANGUAGE_SYSTEM), persist=persist
        )
        return True

    def _on_language_action_triggered(self, checked: bool) -> None:
        if not checked:
            return
        sender = self.sender()
        if not isinstance(sender, QAction):
            return
        code = str(sender.data() or LANGUAGE_SYSTEM)
        self._apply_language_selection(code, persist=True)

    @Slot(str, str)
    def _on_language_changed(self, _code: str, _effective_locale: str) -> None:
        self._retranslate_ui()

    def _retranslate_ui(self) -> None:
        self.setWindowTitle(
            self.tr("SST Composite Optimizer - Turkish Aerospace Industries - TUSAŞ")
        )
        self._title_label.setText(self.tr("SST Composite Optimizer"))
        self._dev_mode_checkbox.setText(self.tr("Developer Mode"))
        self._log_dock.setWindowTitle(self.tr("Log / Messages"))

        self._file_menu.setTitle(self.tr("&File"))
        self._export_action.setText(self.tr("&Export Results..."))
        self._exit_action.setText(self.tr("E&xit"))
        self._settings_menu.setTitle(self.tr("&Settings"))
        self._header_settings_button.setText(self.tr("Settings"))
        self._header_info_button.setText(self.tr("Info"))
        self._header_info_button.setToolTip(self.tr("Application information"))
        self._header_info_button.setAccessibleName(self.tr("Application information"))
        self._open_settings_action.setText(self.tr("Open Settings..."))
        self._developer_mode_action.setText(self.tr("Developer Mode"))
        self._console_visible_action.setText(self.tr("Show Console"))
        self._rule_profiles_label.setText(self.tr("Rule Profile:"))
        self._rule_profiles_new_button.setText(self.tr("New"))
        self._rule_profiles_save_button.setText(self.tr("Save"))
        self._basic_profiles_label.setText(self.tr("Input Profile:"))
        self._basic_profiles_new_button.setText(self.tr("New"))
        self._basic_profiles_save_button.setText(self.tr("Save"))
        self._refresh_rule_weight_max_menu_label()
        self._theme_menu.setTitle(self.tr("Theme"))
        self._language_menu.setTitle(self.tr("&Language"))
        self._help_menu.setTitle(self.tr("&Help"))
        self._check_updates_action.setText(self.tr("Check for Updates..."))
        self._about_action.setText(self.tr("&About"))

        self._refresh_language_menu_checks()
        self._refresh_theme_menu_checks()
        self._refresh_rule_profile_combo()
        self._refresh_basic_profile_combo()
        self._update_rule_profile_status_text()
        self._update_basic_profile_status_text()
        self._set_status_value(self._status_value)
        self._set_elapsed_value(self._elapsed_value)
        self._set_solutions_value(self._solutions_value)
        self._set_unique_value(self._unique_value)
        self._set_best_score_value(self._best_score_value)
        self._set_phase_value(self._phase_value_raw)
        self._refresh_metric_captions()
        self._set_ui_state(
            self._ui_state,
            mode=self._ui_state_mode,
            extra=self._ui_state_extra,
            note=self._ui_state_note,
        )

        for panel in (
            self._rule_panel,
            self._basic_mode_panel,
            self._solve_mode_panel,
            self._results_panel,
        ):
            retranslate = getattr(panel, "retranslate_ui", None)
            if callable(retranslate):
                retranslate()
        if self._workflow_stepper is not None:
            self._workflow_stepper.retranslate_ui()
            self._workflow_stepper.set_current_step(self._current_step)
        if self._test_lab_dialog is not None:
            self._test_lab_dialog.retranslate_ui()
        self._set_workflow_read_only_for_run(self._is_config_locked_for_run)
        self._sync_header_solve_actions()

    def _set_compact_mode_for_panel(self, panel: QWidget, compact: bool) -> None:
        setter = getattr(panel, "set_compact_mode", None)
        if callable(setter):
            setter(compact)

    def _apply_status_surface_responsiveness(self, viewport: ViewportClass) -> None:
        compact = viewport == ViewportClass.SMALL
        self._header_subtitle_allowed = not compact
        self._footer_detail_allowed = not compact
        if hasattr(self, "_unique_card"):
            self._unique_card.setVisible(not compact)
        if hasattr(self, "_all_runs_card"):
            self._all_runs_card.setVisible(not compact)
        if hasattr(self, "_header_phase_pill"):
            self._header_phase_pill.setVisible(not compact)
        if hasattr(self, "_header_best_pill"):
            self._header_best_pill.setVisible(True)
        if hasattr(self, "_status_progress"):
            self._status_progress.setFixedWidth(112 if compact else 144)
        self._refresh_surface_widgets()

    def _apply_adaptive_layout(self, *, force: bool = False) -> None:
        metrics = measure_viewport(self)
        self._adaptive_metrics = metrics
        compact = metrics.compact_mode
        viewport = metrics.viewport

        if (
            not force
            and viewport == self._last_viewport
            and not self._is_staged_workflow()
        ):
            return

        self.setProperty("compactMode", compact)
        central = self.centralWidget()
        if central is not None:
            central.setProperty("compactMode", compact)

        self._main_splitter.setOrientation(Qt.Orientation.Horizontal)
        if viewport == ViewportClass.SMALL:
            self._left_scroll.setMinimumWidth(180)
            self._left_scroll.setMaximumWidth(16777215)
            self._log_text.setMaximumHeight(140)
        elif viewport == ViewportClass.MEDIUM:
            self._left_scroll.setMinimumWidth(220)
            self._left_scroll.setMaximumWidth(16777215)
            self._log_text.setMaximumHeight(250)
        else:
            self._left_scroll.setMinimumWidth(240)
            self._left_scroll.setMaximumWidth(16777215)
            self._log_text.setMaximumHeight(250)
        if self._is_staged_workflow():
            self._apply_step_layout()
        else:
            self._main_splitter.setSizes(horizontal_split_sizes(metrics))

        for panel in (
            self._rule_panel,
            self._basic_mode_panel,
            self._solve_mode_panel,
            self._results_panel,
        ):
            self._set_compact_mode_for_panel(panel, compact)
            viewport_setter = getattr(panel, "set_viewport_class", None)
            if callable(viewport_setter):
                viewport_setter(viewport)

        self._apply_status_surface_responsiveness(viewport)

        self._last_viewport = viewport

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_adaptive_layout()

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
            self._user_stop_requested = False
            self._controller_mode_active = True
            self._controller_pending_restart = False
            self._controller_current_run_id = self._normalize_run_id(
                payload.get("run_id")
            )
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
            self._controller_run_start_ms = (
                int(payload.get("start_time_ms") or 0) or None
            )
            self._controller_first_solution_ms = None
            self._controller_seen_signatures = set()
            if not was_pending_restart:
                self._session_seen_signatures = set()
            self._controller_best_penalty = None
            self._controller_solutions_total = 0
            seed = payload.get("seed")
            if seed is not None:
                try:
                    self._solve_mode_panel.set_seed(int(seed))
                except Exception:
                    pass
            self._last_controller_ui_refresh_s = 0.0
            current_start_time = time.monotonic()
            self._solve_start_time = current_start_time
            if not was_pending_restart or self._session_start_time is None:
                self._session_start_time = current_start_time
                self._set_total_time_value("00:00.00")
            self._set_elapsed_value("00:00.00")

            self._set_solutions_value(0)
            self._set_unique_value(0)
            # Keep session-wide best across Live Next transitions, but reset for a new session.
            self._clear_best_scores(
                include_all_runs=bool(
                    event_type == "TEST_RUN_STARTED" or not was_pending_restart
                )
            )
            note = payload.get("note")
            if isinstance(note, str) and note:
                self._log(note)
            if self._controller_run_mode in (
                RunMode.LIVE,
                RunMode.LIVE_DIVERSIFIED,
                RunMode.LIVE_SMART,
            ):
                try:
                    if not was_pending_restart:
                        self._results_panel.reset_session()
                    self._results_panel.on_live_run_started(
                        run_id=int(payload.get("run_id") or 0),
                        seed=int(payload.get("seed") or 0),
                        mode=str(payload.get("mode") or "LIVE"),
                        next_count=payload.get("next_count")
                        if payload.get("next_count") is not None
                        else None,
                        ban_count=payload.get("ban_count")
                        if payload.get("ban_count") is not None
                        else None,
                        effective_auto_next_time_sec=payload.get("auto_next_time_sec"),
                        effective_auto_next_penalty=payload.get("auto_next_penalty"),
                        bans_applied=payload.get("bans_applied")
                        if payload.get("bans_applied") is not None
                        else None,
                    )
                except Exception:
                    pass
            else:
                try:
                    self._results_panel.clear_leaderboard()
                except Exception:
                    pass

            if self._controller_run_mode in (
                RunMode.LIVE,
                RunMode.LIVE_DIVERSIFIED,
                RunMode.LIVE_SMART,
            ):
                self._set_phase_value("FINDING_FIRST")
                self._live_tick_timer.start()
                self._set_ui_state("running", mode=self._controller_run_mode)
            else:
                self._set_phase_value("--")
                self._live_tick_timer.stop()
                self._set_ui_state("running", mode=self._controller_run_mode)

            self._solve_mode_panel.set_running(True)
            self._set_workflow_read_only_for_run(True)
            self._sync_header_solve_actions()
            self._elapsed_timer.start()
            return

        if event_type == "LIVE_PHASE_CHANGED":
            phase = str(payload.get("phase", ""))
            if phase:
                self._set_phase_value(phase)
            return

        if event_type == "LIVE_IDLE":
            status = payload.get("status")
            self._set_ui_state("waiting", mode=self._controller_run_mode, extra=status)
            self._show_status_message(
                self.tr("Live run is waiting for Next or Stop"), 2500
            )
            if self._is_infeasible_status(status):
                self._on_infeasible_solve_detected()
            return

        if event_type in {"TEST_SOLUTION_FOUND", "LIVE_SOLUTION_FOUND"}:
            self._controller_solutions_total += 1
            event_run_id = self._normalize_run_id(payload.get("run_id"))
            if event_run_id is None:
                event_run_id = self._controller_current_run_id

            signature = payload.get("signature")
            if isinstance(signature, str) and signature:
                self._controller_seen_signatures.add(signature)
            self._record_session_signature(
                payload, signature if isinstance(signature, str) else None
            )

            penalty = payload.get("soft_penalty_total")
            improved = False
            if penalty is not None:
                penalty_i = int(penalty)
                if (
                    self._controller_best_penalty is None
                    or penalty_i < self._controller_best_penalty
                ):
                    self._controller_best_penalty = penalty_i
                    self._update_all_runs_best_score(penalty_i, run_id=event_run_id)
                    improved = True

            timestamp_ms = payload.get("timestamp_ms")
            if self._controller_first_solution_ms is None and timestamp_ms is not None:
                self._controller_first_solution_ms = int(timestamp_ms)
                if self._controller_run_start_ms:
                    ttf_ms = (
                        self._controller_first_solution_ms
                        - self._controller_run_start_ms
                    )
                    self._log(f"Time to first solution: {ttf_ms / 1000.0:.3f}s")
                self._show_status_message(self.tr("First solution received"), 2200)

            leaderboard = payload.get("leaderboard")
            now_s = time.monotonic()
            should_refresh = (
                bool(leaderboard is not None)
                or improved
                or (now_s - self._last_controller_ui_refresh_s) >= 0.05
            )
            if should_refresh:
                self._last_controller_ui_refresh_s = now_s
                self._set_solutions_value(self._controller_solutions_total)
                self._set_unique_value(len(self._controller_seen_signatures))
                if self._controller_best_penalty is not None:
                    self._set_best_score_value(self._controller_best_penalty)
            if leaderboard is not None:
                try:
                    if self._controller_run_mode in (
                        RunMode.LIVE,
                        RunMode.LIVE_DIVERSIFIED,
                        RunMode.LIVE_SMART,
                    ):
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
            self._show_status_message(
                self.tr("Live run is restarting with a new seed"), 2500
            )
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
            status = payload.get("status")
            self._controller_pending_restart = False
            self._cancel_force_stop()
            self._live_tick_timer.stop()
            self._set_idle_state(
                final_state=self._completion_ui_state(status),
                status=status,
            )
            self._controller_mode_active = False
            if self._is_infeasible_status(status):
                self._on_infeasible_solve_detected()
            return

    def _build_request_payload(self, *, include_artifacts: bool) -> Dict[str, Any]:
        """Build a solve payload from current UI state."""
        panels = self._basic_mode_panel.get_panels()
        locks = self._basic_mode_panel.get_derived_locks()
        rules = self._rule_panel.get_rules_config()
        drop_off = self._rule_panel.get_drop_off_config()
        solve = self._solve_mode_panel.get_solve_config()

        payload: Dict[str, Any] = {
            "panels": panels,
            "materials": self._basic_mode_panel.get_materials(),
            "locks": locks,
            "rules": rules,
            "drop_off": drop_off,
            "solve": solve,
        }
        if include_artifacts:
            job_id = str(uuid.uuid4())[:8]
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self._artifacts_dir = self._artifacts_base_dir() / f"{timestamp}_{job_id}"
            self._artifacts_dir.mkdir(parents=True, exist_ok=True)
            output_dir = str(self._artifacts_dir.resolve())
            payload["artifacts"] = {
                "render": True,
                "output_dir": output_dir,
                "base_name": "solution",
                "include_all_solutions": True,
                "include_json": True,
                "symmetry_line": True,
            }
        else:
            payload["artifacts"] = {
                "render": False,
                "include_all_solutions": False,
                "include_json": False,
                "symmetry_line": False,
            }
        return payload

    def _build_request(self) -> Dict[str, Any]:
        """Build the solve request from UI state."""
        return self._build_request_payload(include_artifacts=True)

    def _build_test_lab_request(self) -> Dict[str, Any]:
        """Build a lightweight request snapshot for Test Lab."""
        return self._build_request_payload(include_artifacts=False)

    @staticmethod
    def _artifacts_base_dir() -> Path:
        return artifacts_base_dir(QStandardPaths)

    @Slot()
    def _on_start_solve(self) -> None:
        """Handle start solve request."""
        # Validate input
        validation = self._basic_mode_panel.validate()
        if not validation["valid"]:
            self._go_to_step(int(WorkflowStep.INPUTS), source="validation_error")
            QMessageBox.warning(
                self,
                self.tr("Validation Error"),
                self.tr("Please fix the following issues:\n\n")
                + "\n".join(validation["errors"]),
            )
            return

        try:
            request = self._build_request()
        except Exception as exc:
            self._log(f"Failed to prepare solve request: {exc}")
            QMessageBox.critical(
                self,
                self.tr("Error"),
                self.tr("Failed to prepare solve request.\n\n{message}").format(
                    message=str(exc)
                ),
            )
            return
        solve_cfg = request.get("solve", {}) if isinstance(request, dict) else {}
        mode = str((solve_cfg.get("mode") or "")).strip().lower()
        requested_mode = self._resolve_requested_run_mode(mode)
        self._log(
            f"Starting solve with {len(request['panels'])} panels, {len(request['rules'])} rules"
        )
        self._controller_current_run_id = None
        self._user_stop_requested = False
        self._worker_shutdown_expected = False
        self._session_start_time = time.monotonic()
        self._set_total_time_value("00:00.00")
        self._session_seen_signatures = set()
        self._clear_best_scores(include_all_runs=True)
        self._set_solutions_value(0)
        self._set_unique_value(0)
        self._set_phase_value("--")
        self._go_to_step(int(WorkflowStep.RESULTS), source="start")
        self._set_ui_state(
            "running",
            mode=requested_mode,
            note=self.tr("Preparing the solve request and launching the worker."),
        )

        # Save request to artifacts dir
        if self._artifacts_dir:
            try:
                request_path = self._artifacts_dir / "request.json"
                with open(request_path, "w", encoding="utf-8") as f:
                    json.dump(request, f, indent=2)
                self._log(f"Request saved to {request_path}")
            except Exception as exc:
                self._log(f"Failed to save request artifact: {exc}")

        # Start worker process
        if mode == "test":
            self._controller_mode_active = True
            self._controller_pending_restart = False
            self._controller_run_mode = RunMode.TEST
            self._controller_run_start_ms = None
            self._controller_first_solution_ms = None
            self._controller_seen_signatures = set()
            self._session_seen_signatures = set()
            self._controller_best_penalty = None
            self._run_controller.start_test(
                base_request=request,
                top_n=int(solve_cfg.get("top_n", self._global_top_n)),
                seed=int(solve_cfg.get("random_seed", 1)),
            )
        elif mode == "live":
            self._controller_mode_active = True
            self._controller_pending_restart = False
            self._controller_run_mode = RunMode.LIVE
            self._controller_run_start_ms = None
            self._controller_first_solution_ms = None
            self._controller_seen_signatures = set()
            self._session_seen_signatures = set()
            self._controller_best_penalty = None
            self._run_controller.start_live(
                base_request=request,
                top_n=int(solve_cfg.get("top_n", self._global_top_n)),
                seed=int(solve_cfg.get("random_seed", 1)),
                auto_next_time_sec=int(solve_cfg.get("auto_next_time_sec", 0)),
                auto_next_penalty_threshold=int(
                    solve_cfg.get("auto_next_penalty_threshold", 0)
                ),
            )
        elif mode == "live_diversified":
            self._controller_mode_active = True
            self._controller_pending_restart = False
            self._controller_run_mode = RunMode.LIVE_DIVERSIFIED
            self._controller_run_start_ms = None
            self._controller_first_solution_ms = None
            self._controller_seen_signatures = set()
            self._session_seen_signatures = set()
            self._controller_best_penalty = None
            self._run_controller.start_live_diversified(
                base_request=request,
                top_n=int(solve_cfg.get("top_n", self._global_top_n)),
                seed=int(solve_cfg.get("random_seed", 1)),
                auto_next_time_base_sec=int(
                    solve_cfg.get(
                        "auto_next_time_base_sec",
                        solve_cfg.get("auto_next_time_sec", 0),
                    )
                ),
                auto_next_time_step_sec=int(
                    solve_cfg.get("auto_next_time_step_sec", 0)
                ),
                auto_next_time_max_sec=int(solve_cfg.get("auto_next_time_max_sec", 0)),
                auto_next_penalty_base=int(
                    solve_cfg.get(
                        "auto_next_penalty_base",
                        solve_cfg.get("auto_next_penalty_threshold", 0),
                    )
                ),
                auto_next_penalty_step=int(solve_cfg.get("auto_next_penalty_step", 0)),
                auto_next_penalty_max=int(solve_cfg.get("auto_next_penalty_max", 0)),
            )
        elif mode == "live_smart":
            self._controller_mode_active = True
            self._controller_pending_restart = False
            self._controller_run_mode = RunMode.LIVE_SMART
            self._controller_run_start_ms = None
            self._controller_first_solution_ms = None
            self._controller_seen_signatures = set()
            self._session_seen_signatures = set()
            self._controller_best_penalty = None
            self._run_controller.start_live_smart(
                base_request=request,
                top_n=int(solve_cfg.get("top_n", self._global_top_n)),
                seed=int(solve_cfg.get("random_seed", 1)),
                auto_next_time_sec=int(solve_cfg.get("auto_next_time_sec", 20)),
                auto_next_time_max_sec=int(
                    solve_cfg.get("auto_next_time_max_sec", 100)
                ),
            )
        else:
            self._controller_run_mode = None
            self._controller_mode_active = False
            self._start_worker(request)

    def _start_worker(self, request: Dict[str, Any]) -> None:
        """Start the worker process (legacy modes)."""
        job_id = str(uuid.uuid4())[:8]
        self._start_worker_process(
            job_id=job_id, request=request, controller_mode=False
        )

    @staticmethod
    def _worker_launch_command() -> tuple[str, List[str]]:
        return worker_launch_command()

    def _ensure_worker_process_running(self) -> bool:
        if self._worker_process is not None:
            try:
                if self._worker_process.state() == QProcess.ProcessState.Running:
                    self._debug_log(
                        f"Worker already running pid={int(self._worker_process.processId())}"
                    )
                    return True
            except RuntimeError:
                self._worker_process = None

        # Clean up any previous process handle.
        self._worker_process = None

        self._debug_log("Starting worker process")
        self._worker_process = QProcess(self)
        self._worker_process.setProcessChannelMode(
            QProcess.ProcessChannelMode.SeparateChannels
        )
        self._worker_process.readyReadStandardOutput.connect(self._on_worker_stdout)
        self._worker_process.readyReadStandardError.connect(self._on_worker_stderr)
        self._worker_process.finished.connect(self._on_worker_process_finished)
        program, args = self._worker_launch_command()
        self._debug_log(f"Launching worker command: {program} {' '.join(args)}")
        self._worker_process.start(program, args)

        if not self._worker_process.waitForStarted(5000):
            self._log("Failed to start worker process")
            QMessageBox.critical(
                self, self.tr("Error"), self.tr("Failed to start worker process")
            )
            self._worker_process = None
            return False

        self._debug_log(f"Worker started pid={int(self._worker_process.processId())}")
        return True

    def _start_worker_job(
        self, *, job_id: str, request: Dict[str, Any], controller_mode: bool
    ) -> None:
        """Start a new job in the existing worker process (preferred for streaming modes)."""
        if not self._ensure_worker_process_running():
            return

        self._cancel_force_stop()

        self._current_job_id = job_id
        self._pending_output = ""
        self._controller_mode_active = bool(controller_mode)
        self._legacy_job_active = not bool(controller_mode)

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

    def _start_worker_process(
        self, *, job_id: str, request: Dict[str, Any], controller_mode: bool
    ) -> None:
        """Start the worker process with an explicit job id."""
        if (
            self._worker_process is not None
            and self._worker_process.state() == QProcess.ProcessState.Running
        ):
            self._debug_log(
                f"Shutting down existing worker pid={int(self._worker_process.processId())} before new process"
            )
            self._shutdown_worker_process()

        self._current_job_id = job_id
        self._pending_output = ""
        self._controller_mode_active = bool(controller_mode)
        self._legacy_job_active = not bool(controller_mode)

        if not controller_mode:
            self._solutions = []
            self._best_score = None

        # Create worker process
        self._worker_process = QProcess(self)
        self._worker_process.setProcessChannelMode(
            QProcess.ProcessChannelMode.SeparateChannels
        )
        self._worker_process.readyReadStandardOutput.connect(self._on_worker_stdout)
        self._worker_process.readyReadStandardError.connect(self._on_worker_stderr)
        self._worker_process.finished.connect(self._on_worker_process_finished)

        # Start the worker
        self._debug_log("Starting worker process (legacy)")
        program, args = self._worker_launch_command()
        self._debug_log(f"Launching worker command: {program} {' '.join(args)}")
        self._worker_process.start(program, args)

        if not self._worker_process.waitForStarted(5000):
            self._log("Failed to start worker process")
            QMessageBox.critical(
                self, self.tr("Error"), self.tr("Failed to start worker process")
            )
            self._worker_process = None
            return
        self._debug_log(f"Worker started pid={int(self._worker_process.processId())}")

        # Send job message
        solve_cfg = request.get("solve") if isinstance(request, dict) else {}
        mode = solve_cfg.get("mode") if isinstance(solve_cfg, dict) else None
        seed = solve_cfg.get("random_seed") if isinstance(solve_cfg, dict) else None
        self._debug_log(
            f"IPC -> JOB job_id={self._current_job_id} pid={int(self._worker_process.processId())} mode={mode} seed={seed}"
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
        self.worker_started.emit()

    def _shutdown_worker_process(self) -> None:
        """Best-effort graceful shutdown of the worker process."""
        self._cancel_force_stop()
        self._legacy_job_active = False
        if self._worker_process is None:
            return
        if self._worker_process.state() != QProcess.ProcessState.Running:
            self._worker_process = None
            return
        self._worker_shutdown_expected = True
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
    def _on_worker_process_finished(
        self, exit_code: int, exit_status: QProcess.ExitStatus
    ) -> None:
        """Handle worker process finished."""
        self._elapsed_timer.stop()
        self._legacy_job_active = False
        shutdown_expected = bool(self._worker_shutdown_expected)
        user_stop_requested = bool(self._user_stop_requested)
        self._worker_shutdown_expected = False
        self._worker_process = None

        self._debug_log(
            f"Worker process finished exit_code={exit_code} exit_status={exit_status}"
        )
        if shutdown_expected:
            self._user_stop_requested = False
            return
        if user_stop_requested:
            self._set_idle_state(final_state="success", status="STOPPED")
            self._user_stop_requested = False
            return
        if exit_status == QProcess.ExitStatus.CrashExit:
            self._log(f"Worker process crashed (exit code: {exit_code})")
            self._set_idle_state(final_state="error", status="CRASHED")
        elif exit_code != 0:
            self._log(f"Worker process exited with code {exit_code}")
            if self._ui_state in {"running", "stopping"}:
                self._set_idle_state(final_state="warning", status="ERROR")

    @Slot()
    def _on_worker_started(self) -> None:
        """Handle worker started."""
        if self._session_start_time is None:
            self._session_start_time = time.monotonic()
            self._set_total_time_value("00:00.00")
        self._set_ui_state("running", note="")
        self._solve_mode_panel.set_running(True)
        self._set_workflow_read_only_for_run(True)
        self._sync_header_solve_actions()
        self._elapsed_timer.start()
        self._log("Solve started")

    @Slot(dict)
    def _on_worker_finished(self, message: Dict[str, Any]) -> None:
        """Handle worker finished."""
        payload = message.get("payload", {})
        status = payload.get("status", "UNKNOWN")
        solution_count = payload.get("solution_count", 0)

        self._log(f"Solve completed: status={status}, solutions={solution_count}")
        self._user_stop_requested = False
        self._legacy_job_active = False
        self._set_idle_state(
            final_state=self._completion_ui_state(status),
            status=status,
        )
        self._shutdown_worker_process()

        # Load final results from artifacts
        self._load_artifacts()
        if self._is_infeasible_status(status):
            self._on_infeasible_solve_detected()

    @Slot(str)
    def _on_worker_error(self, error_message: str) -> None:
        """Handle worker error."""
        self._log(f"Error: {error_message}")
        self._user_stop_requested = False
        self._legacy_job_active = False
        self._set_idle_state(
            final_state="error", status="ERROR", note=str(error_message)
        )
        self._shutdown_worker_process()
        QMessageBox.warning(self, self.tr("Solve Error"), error_message)

    @Slot(dict)
    def _on_solution_received(self, message: Dict[str, Any]) -> None:
        """Handle solution received."""
        payload = message.get("payload", {})
        summary = payload.get("summary", {})
        grid = payload.get("grid")

        if grid:
            self._record_session_signature(payload, payload.get("signature"))
            self._solutions.append(payload)
            score = summary.get("objective_value")
            if score is not None:
                if self._best_score is None or score < self._best_score:
                    self._best_score = score
                    self._update_all_runs_best_score(int(score), run_id=1)
                    self._set_best_score_value(int(score))

            self._set_solutions_value(len(self._solutions))
            self._log(f"Solution #{len(self._solutions)} received (score: {score})")
            if len(self._solutions) == 1:
                self._show_status_message(self.tr("First solution received"), 2200)

    @Slot(dict)
    def _on_progress_received(self, message: Dict[str, Any]) -> None:
        """Handle progress update."""
        stage = message.get("stage", "")
        msg = message.get("msg", "")
        if msg:
            self._debug_log(f"Progress: {stage} - {msg}")

    def _set_idle_state(
        self,
        *,
        final_state: str = "idle",
        status: Optional[Any] = None,
        note: Optional[str] = None,
    ) -> None:
        """Set UI to idle state."""
        self._elapsed_timer.stop()
        if self._session_start_time is not None:
            self._set_total_time_value(
                self._format_duration_value(time.monotonic() - self._session_start_time)
            )
        self._solve_start_time = None
        self._session_start_time = None
        self._user_stop_requested = False
        self._set_elapsed_value("--")
        self._set_workflow_read_only_for_run(False)
        self._solve_mode_panel.set_running(False)
        self._sync_header_solve_actions()
        status_upper = str(status or "").strip().upper()
        if status_upper in {"STOPPED", "CANCELLED"}:
            self._set_phase_value("STOPPED")
        else:
            self._set_phase_value("--")
        self._status_message_override = ""
        if hasattr(self, "_status_message_timer"):
            self._status_message_timer.stop()
        final_mode = None if final_state == "idle" else self._ui_state_mode
        self._set_ui_state(final_state, mode=final_mode, extra=status, note=note)

    @Slot()
    def _update_elapsed_time(self) -> None:
        """Update elapsed time display."""
        if self._solve_start_time is not None:
            now = time.monotonic()
            elapsed = now - self._solve_start_time
            self._set_elapsed_value(self._format_duration_value(elapsed))
            if self._session_start_time is None:
                self._session_start_time = self._solve_start_time
            self._set_total_time_value(
                self._format_duration_value(now - self._session_start_time)
            )

    @Slot()
    def _on_stop_clicked(self) -> None:
        """Handle stop button click."""
        if self._controller_mode_active and self._run_controller.is_running():
            self._log("Stop requested (controller)")
            self._user_stop_requested = True
            self._set_ui_state("stopping", mode=self._controller_run_mode)
            self._controller_pending_restart = False
            self._run_controller.stop()
            return
        if self._worker_process is None or self._current_job_id is None:
            return

        self._log("Stop requested")
        self._user_stop_requested = True
        self._set_ui_state("stopping")
        self._request_stop(job_id=self._current_job_id)

    def _request_stop(self, *, job_id: str) -> None:
        if (
            self._worker_process is None
            or self._worker_process.state() != QProcess.ProcessState.Running
        ):
            self._pending_stop_job_id = job_id
            return
        pid = int(self._worker_process.processId())
        self._debug_log(f"IPC -> STOP job_id={job_id} pid={pid}")
        stop_message = {"type": "STOP", "job_id": job_id}
        message_bytes = (json.dumps(stop_message) + "\n").encode("utf-8")
        self._worker_process.write(message_bytes)
        self._force_stop_target = (job_id, pid)
        timeout_ms = (
            self._FORCE_STOP_RESTART_TIMEOUT_MS
            if self._controller_mode_active and self._controller_pending_restart
            else self._FORCE_STOP_TIMEOUT_MS
        )
        self._force_stop_timer.start(timeout_ms)
        self._debug_log(
            f"Force-stop timer scheduled job_id={job_id} pid={pid} timeout_ms={timeout_ms}"
        )

    @Slot()
    def _on_next_clicked(self) -> None:
        if (
            not self._controller_mode_active
            or self._run_controller.current_mode()
            not in (RunMode.LIVE, RunMode.LIVE_DIVERSIFIED, RunMode.LIVE_SMART)
        ):
            return
        if not self._run_controller.is_running():
            return
        self._log("Next requested")
        self._run_controller.next()

    @Slot(int, int)
    def _on_autonext_set_requested(
        self, auto_next_time_sec: int, auto_next_penalty_threshold: int
    ) -> None:
        if (
            not self._controller_mode_active
            or self._run_controller.current_mode()
            not in (RunMode.LIVE, RunMode.LIVE_DIVERSIFIED, RunMode.LIVE_SMART)
        ):
            return
        if not self._run_controller.is_running():
            return
        self._log(
            f"AutoNext updated: time={int(auto_next_time_sec)}s, penalty≤{int(auto_next_penalty_threshold)}"
        )
        if self._run_controller.current_mode() == RunMode.LIVE_DIVERSIFIED:
            cfg = self._solve_mode_panel.get_live_diversified_autonext_config()
            self._run_controller.update_live_diversified_autonext(
                auto_next_time_base_sec=int(
                    cfg.get("auto_next_time_base_sec", auto_next_time_sec)
                ),
                auto_next_time_step_sec=int(cfg.get("auto_next_time_step_sec", 0)),
                auto_next_time_max_sec=int(cfg.get("auto_next_time_max_sec", 0)),
                auto_next_penalty_base=int(
                    cfg.get("auto_next_penalty_base", auto_next_penalty_threshold)
                ),
                auto_next_penalty_step=int(cfg.get("auto_next_penalty_step", 0)),
                auto_next_penalty_max=int(cfg.get("auto_next_penalty_max", 0)),
            )
            try:
                self._results_panel.apply_live_diversified_autonext_settings(
                    auto_next_time_base_sec=int(
                        cfg.get("auto_next_time_base_sec", auto_next_time_sec)
                    ),
                    auto_next_time_step_sec=int(cfg.get("auto_next_time_step_sec", 0)),
                    auto_next_time_max_sec=int(cfg.get("auto_next_time_max_sec", 0)),
                    auto_next_penalty_base=int(
                        cfg.get("auto_next_penalty_base", auto_next_penalty_threshold)
                    ),
                    auto_next_penalty_step=int(cfg.get("auto_next_penalty_step", 0)),
                    auto_next_penalty_max=int(cfg.get("auto_next_penalty_max", 0)),
                )
            except Exception:
                pass
        elif self._run_controller.current_mode() == RunMode.LIVE_SMART:
            cfg = self._solve_mode_panel.get_live_smart_autonext_config()
            self._run_controller.update_live_smart_autonext(
                auto_next_time_sec=int(
                    cfg.get("auto_next_time_sec", auto_next_time_sec)
                ),
                auto_next_time_max_sec=int(cfg.get("auto_next_time_max_sec", 100)),
            )
        else:
            self._run_controller.update_live_autonext(
                auto_next_time_sec=int(auto_next_time_sec),
                auto_next_penalty_threshold=int(auto_next_penalty_threshold),
            )

    def _cancel_force_stop(self) -> None:
        if self._force_stop_target is not None:
            self._debug_log(
                f"Force-stop timer cancelled target={self._force_stop_target}"
            )
        self._force_stop_target = None
        if hasattr(self, "_force_stop_timer") and self._force_stop_timer.isActive():
            self._force_stop_timer.stop()

    def _on_force_stop_timeout(self) -> None:
        """Force stop the worker if still running for the same (job_id, pid)."""
        target = self._force_stop_target
        self._force_stop_target = None
        if target is None:
            return
        if (
            self._worker_process is None
            or self._worker_process.state() != QProcess.ProcessState.Running
        ):
            self._debug_log(
                f"Force-stop timer fired but worker not running target={target}"
            )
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
            if not open_path_in_file_manager(self._artifacts_dir):
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr("Unable to open artifacts folder."),
                )

    @Slot()
    def _on_application_info_requested(self) -> None:
        self._create_application_info_dialog().exec()

    def _create_application_info_dialog(self) -> QDialog:
        dialog = QDialog(self)
        dialog.setObjectName("appInfoDialog")
        dialog.setWindowTitle(self.tr("About SST Composite Optimizer"))
        dialog.setModal(True)
        dialog.setMinimumWidth(480)

        root = QVBoxLayout(dialog)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(14)

        hero = QFrame()
        hero.setObjectName("appInfoHero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(16, 14, 16, 14)
        hero_layout.setSpacing(4)

        title = QLabel(APP_NAME)
        title.setObjectName("appInfoTitle")
        hero_layout.addWidget(title)

        subtitle = QLabel(
            self.tr("Desktop application for composite laminate optimization.")
        )
        subtitle.setObjectName("appInfoSubtitle")
        subtitle.setWordWrap(True)
        hero_layout.addWidget(subtitle)
        root.addWidget(hero)

        info_panel = QFrame()
        info_panel.setObjectName("appInfoPanel")
        info_layout = QVBoxLayout(info_panel)
        info_layout.setContentsMargins(14, 12, 14, 12)
        info_layout.setSpacing(8)

        self._add_app_info_row(info_layout, self.tr("Version"), APP_VERSION)
        self._add_app_info_row(
            info_layout, self.tr("Update channel"), current_update_platform()
        )
        self._add_app_info_row(
            info_layout, self.tr("Downloads"), self._current_versions_page_url()
        )
        self._add_app_info_row(
            info_layout,
            self.tr("Update manifest"),
            update_manifest_url(current_update_platform()),
        )
        root.addWidget(info_panel)

        credits_panel = QFrame()
        credits_panel.setObjectName("appInfoPanel")
        credits_layout = QVBoxLayout(credits_panel)
        credits_layout.setContentsMargins(14, 12, 14, 12)
        credits_layout.setSpacing(8)

        credits_title = QLabel(self.tr("Credits"))
        credits_title.setObjectName("appInfoSectionTitle")
        credits_layout.addWidget(credits_title)
        self._add_app_info_row(
            credits_layout,
            self.tr("Application developer"),
            "Muhammet Ali YAVUZYİĞİT",
        )
        self._add_app_info_row(
            credits_layout,
            self.tr("Testing and documentation"),
            "Elife Nur KARŞIN",
        )
        root.addWidget(credits_panel)

        note = QLabel(
            self.tr(
                "Update checks read the public release manifest and open the "
                "download page when a newer desktop build is available."
            )
        )
        note.setObjectName("appInfoNote")
        note.setWordWrap(True)
        root.addWidget(note)

        button_row = QHBoxLayout()
        button_row.setContentsMargins(0, 0, 0, 0)
        button_row.setSpacing(8)
        button_row.addStretch()

        close_button = QPushButton(self.tr("Close"))
        close_button.setProperty("role", "secondary")
        close_button.clicked.connect(dialog.reject)
        button_row.addWidget(close_button)

        all_versions_button = QPushButton(self.tr("All Versions"))
        all_versions_button.setProperty("role", "secondary")
        all_versions_button.clicked.connect(
            lambda: self._open_versions_page_from_info_dialog(dialog)
        )
        button_row.addWidget(all_versions_button)

        update_button = QPushButton(self.tr("Check for Updates..."))
        update_button.setProperty("role", "primary")
        update_button.clicked.connect(
            lambda: self._start_update_check_from_info_dialog(dialog)
        )
        button_row.addWidget(update_button)

        root.addLayout(button_row)
        return dialog

    def _add_app_info_row(
        self, layout: QVBoxLayout, label_text: str, value_text: str
    ) -> None:
        row = QFrame()
        row.setObjectName("appInfoRow")
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(12)

        label = QLabel(label_text)
        label.setObjectName("appInfoRowLabel")
        label.setMinimumWidth(112)
        row_layout.addWidget(label, 0)

        value = QLabel(str(value_text))
        value.setObjectName("appInfoRowValue")
        value.setWordWrap(True)
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row_layout.addWidget(value, 1)

        layout.addWidget(row)

    def _current_versions_page_url(self, base_url: str = ALL_VERSIONS_URL) -> str:
        return versions_page_url(current_version=APP_VERSION, base_url=base_url)

    def _open_versions_page_from_info_dialog(self, dialog: QDialog) -> None:
        dialog.accept()
        self._open_update_url(self._current_versions_page_url())

    def _start_update_check_from_info_dialog(self, dialog: QDialog) -> None:
        dialog.accept()
        self._start_update_check(manual=True)

    def _schedule_startup_update_check(self) -> None:
        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            return
        QTimer.singleShot(2500, lambda: self._start_update_check(manual=False))

    def _start_update_check(self, *, manual: bool) -> None:
        if self._update_check_in_progress:
            if manual:
                QMessageBox.information(
                    self,
                    self.tr("Update Check"),
                    self.tr("An update check is already running."),
                )
            return

        self._update_check_in_progress = True
        if hasattr(self, "_check_updates_action"):
            self._check_updates_action.setEnabled(False)
        if manual:
            self._log("Checking for updates...")

        thread = threading.Thread(
            target=self._run_update_check,
            args=(bool(manual),),
            name="sst-update-check",
            daemon=True,
        )
        thread.start()

    def _run_update_check(self, manual: bool) -> None:
        result = check_for_update(current_version=APP_VERSION)
        self.update_check_finished.emit(result, manual)

    @Slot(object, bool)
    def _on_update_check_finished(self, result: object, manual: bool) -> None:
        self._update_check_in_progress = False
        if hasattr(self, "_check_updates_action"):
            self._check_updates_action.setEnabled(True)
        if not isinstance(result, UpdateCheckResult):
            if manual:
                QMessageBox.warning(
                    self,
                    self.tr("Update Check Failed"),
                    self.tr("Unable to read the update check result."),
                )
            return

        if result.manifest_missing:
            self._log(
                f"Update manifest is not published for platform: {result.platform_key}"
            )
            if manual:
                self._show_update_channel_unavailable(result.platform_key)
            return

        if result.error:
            self._log(f"Update check failed: {result.error}")
            if manual:
                QMessageBox.warning(
                    self,
                    self.tr("Update Check Failed"),
                    self.tr("Unable to check for updates.\n\n{error}").format(
                        error=result.error
                    ),
                )
            return

        if result.update_available and result.info is not None:
            self._log(f"Update available: {result.info.version}")
            self._show_update_available(result.info)
            return

        self._log("No updates available.")
        if manual:
            QMessageBox.information(
                self,
                self.tr("No Updates Available"),
                self.tr(
                    "You are already running the latest version ({version})."
                ).format(version=APP_VERSION),
            )

    def _show_update_channel_unavailable(self, platform_key: str) -> None:
        message = QMessageBox(self)
        message.setIcon(QMessageBox.Icon.Information)
        message.setWindowTitle(self.tr("Update Channel Not Available"))
        message.setText(
            self.tr("No update channel has been published for {platform} yet.").format(
                platform=str(platform_key or "unknown")
            )
        )
        message.setInformativeText(
            self.tr("You can open the public downloads page to see available versions.")
        )
        all_versions_button = message.addButton(
            self.tr("All Versions"), QMessageBox.ButtonRole.ActionRole
        )
        message.addButton(self.tr("OK"), QMessageBox.ButtonRole.AcceptRole)
        message.exec()

        if message.clickedButton() is all_versions_button:
            self._open_update_url(self._current_versions_page_url())

    def _show_update_available(self, info: UpdateInfo) -> None:
        message = QMessageBox(self)
        message.setIcon(QMessageBox.Icon.Information)
        message.setWindowTitle(self.tr("Update Available"))
        message.setText(
            self.tr("A new version of SST Composite Optimizer is available.")
        )
        details = [
            self.tr("Current version: {version}").format(version=APP_VERSION),
            self.tr("Latest version: {version}").format(version=info.version),
        ]
        if info.notes:
            details.append("")
            details.append(info.notes)
        message.setInformativeText("\n".join(details))
        download_button = message.addButton(
            self.tr("Download Latest"), QMessageBox.ButtonRole.AcceptRole
        )
        all_versions_button = message.addButton(
            self.tr("All Versions"), QMessageBox.ButtonRole.ActionRole
        )
        message.addButton(self.tr("Later"), QMessageBox.ButtonRole.RejectRole)
        message.exec()

        clicked = message.clickedButton()
        if clicked is download_button:
            self._open_update_url(info.download_url or info.release_url)
        elif clicked is all_versions_button:
            self._open_update_url(
                self._current_versions_page_url(info.all_versions_url)
            )

    def _open_update_url(self, url: str) -> None:
        if not open_url(url):
            QMessageBox.warning(
                self,
                self.tr("Open Link Failed"),
                self.tr("Unable to open the update link."),
            )

    @Slot()
    def _on_about(self) -> None:
        """Show about dialog."""
        QMessageBox.about(
            self,
            self.tr("About SST Composite Optimizer"),
            self.tr(
                "<h3>SST Composite Optimizer</h3>"
                f"<p>Version {APP_VERSION}</p>"
                "<p>A production-ready desktop application for composite laminate optimization.</p>"
                "<p><b>Turkish Aerospace Industries - TUSAŞ</b></p>"
                "<p>This software uses advanced constraint programming to find optimal "
                "stacking sequences for composite laminates while satisfying manufacturing "
                "and design rules.</p>"
            ),
        )

    @staticmethod
    def _is_infeasible_status(status: Any) -> bool:
        return str(status or "").strip().upper() == "INFEASIBLE"

    def _request_stop_for_infeasible_if_needed(self) -> None:
        if self._controller_mode_active:
            self._controller_pending_restart = False
            try:
                if self._run_controller.is_running():
                    self._run_controller.stop()
            except Exception:
                pass
            return
        if (
            self._worker_process is not None
            and self._worker_process.state() == QProcess.ProcessState.Running
            and self._current_job_id is not None
        ):
            self._request_stop(job_id=self._current_job_id)

    def _ask_infeasible_resolution_choice(self) -> Optional[str]:
        dialog = QMessageBox(self)
        polish_window_surface(dialog)
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setWindowTitle(self.tr("Infeasible Result"))
        dialog.setText(
            self.tr(
                "The current model is infeasible.\n\n"
                "Do you want to relax rules or relax counts?"
            )
        )
        dialog.setInformativeText(
            self.tr(
                "Rule relaxation runs the existing infeasibility analysis. "
                "Count relaxation starts Layout Advisor and streams feasible count suggestions."
            )
        )
        rules_button = dialog.addButton(
            self.tr("Relax Rules"), QMessageBox.ButtonRole.AcceptRole
        )
        layout_button = dialog.addButton(
            self.tr("Relax Counts"), QMessageBox.ButtonRole.ActionRole
        )
        cancel_button = dialog.addButton(QMessageBox.StandardButton.Cancel)
        if rules_button is not None:
            rules_button.setProperty("role", "primary")
        if layout_button is not None:
            layout_button.setProperty("role", "info")
        if cancel_button is not None:
            cancel_button.setProperty("role", "secondary")
        dialog.exec()
        clicked = dialog.clickedButton()
        if clicked == rules_button:
            return "rules"
        if clicked == layout_button:
            return "layout"
        return None

    def _on_infeasible_solve_detected(self) -> None:
        self._set_ui_state("infeasible", extra="INFEASIBLE")
        self._request_stop_for_infeasible_if_needed()
        self._go_to_step(int(WorkflowStep.RULES), source="infeasible")
        choice = self._ask_infeasible_resolution_choice()
        if choice == "rules":
            self._open_test_lab_dialog(
                auto_start_step=TestStepId.INFEASIBILITY_ANALYSIS
            )
        elif choice == "layout":
            self._open_test_lab_dialog(auto_start_step=TestStepId.LAYOUT_ADVISOR)

    def _persist_solve_config_to_settings(self) -> None:
        try:
            solve_cfg = self._solve_mode_panel.get_solve_config()
            normalized_cfg = self._clone_json_payload(solve_cfg)
            if not normalized_cfg:
                return
            encoded = json.dumps(normalized_cfg, ensure_ascii=False)
            self._set_persistent_value(SOLVE_LAST_CONFIG_SETTINGS_KEY, encoded)
        except Exception:
            return

    def _restore_solve_config_from_settings(self) -> None:
        raw_value = self._settings.value(SOLVE_LAST_CONFIG_SETTINGS_KEY, "")
        config: Dict[str, Any] = {}

        if isinstance(raw_value, dict):
            config = self._clone_json_payload(raw_value)
        elif isinstance(raw_value, str):
            raw_text = raw_value.strip()
            if raw_text:
                try:
                    parsed = json.loads(raw_text)
                    if isinstance(parsed, dict):
                        config = parsed
                except Exception:
                    config = {}
        if not config:
            return
        try:
            self._solve_mode_panel.set_solve_config(config, emit_changed=False)
        except Exception:
            return

    def closeEvent(self, event) -> None:
        """Handle window close."""
        has_running_worker_process = (
            self._worker_process is not None
            and self._worker_process.state() == QProcess.ProcessState.Running
        )
        if self._is_solve_running():
            if not has_running_worker_process:
                self._persist_solve_config_to_settings()
                self._dispose_test_lab_dialog()
                event.accept()
                return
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
            if has_running_worker_process:
                self._force_stop_target = (
                    self._current_job_id or "",
                    int(self._worker_process.processId()),
                )
                self._on_force_stop_timeout()
        elif has_running_worker_process:
            self._shutdown_worker_process()

        self._persist_solve_config_to_settings()
        self._dispose_test_lab_dialog()
        event.accept()
