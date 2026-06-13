"""Test Lab dialog with pipeline-based rule checks and recommendations."""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QSizePolicy,
)

from sst.ui.adaptive import ViewportClass, measure_viewport, vertical_split_sizes
from sst.ui.panels.rule_panel import ABSOLUTE_RULE_WEIGHT_MAX
from sst.ui.test_pipeline.controller import TestPipelineController
from sst.ui.test_pipeline.types import StepResult, StepStatus, TestStepId
from sst.ui.theme import polish_window_surface


_STEP_ORDER: List[TestStepId] = [
    TestStepId.STATIC_CONSISTENCY,
    TestStepId.FEASIBILITY_PROBE,
    TestStepId.INFEASIBILITY_ANALYSIS,
    TestStepId.LAYOUT_ADVISOR,
    TestStepId.WEIGHT_ADVISOR,
]


class _ClickableFrame(QFrame):
    clicked = Signal()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class TestPipelineDialog(QDialog):
    """Standalone Test Lab dialog backed by a dedicated worker controller."""

    def __init__(
        self,
        *,
        request_builder: Optional[Callable[[], Dict[str, Any]]] = None,
        apply_recommendations_handler: Optional[
            Callable[[List[Dict[str, Any]]], bool]
        ] = None,
        apply_layout_suggestion_handler: Optional[
            Callable[[Dict[str, Any]], bool]
        ] = None,
        disable_rules_handler: Optional[Callable[[List[str]], bool]] = None,
        rule_weight_max: int = ABSOLUTE_RULE_WEIGHT_MAX,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        polish_window_surface(self)
        self._request_builder = request_builder
        self._apply_recommendations_handler = apply_recommendations_handler
        self._apply_layout_suggestion_handler = apply_layout_suggestion_handler
        self._disable_rules_handler = disable_rules_handler
        self._manual_request: Dict[str, Any] = {}
        self._controller = TestPipelineController(self)
        self._controller.set_rule_weight_max(int(rule_weight_max))
        self._running = False
        self._last_recommendations: List[Dict[str, Any]] = []
        self._recommendation_mode: str = "none"
        self._step_last_status: Dict[TestStepId, StepStatus] = {}
        self._step_last_is_final: Dict[TestStepId, bool] = {}
        self._focused_step: TestStepId = TestStepId.STATIC_CONSISTENCY
        self._follow_live_updates: bool = True
        self._log_visible: bool = True
        self._analysis_entries: List[Dict[str, Any]] = []

        self._step_cards: Dict[TestStepId, QFrame] = {}
        self._step_badge_labels: Dict[TestStepId, QLabel] = {}
        self._step_title_labels: Dict[TestStepId, QLabel] = {}
        self._step_status_labels: Dict[TestStepId, QLabel] = {}
        self._step_summary_labels: Dict[TestStepId, QLabel] = {}
        self._step_run_buttons: Dict[TestStepId, QPushButton] = {}
        self._apply_recommendations_button: Optional[QPushButton] = None
        self._recommendation_detail_text: Optional[QPlainTextEdit] = None
        self._step_scroll_area: Optional[QScrollArea] = None
        self._title_label: Optional[QLabel] = None
        self._balance_override_label: Optional[QLabel] = None
        self._orientation_override_label: Optional[QLabel] = None
        self._active_step_title_label: Optional[QLabel] = None
        self._active_step_status_label: Optional[QLabel] = None
        self._active_step_summary_label: Optional[QLabel] = None
        self._workspace_placeholder_title_label: Optional[QLabel] = None
        self._workspace_placeholder_body_label: Optional[QLabel] = None
        self._workspace_placeholder: Optional[QFrame] = None
        self._primary_stack: Optional[QStackedWidget] = None
        self._content_splitter: Optional[QSplitter] = None
        self._recommendations_splitter: Optional[QSplitter] = None
        self._analysis_splitter: Optional[QSplitter] = None
        self._analysis_flow_item_counter = 0
        self._step_progress_text: Dict[TestStepId, str] = {}
        self._analysis_stage_total: int = 0
        self._log_toggle_button: Optional[QPushButton] = None
        self._analysis_detail_text: Optional[QPlainTextEdit] = None
        self._disable_rules_button: Optional[QPushButton] = None
        self._balance_override_combo: Optional[QComboBox] = None
        self._orientation_override_combo: Optional[QComboBox] = None
        self._header_frame: Optional[QFrame] = None
        self._header_status_label: Optional[QLabel] = None
        self._header_progress: Optional[QProgressBar] = None
        self._header_run_state: str = "idle"

        self._setup_ui()
        self._connect_signals()
        self._reset_step_states()
        self._refresh_controls()

    def _setup_ui(self) -> None:
        self.setWindowTitle(self.tr("Test Lab"))
        self.setMinimumSize(700, 500)
        self.resize(1220, 760)
        self.setModal(False)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(10)

        header_frame = QFrame()
        header_frame.setObjectName("testLabHeader")
        header_frame.setProperty("role", "rule-card")
        header_frame.setProperty("runState", "idle")
        self._header_frame = header_frame
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(14, 12, 14, 12)
        header_layout.setSpacing(8)

        header_top = QHBoxLayout()
        header_top.setContentsMargins(0, 0, 0, 0)
        header_top.setSpacing(12)

        title_column = QVBoxLayout()
        title_column.setContentsMargins(0, 0, 0, 0)
        title_column.setSpacing(4)

        self._title_label = QLabel()
        self._title_label.setProperty("variant", "value")
        title_column.addWidget(self._title_label)

        self._description_label = QLabel()
        self._description_label.setWordWrap(True)
        self._description_label.setProperty("variant", "muted")
        title_column.addWidget(self._description_label)
        header_top.addLayout(title_column, 1)

        controls_row = QHBoxLayout()
        controls_row.setContentsMargins(0, 0, 0, 0)
        controls_row.setSpacing(8)
        self._depth_label = QLabel()
        controls_row.addWidget(self._depth_label)

        self._depth_combo = QComboBox()
        self._depth_combo.addItem(self.tr("Fast"), "FAST")
        self._depth_combo.addItem(self.tr("Deep"), "DEEP")
        controls_row.addWidget(self._depth_combo)

        self._balance_override_label = QLabel()
        controls_row.addWidget(self._balance_override_label)

        self._balance_override_combo = QComboBox()
        self._balance_override_combo.addItem(self.tr("None"), "none")
        self._balance_override_combo.addItem(self.tr("Soft"), "soft")
        self._balance_override_combo.addItem(self.tr("Hard"), "hard")
        controls_row.addWidget(self._balance_override_combo)

        self._orientation_override_label = QLabel()
        controls_row.addWidget(self._orientation_override_label)

        self._orientation_override_combo = QComboBox()
        self._orientation_override_combo.addItem(self.tr("None"), "none")
        self._orientation_override_combo.addItem(self.tr("Soft"), "soft")
        self._orientation_override_combo.addItem(self.tr("Hard"), "hard")
        controls_row.addWidget(self._orientation_override_combo)

        self._run_all_button = QPushButton()
        self._run_all_button.setProperty("role", "primary")
        self._run_all_button.setProperty("compactAction", True)
        self._run_all_button.clicked.connect(self._on_run_all_clicked)
        controls_row.addWidget(self._run_all_button)

        self._stop_button = QPushButton()
        self._stop_button.setProperty("role", "danger")
        self._stop_button.setProperty("compactAction", True)
        self._stop_button.clicked.connect(self._on_stop_clicked)
        controls_row.addWidget(self._stop_button)

        self._log_toggle_button = QPushButton()
        self._log_toggle_button.setCheckable(True)
        self._log_toggle_button.setChecked(True)
        self._log_toggle_button.setProperty("role", "secondary")
        self._log_toggle_button.setProperty("compactAction", True)
        self._log_toggle_button.clicked.connect(self._on_log_toggle_clicked)
        controls_row.addWidget(self._log_toggle_button)

        header_top.addLayout(controls_row, 0)
        header_layout.addLayout(header_top)

        header_metrics = QHBoxLayout()
        header_metrics.setContentsMargins(0, 0, 0, 0)
        header_metrics.setSpacing(8)
        self._first_solution_label = QLabel()
        self._first_solution_label.setProperty("variant", "metric")
        header_metrics.addWidget(self._first_solution_label, 0)
        self._header_status_label = QLabel()
        self._header_status_label.setObjectName("testLabStatusLabel")
        self._header_status_label.setProperty("variant", "metric")
        header_metrics.addWidget(self._header_status_label, 0)
        header_metrics.addStretch(1)
        header_layout.addLayout(header_metrics)

        self._header_progress = QProgressBar()
        self._header_progress.setObjectName("testLabRunProgress")
        self._header_progress.setProperty("runState", "idle")
        self._header_progress.setTextVisible(False)
        self._header_progress.setFixedHeight(4)
        self._header_progress.setRange(0, 100)
        self._header_progress.setValue(0)
        self._header_progress.setVisible(False)
        header_layout.addWidget(self._header_progress)
        root.addWidget(header_frame)

        self._pipeline_group = QGroupBox()
        pipeline_layout = QVBoxLayout(self._pipeline_group)
        pipeline_layout.setContentsMargins(10, 10, 10, 10)
        pipeline_layout.setSpacing(8)

        self._step_scroll_area = QScrollArea()
        self._step_scroll_area.setWidgetResizable(True)
        self._step_scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._step_scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._step_scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        step_strip = QWidget()
        step_layout = QHBoxLayout(step_strip)
        step_layout.setContentsMargins(0, 0, 0, 0)
        step_layout.setSpacing(10)

        for step_id in _STEP_ORDER:
            section = _ClickableFrame()
            section.setProperty("role", "rule-card")
            section.setCursor(Qt.CursorShape.PointingHandCursor)
            section.setMinimumWidth(200)
            section.setMaximumWidth(250)
            section.clicked.connect(lambda sid=step_id: self._on_step_card_clicked(sid))
            section_layout = QVBoxLayout(section)
            section_layout.setContentsMargins(12, 12, 12, 12)
            section_layout.setSpacing(8)
            self._step_cards[step_id] = section

            header_row = QHBoxLayout()
            header_row.setContentsMargins(0, 0, 0, 0)
            header_row.setSpacing(8)

            badge_label = QLabel()
            badge_label.setProperty("variant", "metric")
            badge_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge_label.setMinimumWidth(28)
            badge_label.setMaximumWidth(32)
            header_row.addWidget(badge_label, 0)
            self._step_badge_labels[step_id] = badge_label

            status_label = QLabel()
            status_label.setProperty("variant", "metric")
            status_label.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            header_row.addWidget(status_label, 1)
            self._step_status_labels[step_id] = status_label
            section_layout.addLayout(header_row)

            title_label = QLabel()
            title_label.setWordWrap(True)
            title_label.setProperty("variant", "value")
            section_layout.addWidget(title_label)
            self._step_title_labels[step_id] = title_label

            summary_label = QLabel()
            summary_label.setWordWrap(True)
            summary_label.setProperty("variant", "muted")
            summary_label.setMinimumHeight(36)
            section_layout.addWidget(summary_label)
            self._step_summary_labels[step_id] = summary_label

            run_button = QPushButton()
            run_button.setProperty("role", "info")
            run_button.setProperty("compactAction", True)
            run_button.clicked.connect(
                lambda _checked=False, sid=step_id: self._on_run_step_clicked(sid)
            )
            section_layout.addWidget(run_button)
            self._step_run_buttons[step_id] = run_button

            step_layout.addWidget(section)

        step_layout.addStretch(1)
        self._step_scroll_area.setWidget(step_strip)
        pipeline_layout.addWidget(self._step_scroll_area)

        active_frame = QFrame()
        active_frame.setProperty("role", "rule-card")
        active_layout = QVBoxLayout(active_frame)
        active_layout.setContentsMargins(12, 12, 12, 12)
        active_layout.setSpacing(6)

        active_header = QHBoxLayout()
        active_header.setContentsMargins(0, 0, 0, 0)
        active_header.setSpacing(8)
        self._active_step_title_label = QLabel()
        self._active_step_title_label.setProperty("variant", "value")
        self._active_step_title_label.setWordWrap(True)
        active_header.addWidget(self._active_step_title_label, 1)

        self._active_step_status_label = QLabel()
        self._active_step_status_label.setProperty("variant", "metric")
        self._active_step_status_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        active_header.addWidget(self._active_step_status_label, 0)
        active_layout.addLayout(active_header)

        self._active_step_summary_label = QLabel()
        self._active_step_summary_label.setProperty("variant", "muted")
        self._active_step_summary_label.setWordWrap(True)
        active_layout.addWidget(self._active_step_summary_label)
        pipeline_layout.addWidget(active_frame)
        root.addWidget(self._pipeline_group)

        self._workspace_placeholder = QFrame()
        self._workspace_placeholder.setProperty("role", "rule-card")
        placeholder_layout = QVBoxLayout(self._workspace_placeholder)
        placeholder_layout.setContentsMargins(12, 12, 12, 12)
        placeholder_layout.setSpacing(8)
        self._workspace_placeholder_title_label = QLabel()
        self._workspace_placeholder_title_label.setProperty("variant", "value")
        self._workspace_placeholder_title_label.setWordWrap(True)
        placeholder_layout.addWidget(self._workspace_placeholder_title_label)
        self._workspace_placeholder_body_label = QLabel()
        self._workspace_placeholder_body_label.setProperty("variant", "muted")
        self._workspace_placeholder_body_label.setWordWrap(True)
        placeholder_layout.addWidget(self._workspace_placeholder_body_label)
        placeholder_layout.addStretch(1)

        self._analysis_flow_group = QGroupBox()
        flow_layout = QVBoxLayout(self._analysis_flow_group)
        flow_layout.setContentsMargins(8, 8, 8, 8)
        self._analysis_splitter = QSplitter(Qt.Orientation.Horizontal)
        self._analysis_splitter.setChildrenCollapsible(False)

        analysis_table_frame = QFrame()
        analysis_table_frame.setProperty("role", "rule-card")
        analysis_table_layout = QVBoxLayout(analysis_table_frame)
        analysis_table_layout.setContentsMargins(10, 10, 10, 10)
        analysis_table_layout.setSpacing(8)

        self._analysis_flow_table = QTableWidget(0, 2)
        self._analysis_flow_table.setHorizontalHeaderLabels(
            [
                self.tr("Stage"),
                self.tr("Resolved By Disabling"),
            ]
        )
        self._analysis_flow_table.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._analysis_flow_table.horizontalHeader().setStretchLastSection(True)
        self._analysis_flow_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._analysis_flow_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self._analysis_flow_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self._analysis_flow_table.verticalHeader().setVisible(False)
        self._analysis_flow_table.setAlternatingRowColors(True)
        self._analysis_flow_table.itemSelectionChanged.connect(
            self._on_analysis_selection_changed
        )
        analysis_table_layout.addWidget(self._analysis_flow_table)
        self._analysis_splitter.addWidget(analysis_table_frame)

        analysis_detail_frame = QFrame()
        analysis_detail_frame.setProperty("role", "rule-card")
        analysis_detail_layout = QVBoxLayout(analysis_detail_frame)
        analysis_detail_layout.setContentsMargins(10, 10, 10, 10)
        analysis_detail_layout.setSpacing(8)

        analysis_detail_title = QLabel()
        analysis_detail_title.setProperty("variant", "value")
        analysis_detail_title.setText(self.tr("Selected Rule Set"))
        analysis_detail_layout.addWidget(analysis_detail_title)

        self._analysis_detail_text = QPlainTextEdit()
        self._analysis_detail_text.setReadOnly(True)
        self._analysis_detail_text.setMaximumBlockCount(250)
        self._analysis_detail_text.setPlaceholderText(
            self.tr(
                "Select a rule set to review the detected conflict and disable it directly."
            )
        )
        analysis_detail_layout.addWidget(self._analysis_detail_text, 1)

        analysis_actions = QHBoxLayout()
        analysis_actions.setContentsMargins(0, 0, 0, 0)
        analysis_actions.setSpacing(8)
        analysis_actions.addStretch(1)
        self._disable_rules_button = QPushButton()
        self._disable_rules_button.setProperty("role", "danger")
        self._disable_rules_button.clicked.connect(
            self._on_disable_selected_rules_clicked
        )
        analysis_actions.addWidget(self._disable_rules_button)
        analysis_detail_layout.addLayout(analysis_actions)
        self._analysis_splitter.addWidget(analysis_detail_frame)
        self._analysis_splitter.setStretchFactor(0, 6)
        self._analysis_splitter.setStretchFactor(1, 5)
        flow_layout.addWidget(self._analysis_splitter)

        self._log_group = QGroupBox()
        log_layout = QVBoxLayout(self._log_group)
        log_layout.setContentsMargins(8, 8, 8, 8)
        self._log_text = QPlainTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumBlockCount(1200)
        log_layout.addWidget(self._log_text)

        self._recommendations_group = QGroupBox()
        rec_layout = QVBoxLayout(self._recommendations_group)
        rec_layout.setContentsMargins(8, 8, 8, 8)
        self._recommendations_splitter = QSplitter(Qt.Orientation.Horizontal)
        self._recommendations_splitter.setChildrenCollapsible(False)

        recommendation_table_frame = QFrame()
        recommendation_table_frame.setProperty("role", "rule-card")
        recommendation_table_layout = QVBoxLayout(recommendation_table_frame)
        recommendation_table_layout.setContentsMargins(10, 10, 10, 10)
        recommendation_table_layout.setSpacing(8)
        self._recommendations_table = QTableWidget(0, 6)
        self._recommendations_table.setHorizontalHeaderLabels(
            self._weight_recommendation_headers()
        )
        self._recommendations_table.horizontalHeader().setStretchLastSection(True)
        self._recommendations_table.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._recommendations_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._recommendations_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self._recommendations_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self._recommendations_table.verticalHeader().setVisible(False)
        self._recommendations_table.setAlternatingRowColors(True)
        self._recommendations_table.itemSelectionChanged.connect(
            self._on_recommendation_selection_changed
        )
        recommendation_table_layout.addWidget(self._recommendations_table)
        self._recommendations_splitter.addWidget(recommendation_table_frame)

        recommendation_detail_frame = QFrame()
        recommendation_detail_frame.setProperty("role", "rule-card")
        recommendation_detail_layout = QVBoxLayout(recommendation_detail_frame)
        recommendation_detail_layout.setContentsMargins(10, 10, 10, 10)
        recommendation_detail_layout.setSpacing(8)

        recommendation_detail_title = QLabel()
        recommendation_detail_title.setProperty("variant", "value")
        recommendation_detail_title.setText(self.tr("Selected Recommendation"))
        recommendation_detail_layout.addWidget(recommendation_detail_title)

        self._recommendation_detail_text = QPlainTextEdit()
        self._recommendation_detail_text.setReadOnly(True)
        self._recommendation_detail_text.setMaximumBlockCount(200)
        self._recommendation_detail_text.setPlaceholderText(
            self.tr("Select a recommendation to inspect details.")
        )
        recommendation_detail_layout.addWidget(self._recommendation_detail_text, 1)

        rec_actions = QHBoxLayout()
        rec_actions.setContentsMargins(0, 0, 0, 0)
        rec_actions.setSpacing(8)
        rec_actions.addStretch(1)
        self._apply_recommendations_button = QPushButton()
        self._apply_recommendations_button.setProperty("role", "primary")
        self._apply_recommendations_button.clicked.connect(
            self._on_apply_recommendations_clicked
        )
        rec_actions.addWidget(self._apply_recommendations_button)
        recommendation_detail_layout.addLayout(rec_actions)
        self._recommendations_splitter.addWidget(recommendation_detail_frame)
        self._recommendations_splitter.setStretchFactor(0, 6)
        self._recommendations_splitter.setStretchFactor(1, 5)
        rec_layout.addWidget(self._recommendations_splitter)

        self._primary_stack = QStackedWidget()
        self._primary_stack.addWidget(self._workspace_placeholder)
        self._primary_stack.addWidget(self._analysis_flow_group)
        self._primary_stack.addWidget(self._recommendations_group)

        self._content_splitter = QSplitter(Qt.Orientation.Horizontal)
        self._content_splitter.setChildrenCollapsible(False)
        self._content_splitter.addWidget(self._primary_stack)
        self._content_splitter.addWidget(self._log_group)
        self._content_splitter.setStretchFactor(0, 5)
        self._content_splitter.setStretchFactor(1, 6)
        root.addWidget(self._content_splitter, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)
        buttons.accepted.connect(self.close)
        root.addWidget(buttons)

        self.retranslate_ui()

    def _connect_signals(self) -> None:
        self._controller.step_result.connect(self._on_step_result)
        self._controller.log_message.connect(self._append_log)
        self._controller.analysis_progress.connect(self._on_analysis_progress)
        self._controller.first_solution_time_changed.connect(
            self._on_first_solution_time_changed
        )
        self._controller.recommendations_changed.connect(
            self._on_recommendations_changed
        )
        self._controller.run_all_finished.connect(self._on_run_all_finished)
        self._controller.running_changed.connect(self._on_running_changed)

    def retranslate_ui(self) -> None:
        self.setWindowTitle(self.tr("Test Lab"))
        if self._title_label is not None:
            self._title_label.setText(self.tr("Test Lab"))
        self._description_label.setText(
            self.tr(
                "A responsive diagnostic workspace for feasibility checks, infeasibility tracing, and guided recovery actions."
            )
        )
        self._depth_label.setText(self.tr("Depth:"))
        self._depth_combo.setItemText(0, self.tr("Fast"))
        self._depth_combo.setItemText(1, self.tr("Deep"))
        if self._balance_override_label is not None:
            self._balance_override_label.setText(self.tr("Balance:"))
        if self._balance_override_combo is not None:
            self._balance_override_combo.setItemText(0, self.tr("None"))
            self._balance_override_combo.setItemText(1, self.tr("Soft"))
            self._balance_override_combo.setItemText(2, self.tr("Hard"))
        if self._orientation_override_label is not None:
            self._orientation_override_label.setText(self.tr("Orientation %:"))
        if self._orientation_override_combo is not None:
            self._orientation_override_combo.setItemText(0, self.tr("None"))
            self._orientation_override_combo.setItemText(1, self.tr("Soft"))
            self._orientation_override_combo.setItemText(2, self.tr("Hard"))
        self._update_header_run_state()
        self._run_all_button.setText(self.tr("Run All"))
        self._stop_button.setText(self.tr("Stop"))
        self._pipeline_group.setTitle(self.tr("Pipeline"))
        self._analysis_flow_group.setTitle(self.tr("Infeasibility Analysis"))
        self._analysis_flow_table.setHorizontalHeaderLabels(
            [
                self.tr("Stage"),
                self.tr("Resolved By Disabling"),
            ]
        )
        self._log_group.setTitle(self.tr("Activity Log"))
        self._recommendations_group.setTitle(self.tr("Recommendations"))
        self._apply_recommendations_table_headers()
        self._update_apply_button_text()
        self._update_log_toggle_text()
        if self._disable_rules_button is not None:
            self._disable_rules_button.setText(self.tr("Disable Selected Rules"))
        if (
            self._recommendation_detail_text is not None
            and not self._recommendation_detail_text.toPlainText().strip()
        ):
            self._recommendation_detail_text.setPlaceholderText(
                self.tr("Select a recommendation to inspect details.")
            )
        if (
            self._analysis_detail_text is not None
            and not self._analysis_detail_text.toPlainText().strip()
        ):
            self._analysis_detail_text.setPlaceholderText(
                self.tr(
                    "Select a rule set to review the detected conflict and disable it directly."
                )
            )
        self._set_first_solution_label(None)

        self._step_title_labels[TestStepId.STATIC_CONSISTENCY].setText(
            self.tr("Static Consistency Check")
        )
        self._step_title_labels[TestStepId.FEASIBILITY_PROBE].setText(
            self.tr("Feasibility Probe")
        )
        self._step_title_labels[TestStepId.INFEASIBILITY_ANALYSIS].setText(
            self.tr("Infeasibility Analysis")
        )
        self._step_title_labels[TestStepId.LAYOUT_ADVISOR].setText(
            self.tr("Layout Advisor")
        )
        self._step_title_labels[TestStepId.WEIGHT_ADVISOR].setText(
            self.tr("Soft Weight Advisor")
        )

        badge_map = {
            TestStepId.STATIC_CONSISTENCY: "A",
            TestStepId.FEASIBILITY_PROBE: "B",
            TestStepId.INFEASIBILITY_ANALYSIS: "C",
            TestStepId.LAYOUT_ADVISOR: "D",
            TestStepId.WEIGHT_ADVISOR: "E",
        }
        for step_id, label in self._step_badge_labels.items():
            label.setText(badge_map.get(step_id, "?"))

        for step_id in _STEP_ORDER:
            status = self._step_last_status.get(step_id, StepStatus.IDLE)
            is_final = self._step_last_is_final.get(step_id, True)
            self._update_step_button(step_id, status=status, is_final=is_final)
            if not self._step_summary_labels[step_id].text().strip():
                self._step_summary_labels[step_id].setText(self.tr("Not started."))
        self._update_active_step_panel()
        self._apply_workspace_layout(force=True)
        self._refresh_controls()

    def changeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate_ui()
        super().changeEvent(event)

    def set_request(self, request: Dict[str, Any]) -> None:
        self._manual_request = self._with_test_lab_overrides(request)
        self._controller.set_request(self._manual_request)

    def set_rule_weight_max(self, maximum: int) -> None:
        self._controller.set_rule_weight_max(int(maximum))

    def shutdown(self) -> None:
        self._controller.shutdown()

    @staticmethod
    def _clone_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            encoded = json.dumps(payload, ensure_ascii=False)
            decoded = json.loads(encoded)
            return decoded if isinstance(decoded, dict) else {}
        except Exception:
            return {}

    def _depth_mode(self) -> str:
        return str(self._depth_combo.currentData() or "FAST")

    def _balance_override_mode(self) -> str:
        combo = self._balance_override_combo
        return str(combo.currentData() or "none") if combo is not None else "none"

    def _orientation_override_mode(self) -> str:
        combo = self._orientation_override_combo
        return str(combo.currentData() or "none") if combo is not None else "none"

    def _with_test_lab_overrides(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        cloned = self._clone_payload(payload)
        overrides = cloned.get("test_lab_overrides")
        if not isinstance(overrides, dict):
            overrides = {}
        else:
            overrides = dict(overrides)
        overrides["balance_mode"] = self._balance_override_mode()
        overrides["orientation_percentage_mode"] = self._orientation_override_mode()
        cloned["test_lab_overrides"] = overrides
        return cloned

    def _collect_request_snapshot(self) -> Optional[Dict[str, Any]]:
        if callable(self._request_builder):
            try:
                payload = self._request_builder()
            except Exception as exc:
                self._append_log(
                    self.tr(
                        "Failed to collect latest panel/rule state: {error}"
                    ).format(error=str(exc))
                )
                return None
            if not isinstance(payload, dict):
                self._append_log(self.tr("Request builder returned invalid payload."))
                return None
            cloned = self._with_test_lab_overrides(payload)
            self._manual_request = cloned
            self._controller.set_request(cloned)
            return cloned

        if not self._manual_request:
            self._append_log(self.tr("No request available."))
            return None

        cloned = self._with_test_lab_overrides(self._manual_request)
        self._controller.set_request(cloned)
        return cloned

    def _reset_step_states(self) -> None:
        self._step_progress_text = {}
        self._analysis_stage_total = 0
        for step_id in _STEP_ORDER:
            self._update_step_row(
                step_id,
                StepStatus.IDLE,
                self.tr("Not started."),
                is_final=True,
            )
        self._reset_analysis_flow_table()
        self._set_focus_step(TestStepId.STATIC_CONSISTENCY)

    def _weight_recommendation_headers(self) -> List[str]:
        return [
            self.tr("Rule"),
            self.tr("Current"),
            self.tr("Suggested"),
            self.tr("Impact"),
            self.tr("Confidence"),
            self.tr("Reason"),
        ]

    def _layout_recommendation_headers(self) -> List[str]:
        return [
            self.tr("Suggestion"),
            self.tr("Deviation"),
            self.tr("Changed Panels"),
            self.tr("Balance"),
            self.tr("Orientation"),
            self.tr("Summary"),
        ]

    def _apply_recommendations_table_headers(self) -> None:
        if self._recommendations_table is None:
            return
        if self._recommendation_mode == "layout":
            self._recommendations_table.setHorizontalHeaderLabels(
                self._layout_recommendation_headers()
            )
        else:
            self._recommendations_table.setHorizontalHeaderLabels(
                self._weight_recommendation_headers()
            )

    def _update_apply_button_text(self) -> None:
        if self._apply_recommendations_button is None:
            return
        if self._recommendation_mode == "layout":
            self._apply_recommendations_button.setText(self.tr("Apply Selected Counts"))
            return
        self._apply_recommendations_button.setText(self.tr("Apply Recommended Weights"))

    def _update_log_toggle_text(self) -> None:
        if self._log_toggle_button is None:
            return
        self._log_toggle_button.blockSignals(True)
        self._log_toggle_button.setChecked(bool(self._log_visible))
        self._log_toggle_button.setText(
            self.tr("Hide Log") if self._log_visible else self.tr("Show Log")
        )
        self._log_toggle_button.blockSignals(False)

    @staticmethod
    def _polish_widget(widget: Optional[QWidget]) -> None:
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

    def _header_state_label(self, state: str) -> str:
        value = str(state or "idle").strip().lower()
        if value == "running":
            return self.tr("RUNNING")
        if value == "success":
            return self.tr("DONE")
        if value == "warning":
            return self.tr("WARNING")
        if value == "error":
            return self.tr("ERROR")
        if value == "stopped":
            return self.tr("STOPPED")
        return self.tr("READY")

    def _resolve_header_run_state(self) -> str:
        if bool(self._running or self._controller.is_busy()):
            return "running"
        statuses = list(self._step_last_status.values())
        if any(status == StepStatus.ERROR for status in statuses):
            return "error"
        if any(status == StepStatus.WARNING for status in statuses):
            return "warning"
        if any(status == StepStatus.STOPPED for status in statuses):
            return "stopped"
        if any(status == StepStatus.SUCCESS for status in statuses):
            return "success"
        return "idle"

    def _update_header_run_state(self) -> None:
        state = self._resolve_header_run_state()
        self._header_run_state = state
        if self._header_status_label is not None:
            self._header_status_label.setText(
                self.tr("Status: {status}").format(
                    status=self._header_state_label(state)
                )
            )
        if self._header_frame is not None:
            changed = self._set_dynamic_property(self._header_frame, "runState", state)
            if changed:
                self._polish_widget(self._header_frame)
        if self._header_progress is not None:
            progress_changed = self._set_dynamic_property(
                self._header_progress, "runState", state
            )
            if state == "running":
                self._header_progress.setVisible(True)
                self._header_progress.setRange(0, 0)
            elif state in {"success", "warning", "error", "stopped"}:
                self._header_progress.setVisible(True)
                self._header_progress.setRange(0, 100)
                self._header_progress.setValue(100)
            else:
                self._header_progress.setVisible(False)
                self._header_progress.setRange(0, 100)
                self._header_progress.setValue(0)
            if progress_changed:
                self._polish_widget(self._header_progress)

    def _workspace_intro_for_step(self, step_id: TestStepId) -> tuple[str, str]:
        if step_id == TestStepId.STATIC_CONSISTENCY:
            return (
                self.tr("Static guardrail"),
                self.tr(
                    "Use the log to confirm request parsing, hard conflicts, and quick setup issues before any expensive solve begins."
                ),
            )
        if step_id == TestStepId.FEASIBILITY_PROBE:
            return (
                self.tr("First-solution workspace"),
                self.tr(
                    "This view prioritizes the solver log and first-solution timing. As soon as a feasible solution appears, the probe stops automatically."
                ),
            )
        if step_id == TestStepId.INFEASIBILITY_ANALYSIS:
            return (
                self.tr("Infeasibility trace"),
                self.tr(
                    "Inspect which hard-rule combinations were tested, then disable a selected set directly from the detail panel if you want to relax the model."
                ),
            )
        if step_id == TestStepId.LAYOUT_ADVISOR:
            return (
                self.tr("Layout suggestions"),
                self.tr(
                    "Count proposals stream in continuously. Pick a candidate to inspect Balance and Orientation validation before applying it."
                ),
            )
        return (
            self.tr("Weight suggestions"),
            self.tr(
                "Soft-weight advice is ranked from the latest solver penalties. Review impact and confidence before applying the batch."
            ),
        )

    def _update_active_step_panel(self) -> None:
        if (
            self._active_step_title_label is None
            or self._active_step_status_label is None
            or self._active_step_summary_label is None
        ):
            return

        step_id = self._focused_step
        title = self._step_title_labels.get(step_id).text().strip()
        summary = self._step_summary_labels.get(step_id).text().strip() or self.tr(
            "Not started."
        )
        status = self._status_label(
            self._step_last_status.get(step_id, StepStatus.IDLE)
        )
        self._active_step_title_label.setText(title)
        self._active_step_status_label.setText(status)
        self._active_step_summary_label.setText(summary)

        intro_title, intro_body = self._workspace_intro_for_step(step_id)
        if self._workspace_placeholder_title_label is not None:
            self._workspace_placeholder_title_label.setText(intro_title)
        if self._workspace_placeholder_body_label is not None:
            self._workspace_placeholder_body_label.setText(intro_body)

        for current_step, card in self._step_cards.items():
            card.setProperty("selectedRuleCard", current_step == step_id)
            self._polish_widget(card)

    def _workspace_mode(self) -> str:
        if self._focused_step == TestStepId.INFEASIBILITY_ANALYSIS:
            return "analysis"
        if self._focused_step in {TestStepId.LAYOUT_ADVISOR, TestStepId.WEIGHT_ADVISOR}:
            return "recommendations"
        return "log"

    def _apply_workspace_layout(self, *, force: bool = False) -> None:
        del force
        if self._content_splitter is None or self._primary_stack is None:
            return

        metrics = measure_viewport(self)
        workspace_mode = self._workspace_mode()
        is_small = metrics.viewport == ViewportClass.SMALL
        width_px = int(metrics.width_px)

        if self._recommendations_splitter is not None:
            self._recommendations_splitter.setOrientation(Qt.Orientation.Horizontal)
            self._recommendations_splitter.setSizes(
                [
                    max(420, int(width_px * 0.57)),
                    max(300, int(width_px * 0.43)),
                ]
            )
        if self._analysis_splitter is not None:
            self._analysis_splitter.setOrientation(Qt.Orientation.Horizontal)
            self._analysis_splitter.setSizes(
                [
                    max(380, int(width_px * 0.56)),
                    max(300, int(width_px * 0.44)),
                ]
            )

        if workspace_mode == "analysis":
            self._primary_stack.setVisible(True)
            self._primary_stack.setCurrentWidget(self._analysis_flow_group)
            if not self._log_visible:
                self._log_group.setVisible(False)
                self._content_splitter.setOrientation(Qt.Orientation.Horizontal)
                self._content_splitter.setSizes([max(680, width_px), 0])
            else:
                self._log_group.setVisible(True)
                self._content_splitter.setOrientation(
                    Qt.Orientation.Vertical if is_small else Qt.Orientation.Horizontal
                )
                if is_small:
                    self._content_splitter.setSizes(vertical_split_sizes(metrics))
                else:
                    self._content_splitter.setSizes(
                        [
                            max(420, int(width_px * 0.60)),
                            max(320, int(width_px * 0.40)),
                        ]
                    )
            return

        if workspace_mode == "recommendations":
            self._primary_stack.setVisible(True)
            self._primary_stack.setCurrentWidget(self._recommendations_group)
            if not self._log_visible:
                self._log_group.setVisible(False)
                self._content_splitter.setOrientation(Qt.Orientation.Horizontal)
                self._content_splitter.setSizes([max(680, width_px), 0])
            else:
                self._log_group.setVisible(True)
                self._content_splitter.setOrientation(
                    Qt.Orientation.Vertical if is_small else Qt.Orientation.Horizontal
                )
                if is_small:
                    self._content_splitter.setSizes(vertical_split_sizes(metrics))
                else:
                    self._content_splitter.setSizes(
                        [
                            max(460, int(width_px * 0.64)),
                            max(300, int(width_px * 0.36)),
                        ]
                    )
            return

        self._primary_stack.setCurrentWidget(self._workspace_placeholder)
        if not self._log_visible:
            self._primary_stack.setVisible(True)
            self._log_group.setVisible(False)
            self._content_splitter.setOrientation(Qt.Orientation.Horizontal)
            self._content_splitter.setSizes([max(680, width_px), 0])
            return

        self._log_group.setVisible(True)
        self._primary_stack.setVisible(not is_small)
        self._content_splitter.setOrientation(Qt.Orientation.Horizontal)
        if is_small:
            self._content_splitter.setSizes([0, max(520, width_px)])
        else:
            self._content_splitter.setSizes(
                [
                    max(280, int(width_px * 0.34)),
                    max(420, int(width_px * 0.66)),
                ]
            )

    def _set_focus_step(self, step_id: TestStepId) -> None:
        if step_id not in _STEP_ORDER:
            return
        self._focused_step = step_id
        self._update_active_step_panel()
        self._apply_workspace_layout()

    def _focus_live_step(self, step_id: TestStepId) -> None:
        self._follow_live_updates = True
        self._set_focus_step(step_id)

    def _on_step_card_clicked(self, step_id: TestStepId) -> None:
        self._follow_live_updates = False
        self._set_focus_step(step_id)

    def _on_log_toggle_clicked(self, checked: bool) -> None:
        self._log_visible = bool(checked)
        self._update_log_toggle_text()
        self._apply_workspace_layout()

    def _status_label(self, status: StepStatus) -> str:
        if status == StepStatus.RUNNING:
            return self.tr("RUNNING")
        if status == StepStatus.SUCCESS:
            return self.tr("SUCCESS")
        if status == StepStatus.WARNING:
            return self.tr("WARNING")
        if status == StepStatus.ERROR:
            return self.tr("ERROR")
        if status == StepStatus.STOPPED:
            return self.tr("STOPPED")
        return self.tr("IDLE")

    def _update_step_row(
        self,
        step_id: TestStepId,
        status: StepStatus,
        summary: str,
        *,
        is_final: bool,
    ) -> None:
        self._step_last_status[step_id] = status
        self._step_last_is_final[step_id] = bool(is_final)
        if is_final and status in {
            StepStatus.SUCCESS,
            StepStatus.WARNING,
            StepStatus.ERROR,
            StepStatus.STOPPED,
            StepStatus.IDLE,
        }:
            self._step_progress_text.pop(step_id, None)
        status_label = self._step_status_labels.get(step_id)
        summary_label = self._step_summary_labels.get(step_id)
        if status_label is not None:
            status_label.setText(self._status_label(status))
        if summary_label is not None:
            text = str(summary or "").strip() or self.tr("Not started.")
            summary_label.setText(text)
        self._update_step_button(step_id, status=status, is_final=is_final)
        self._update_header_run_state()
        if step_id == self._focused_step:
            self._update_active_step_panel()

    def _update_step_button(
        self,
        step_id: TestStepId,
        *,
        status: StepStatus,
        is_final: bool,
    ) -> None:
        button = self._step_run_buttons.get(step_id)
        if button is None:
            return
        role = "info"
        text = self.tr("Run")
        if status == StepStatus.RUNNING or (
            status == StepStatus.SUCCESS and not is_final
        ):
            role = "primary"
            progress = str(self._step_progress_text.get(step_id, "")).strip()
            if progress:
                text = progress
            else:
                text = self.tr("Running...")
        elif status == StepStatus.SUCCESS:
            role = "primary"
            text = self.tr("Done")
        elif status == StepStatus.WARNING:
            role = "info"
            text = self.tr("Done (Warn)")
        elif status == StepStatus.ERROR:
            role = "danger"
            text = self.tr("Failed")
        elif status == StepStatus.STOPPED:
            role = "danger"
            text = self.tr("Stopped")
        button.setProperty("role", role)
        button.setText(text)
        self._polish_widget(button)

    def _set_first_solution_label(self, seconds: Optional[float]) -> None:
        if seconds is None:
            self._first_solution_label.setText(
                self.tr("First solution: waiting for feasibility probe...")
            )
            return
        self._first_solution_label.setText(
            self.tr("First solution found at {seconds:.3f}s.").format(
                seconds=float(seconds)
            )
        )

    def _reset_analysis_flow_table(self) -> None:
        self._analysis_flow_item_counter = 0
        self._analysis_entries = []
        self._analysis_flow_table.setRowCount(0)
        if self._analysis_detail_text is not None:
            self._analysis_detail_text.clear()

    def _append_analysis_flow_row(self, *, combination: str, rules: List[str]) -> None:
        self._analysis_flow_item_counter += 1
        rule_names = [str(item).strip() for item in rules if str(item).strip()]
        self._analysis_entries.append(
            {
                "stage_label": f"{self._analysis_flow_item_counter}.",
                "combination": str(combination),
                "rules": rule_names,
            }
        )
        row = self._analysis_flow_table.rowCount()
        self._analysis_flow_table.insertRow(row)
        self._analysis_flow_table.setItem(
            row, 0, QTableWidgetItem(f"{self._analysis_flow_item_counter}.")
        )
        self._analysis_flow_table.setItem(row, 1, QTableWidgetItem(str(combination)))
        if self._analysis_flow_table.currentRow() < 0:
            self._analysis_flow_table.setCurrentCell(row, 0)
            self._analysis_flow_table.selectRow(row)
        self._analysis_flow_table.scrollToBottom()
        self._on_analysis_selection_changed()

    def _selected_analysis_entry(self) -> Optional[Dict[str, Any]]:
        if not self._analysis_entries:
            return None
        row = int(self._analysis_flow_table.currentRow())
        if row < 0 or row >= len(self._analysis_entries):
            selected = self._analysis_flow_table.selectionModel().selectedRows()
            if not selected:
                return None
            row = int(selected[0].row())
        if row < 0 or row >= len(self._analysis_entries):
            return None
        entry = self._analysis_entries[row]
        return dict(entry) if isinstance(entry, dict) else None

    def _build_analysis_detail(self, item: Dict[str, Any]) -> str:
        rules = [
            str(rule).strip() for rule in item.get("rules", []) if str(rule).strip()
        ]
        lines = [
            f"Resolution path: {item.get('combination', '')}",
            "",
        ]
        if rules:
            lines.append("Rules in this relaxation set:")
            lines.extend(f"- {rule}" for rule in rules)
        else:
            lines.append("No explicit rule names were captured for this entry.")
        lines.extend(
            [
                "",
                "Use the action below to disable the selected rules in the Rules step.",
            ]
        )
        return "\n".join(lines)

    def _on_analysis_selection_changed(self) -> None:
        if self._analysis_detail_text is None:
            return
        entry = self._selected_analysis_entry()
        if entry is None:
            self._analysis_detail_text.clear()
            self._refresh_controls()
            return
        self._analysis_detail_text.setPlainText(self._build_analysis_detail(entry))
        self._refresh_controls()

    def _on_disable_selected_rules_clicked(self) -> None:
        entry = self._selected_analysis_entry()
        if entry is None:
            self._append_log(self.tr("Select a detected rule set first."))
            self._refresh_controls()
            return
        rules = [
            str(rule).strip() for rule in entry.get("rules", []) if str(rule).strip()
        ]
        if not rules:
            self._append_log(
                self.tr("The selected entry does not expose any rule names to disable.")
            )
            self._refresh_controls()
            return
        handler = self._disable_rules_handler
        if not callable(handler):
            self._append_log(self.tr("Rule disable handler is not available."))
            self._refresh_controls()
            return
        try:
            applied = bool(handler(rules))
        except Exception as exc:
            self._append_log(
                self.tr("Failed to disable selected rules: {error}").format(
                    error=str(exc)
                )
            )
            self._refresh_controls()
            return
        if applied:
            self._append_log(
                self.tr("Disabled selected rules in the active Rules configuration.")
            )
        else:
            self._append_log(
                self.tr(
                    "Selected rules were already disabled or no change was applied."
                )
            )
        self._refresh_controls()

    def _set_step_progress_text(self, step_id: TestStepId, text: str) -> None:
        value = str(text or "").strip()
        if value:
            self._step_progress_text[step_id] = value
        else:
            self._step_progress_text.pop(step_id, None)
        status = self._step_last_status.get(step_id, StepStatus.IDLE)
        is_final = self._step_last_is_final.get(step_id, True)
        self._update_step_button(step_id, status=status, is_final=is_final)

    def _refresh_controls(self) -> None:
        busy = bool(self._running or self._controller.is_busy())
        self._running = busy
        for button in self._step_run_buttons.values():
            button.setEnabled(not busy)
        self._run_all_button.setEnabled(not busy)
        self._depth_combo.setEnabled(not busy)
        if self._balance_override_combo is not None:
            self._balance_override_combo.setEnabled(not busy)
        if self._orientation_override_combo is not None:
            self._orientation_override_combo.setEnabled(not busy)
        self._stop_button.setEnabled(busy)
        if self._apply_recommendations_button is not None:
            selected_layout = self._selected_recommendation_item()
            can_apply = False
            if not busy and self._last_recommendations:
                if self._recommendation_mode == "layout":
                    can_apply = selected_layout is not None and callable(
                        self._apply_layout_suggestion_handler
                    )
                else:
                    can_apply = callable(self._apply_recommendations_handler)
            self._apply_recommendations_button.setEnabled(can_apply)
        if self._disable_rules_button is not None:
            selected_analysis = self._selected_analysis_entry()
            can_disable = (
                not busy
                and selected_analysis is not None
                and bool(selected_analysis.get("rules"))
                and callable(self._disable_rules_handler)
            )
            self._disable_rules_button.setEnabled(can_disable)
        self._apply_workspace_layout()
        self._update_header_run_state()

    def _on_run_step_clicked(self, step_id: TestStepId) -> None:
        if self._controller.is_busy():
            self._append_log(self.tr("A test step is already running."))
            self._refresh_controls()
            return
        self._focus_live_step(step_id)
        if self._collect_request_snapshot() is None:
            self._update_step_row(
                step_id,
                StepStatus.ERROR,
                self.tr("Could not prepare test request."),
                is_final=True,
            )
            return
        if step_id == TestStepId.INFEASIBILITY_ANALYSIS:
            self._reset_analysis_flow_table()
            self._analysis_stage_total = 0
            self._set_step_progress_text(TestStepId.INFEASIBILITY_ANALYSIS, "")
        self._controller.start_step(step_id, depth_mode=self._depth_mode())

    def _on_run_all_clicked(self) -> None:
        if self._controller.is_busy():
            self._append_log(self.tr("A test step is already running."))
            self._refresh_controls()
            return
        self._reset_step_states()
        self._focus_live_step(TestStepId.STATIC_CONSISTENCY)
        self._set_first_solution_label(None)
        self._set_recommendations([])
        self._reset_analysis_flow_table()
        self._analysis_stage_total = 0
        self._set_step_progress_text(TestStepId.INFEASIBILITY_ANALYSIS, "")
        if self._collect_request_snapshot() is None:
            for step_id in _STEP_ORDER:
                self._update_step_row(
                    step_id,
                    StepStatus.ERROR,
                    self.tr("Could not prepare test request."),
                    is_final=True,
                )
            return
        self._append_log(self.tr("Run All requested."))
        self._controller.start_run_all(depth_mode=self._depth_mode())

    def _on_stop_clicked(self) -> None:
        self._append_log(self.tr("Stop requested by user."))
        self._controller.stop(cancel_run_all=True)

    def _on_step_result(self, result_obj: object) -> None:
        if not isinstance(result_obj, StepResult):
            return
        self._update_step_row(
            result_obj.step_id,
            result_obj.status,
            result_obj.summary,
            is_final=bool(result_obj.is_final),
        )
        if self._follow_live_updates:
            self._set_focus_step(result_obj.step_id)

        for message in result_obj.messages:
            text = str(message or "").strip()
            if text:
                self._append_log(f"[{result_obj.step_id.value}] {text}")

        if result_obj.step_id in {TestStepId.WEIGHT_ADVISOR, TestStepId.LAYOUT_ADVISOR}:
            data = result_obj.data if isinstance(result_obj.data, dict) else {}
            recommendations = (
                data.get("recommendations") if isinstance(data, dict) else []
            )
            if isinstance(recommendations, list):
                self._set_recommendations(recommendations)

    def _on_first_solution_time_changed(self, seconds_obj: object) -> None:
        try:
            seconds = float(seconds_obj)
        except Exception:
            seconds = None
        self._set_first_solution_label(seconds)

    def _on_recommendations_changed(self, recommendations_obj: object) -> None:
        if isinstance(recommendations_obj, list):
            self._set_recommendations(recommendations_obj)

    def _on_analysis_progress(self, event_obj: object) -> None:
        if not isinstance(event_obj, dict):
            return
        if str(event_obj.get("step_id", "")) != TestStepId.INFEASIBILITY_ANALYSIS.value:
            return
        if self._follow_live_updates:
            self._set_focus_step(TestStepId.INFEASIBILITY_ANALYSIS)
        event_type = str(event_obj.get("event", "")).strip().lower()
        if event_type == "analysis_start":
            try:
                self._analysis_stage_total = max(
                    1, int(event_obj.get("max_group_size", 0) or 0)
                )
            except Exception:
                self._analysis_stage_total = 0
            return
        if event_type == "stage_start":
            try:
                stage = max(1, int(event_obj.get("stage", 0) or 0))
            except Exception:
                stage = 0
            total = (
                self._analysis_stage_total if self._analysis_stage_total > 0 else stage
            )
            if stage > 0 and total > 0:
                self._set_step_progress_text(
                    TestStepId.INFEASIBILITY_ANALYSIS,
                    f"{stage}/{total}",
                )
            return
        if event_type != "combo_result":
            return
        if str(event_obj.get("status", "")).upper() != "FEASIBLE":
            return
        combo_items = event_obj.get("combo")
        combo_text = (
            " + ".join(str(item) for item in combo_items)
            if isinstance(combo_items, list) and combo_items
            else ""
        ).strip()
        if not combo_text:
            return
        self._append_analysis_flow_row(
            combination=self.tr("Disabling {combo} resolves the infeasibility.").format(
                combo=combo_text
            ),
            rules=[str(item) for item in combo_items if str(item).strip()],
        )

    def _selected_recommendation_item(self) -> Optional[Dict[str, Any]]:
        if not self._last_recommendations:
            return None
        table = self._recommendations_table
        row = int(table.currentRow())
        if row < 0 or row >= len(self._last_recommendations):
            selected = table.selectionModel().selectedRows()
            if not selected:
                return None
            row = int(selected[0].row())
        if row < 0 or row >= len(self._last_recommendations):
            return None
        item = self._last_recommendations[row]
        return dict(item) if isinstance(item, dict) else None

    def _set_recommendation_detail(self, text: str) -> None:
        if self._recommendation_detail_text is None:
            return
        self._recommendation_detail_text.setPlainText(str(text or "").strip())

    def _build_recommendation_detail(self, item: Dict[str, Any]) -> str:
        if self._recommendation_mode == "layout":
            lines = [
                f"Total deviation: {item.get('total_deviation', 0)}",
                f"Changed panels: {item.get('changed_panels', 0)}",
                f"Balance: {'PASS' if bool(item.get('balance_ok', False)) else 'FAIL'}",
                f"Orientation: {'PASS' if bool(item.get('orientation_ok', False)) else 'FAIL'}",
                f"Validation tier: {item.get('validation_tier', '')}",
                "",
                "Suggested panel counts:",
            ]
            panel_counts = item.get("panel_counts")
            if isinstance(panel_counts, list):
                for panel in panel_counts:
                    if not isinstance(panel, dict):
                        continue
                    lines.append(
                        (
                            f"{panel.get('name', '')}: "
                            f"0={panel.get('count0', 0)} "
                            f"90={panel.get('count90', 0)} "
                            f"+45={panel.get('count45', 0)} "
                            f"-45={panel.get('countm45', 0)}"
                        )
                    )
            validation_messages = item.get("validation_messages")
            lines.append("")
            if isinstance(validation_messages, list) and validation_messages:
                lines.append("Validation details:")
                lines.extend(
                    str(message)
                    for message in validation_messages
                    if str(message).strip()
                )
            else:
                lines.append("Validation details:")
                lines.append("Balance and Orientation passed the default validations.")
            return "\n".join(lines)

        return "\n".join(
            [
                f"Rule: {item.get('rule_name', '')}",
                f"Current -> Suggested: {item.get('current_weight', '')} -> {item.get('suggested_weight', '')}",
                f"Impact: {item.get('impact', '')}",
                f"Confidence: {item.get('confidence', '')}",
                "",
                str(item.get("reason", "")),
            ]
        )

    def _on_recommendation_selection_changed(self) -> None:
        item = self._selected_recommendation_item()
        if item is None:
            self._set_recommendation_detail("")
            self._refresh_controls()
            return
        self._set_recommendation_detail(self._build_recommendation_detail(item))
        self._refresh_controls()

    def _set_recommendations(self, recommendations: List[Dict[str, Any]]) -> None:
        sanitized: List[Dict[str, Any]] = []
        for item in recommendations:
            if not isinstance(item, dict):
                continue
            sanitized.append(dict(item))
        self._last_recommendations = sanitized
        if sanitized and any("panel_counts" in item for item in sanitized):
            self._recommendation_mode = "layout"
        elif sanitized and any("rule_name" in item for item in sanitized):
            self._recommendation_mode = "weights"
        else:
            self._recommendation_mode = "none"

        table = self._recommendations_table
        self._apply_recommendations_table_headers()
        table.setRowCount(len(sanitized))
        for row, item in enumerate(sanitized):
            if self._recommendation_mode == "layout":
                table.setItem(row, 0, QTableWidgetItem(str(row + 1)))
                table.setItem(
                    row, 1, QTableWidgetItem(str(item.get("total_deviation", "")))
                )
                table.setItem(
                    row, 2, QTableWidgetItem(str(item.get("changed_panels", "")))
                )
                table.setItem(
                    row,
                    3,
                    QTableWidgetItem(
                        "PASS" if bool(item.get("balance_ok", False)) else "FAIL"
                    ),
                )
                table.setItem(
                    row,
                    4,
                    QTableWidgetItem(
                        "PASS" if bool(item.get("orientation_ok", False)) else "FAIL"
                    ),
                )
                table.setItem(row, 5, QTableWidgetItem(str(item.get("summary", ""))))
            else:
                table.setItem(row, 0, QTableWidgetItem(str(item.get("rule_name", ""))))
                table.setItem(
                    row, 1, QTableWidgetItem(str(item.get("current_weight", "")))
                )
                table.setItem(
                    row, 2, QTableWidgetItem(str(item.get("suggested_weight", "")))
                )
                table.setItem(row, 3, QTableWidgetItem(str(item.get("impact", ""))))
                table.setItem(row, 4, QTableWidgetItem(str(item.get("confidence", ""))))
                table.setItem(row, 5, QTableWidgetItem(str(item.get("reason", ""))))
        table.resizeColumnsToContents()
        if sanitized:
            table.blockSignals(True)
            try:
                table.setCurrentCell(0, 0)
                table.selectRow(0)
            finally:
                table.blockSignals(False)
            self._on_recommendation_selection_changed()
        else:
            self._set_recommendation_detail("")
        self._update_apply_button_text()
        self._refresh_controls()

    def _on_apply_recommendations_clicked(self) -> None:
        if not self._last_recommendations:
            self._append_log(self.tr("No recommendations available to apply."))
            self._refresh_controls()
            return
        if self._recommendation_mode == "layout":
            handler = self._apply_layout_suggestion_handler
            item = self._selected_recommendation_item()
            if item is None:
                self._append_log(self.tr("Select a count suggestion first."))
                self._refresh_controls()
                return
            if not callable(handler):
                self._append_log(self.tr("Apply handler is not available."))
                self._refresh_controls()
                return
            try:
                applied = bool(handler(dict(item)))
            except Exception as exc:
                self._append_log(
                    self.tr("Failed to apply suggested counts: {error}").format(
                        error=str(exc)
                    )
                )
                self._refresh_controls()
                return
            if applied:
                self._append_log(
                    self.tr("Selected count suggestion applied to panels.")
                )
            else:
                self._append_log(
                    self.tr("Selected count suggestion did not change panel counts.")
                )
        else:
            handler = self._apply_recommendations_handler
            if not callable(handler):
                self._append_log(self.tr("Apply handler is not available."))
                self._refresh_controls()
                return
            try:
                applied = bool(handler(list(self._last_recommendations)))
            except Exception as exc:
                self._append_log(
                    self.tr("Failed to apply recommended weights: {error}").format(
                        error=str(exc)
                    )
                )
                self._refresh_controls()
                return
            if applied:
                self._append_log(
                    self.tr("Recommended weights applied to active rules.")
                )
            else:
                self._append_log(
                    self.tr("No rule weight was changed by recommendations.")
                )
        self._refresh_controls()

    def start_step(self, step_id: TestStepId) -> None:
        self._on_run_step_clicked(step_id)

    def _on_run_all_finished(self) -> None:
        self._append_log(self.tr("Run All flow completed."))
        self._update_header_run_state()

    def _on_running_changed(self, running: bool) -> None:
        self._running = bool(running)
        self._refresh_controls()

    def _append_log(self, message: str) -> None:
        text = str(message or "").strip()
        if not text:
            return
        self._log_text.appendPlainText(text)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._apply_workspace_layout()

    def closeEvent(self, event) -> None:
        self._controller.shutdown()
        super().closeEvent(event)


__all__ = ["TestPipelineDialog"]
