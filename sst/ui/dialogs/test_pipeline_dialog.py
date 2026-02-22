"""Test Lab dialog with pipeline-based rule checks and recommendations."""
from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from sst.ui.test_pipeline.controller import TestPipelineController
from sst.ui.test_pipeline.types import StepResult, StepStatus, TestStepId


_STEP_ORDER: List[TestStepId] = [
    TestStepId.STATIC_CONSISTENCY,
    TestStepId.FEASIBILITY_PROBE,
    TestStepId.INFEASIBILITY_ANALYSIS,
    TestStepId.WEIGHT_ADVISOR,
]


class TestPipelineDialog(QDialog):
    """Standalone Test Lab dialog backed by a dedicated worker controller."""

    def __init__(
        self,
        *,
        request_builder: Optional[Callable[[], Dict[str, Any]]] = None,
        apply_recommendations_handler: Optional[Callable[[List[Dict[str, Any]]], bool]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._request_builder = request_builder
        self._apply_recommendations_handler = apply_recommendations_handler
        self._manual_request: Dict[str, Any] = {}
        self._controller = TestPipelineController(self)
        self._running = False
        self._last_recommendations: List[Dict[str, Any]] = []
        self._step_last_status: Dict[TestStepId, StepStatus] = {}
        self._step_last_is_final: Dict[TestStepId, bool] = {}

        self._step_title_labels: Dict[TestStepId, QLabel] = {}
        self._step_status_labels: Dict[TestStepId, QLabel] = {}
        self._step_summary_labels: Dict[TestStepId, QLabel] = {}
        self._step_run_buttons: Dict[TestStepId, QPushButton] = {}
        self._apply_recommendations_button: Optional[QPushButton] = None

        self._setup_ui()
        self._connect_signals()
        self._reset_step_states()
        self._refresh_controls()

    def _setup_ui(self) -> None:
        self.setWindowTitle(self.tr("Test Lab"))
        self.setMinimumSize(980, 620)
        self.setModal(False)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(10)

        self._description_label = QLabel()
        self._description_label.setWordWrap(True)
        self._description_label.setProperty("variant", "muted")
        root.addWidget(self._description_label)

        controls_row = QHBoxLayout()
        controls_row.setContentsMargins(0, 0, 0, 0)
        controls_row.setSpacing(8)
        self._depth_label = QLabel()
        controls_row.addWidget(self._depth_label)

        self._depth_combo = QComboBox()
        self._depth_combo.addItem("Fast", "FAST")
        self._depth_combo.addItem("Deep", "DEEP")
        controls_row.addWidget(self._depth_combo)

        controls_row.addStretch()

        self._run_all_button = QPushButton()
        self._run_all_button.setProperty("role", "primary")
        self._run_all_button.clicked.connect(self._on_run_all_clicked)
        controls_row.addWidget(self._run_all_button)

        self._stop_button = QPushButton()
        self._stop_button.setProperty("role", "danger")
        self._stop_button.clicked.connect(self._on_stop_clicked)
        controls_row.addWidget(self._stop_button)
        root.addLayout(controls_row)

        self._pipeline_group = QGroupBox()
        pipeline_layout = QVBoxLayout(self._pipeline_group)
        pipeline_layout.setContentsMargins(10, 10, 10, 10)
        pipeline_layout.setSpacing(8)

        for step_id in _STEP_ORDER:
            section = QWidget()
            section_layout = QVBoxLayout(section)
            section_layout.setContentsMargins(0, 0, 0, 0)
            section_layout.setSpacing(4)

            header_row = QHBoxLayout()
            header_row.setContentsMargins(0, 0, 0, 0)
            header_row.setSpacing(8)

            title_label = QLabel()
            title_label.setProperty("variant", "value")
            header_row.addWidget(title_label, 1)
            self._step_title_labels[step_id] = title_label

            status_label = QLabel()
            status_label.setProperty("variant", "metric")
            status_label.setMinimumWidth(96)
            status_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            header_row.addWidget(status_label)
            self._step_status_labels[step_id] = status_label

            run_button = QPushButton()
            run_button.setProperty("role", "info")
            run_button.clicked.connect(lambda _checked=False, sid=step_id: self._on_run_step_clicked(sid))
            header_row.addWidget(run_button)
            self._step_run_buttons[step_id] = run_button

            section_layout.addLayout(header_row)

            summary_label = QLabel()
            summary_label.setWordWrap(True)
            summary_label.setProperty("variant", "muted")
            section_layout.addWidget(summary_label)
            self._step_summary_labels[step_id] = summary_label

            pipeline_layout.addWidget(section)

        root.addWidget(self._pipeline_group)

        self._first_solution_label = QLabel()
        self._first_solution_label.setProperty("variant", "metric")
        root.addWidget(self._first_solution_label)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        self._log_group = QGroupBox()
        log_layout = QVBoxLayout(self._log_group)
        log_layout.setContentsMargins(8, 8, 8, 8)
        self._log_text = QPlainTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumBlockCount(1200)
        log_layout.addWidget(self._log_text)
        split.addWidget(self._log_group)

        self._recommendations_group = QGroupBox()
        rec_layout = QVBoxLayout(self._recommendations_group)
        rec_layout.setContentsMargins(8, 8, 8, 8)
        self._recommendations_table = QTableWidget(0, 6)
        self._recommendations_table.setHorizontalHeaderLabels(
            [
                self.tr("Rule"),
                self.tr("Current"),
                self.tr("Suggested"),
                self.tr("Impact"),
                self.tr("Confidence"),
                self.tr("Reason"),
            ]
        )
        self._recommendations_table.horizontalHeader().setStretchLastSection(True)
        self._recommendations_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._recommendations_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._recommendations_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        rec_layout.addWidget(self._recommendations_table)
        rec_actions = QHBoxLayout()
        rec_actions.setContentsMargins(0, 4, 0, 0)
        rec_actions.setSpacing(8)
        rec_actions.addStretch()
        self._apply_recommendations_button = QPushButton()
        self._apply_recommendations_button.setProperty("role", "primary")
        self._apply_recommendations_button.clicked.connect(self._on_apply_recommendations_clicked)
        rec_actions.addWidget(self._apply_recommendations_button)
        rec_layout.addLayout(rec_actions)
        split.addWidget(self._recommendations_group)
        split.setSizes([520, 420])
        root.addWidget(split, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)
        buttons.accepted.connect(self.close)
        root.addWidget(buttons)

        self.retranslate_ui()

    def _connect_signals(self) -> None:
        self._controller.step_result.connect(self._on_step_result)
        self._controller.log_message.connect(self._append_log)
        self._controller.first_solution_time_changed.connect(self._on_first_solution_time_changed)
        self._controller.recommendations_changed.connect(self._on_recommendations_changed)
        self._controller.run_all_finished.connect(self._on_run_all_finished)
        self._controller.running_changed.connect(self._on_running_changed)

    def retranslate_ui(self) -> None:
        self.setWindowTitle(self.tr("Test Lab"))
        self._description_label.setText(
            self.tr(
                "Run static checks, feasibility probe, infeasibility analysis and soft-weight advice in an isolated test worker."
            )
        )
        self._depth_label.setText(self.tr("Depth:"))
        self._depth_combo.setItemText(0, self.tr("Fast"))
        self._depth_combo.setItemText(1, self.tr("Deep"))
        self._run_all_button.setText(self.tr("Run All"))
        self._stop_button.setText(self.tr("Stop"))
        self._pipeline_group.setTitle(self.tr("Pipeline"))
        self._log_group.setTitle(self.tr("Live Status / Log"))
        self._recommendations_group.setTitle(self.tr("Recommendations"))
        if self._apply_recommendations_button is not None:
            self._apply_recommendations_button.setText(self.tr("Apply Recommended Weights"))
        self._set_first_solution_label(None)

        self._step_title_labels[TestStepId.STATIC_CONSISTENCY].setText(
            self.tr("A. Static Consistency Check")
        )
        self._step_title_labels[TestStepId.FEASIBILITY_PROBE].setText(
            self.tr("B. Feasibility Probe + First Solution Time")
        )
        self._step_title_labels[TestStepId.INFEASIBILITY_ANALYSIS].setText(
            self.tr("C. Infeasibility Analysis")
        )
        self._step_title_labels[TestStepId.WEIGHT_ADVISOR].setText(
            self.tr("D. Soft Weight Advisor")
        )
        for step_id in _STEP_ORDER:
            status = self._step_last_status.get(step_id, StepStatus.IDLE)
            is_final = self._step_last_is_final.get(step_id, True)
            self._update_step_button(step_id, status=status, is_final=is_final)
            if not self._step_summary_labels[step_id].text().strip():
                self._step_summary_labels[step_id].setText(self.tr("Not started."))
        self._refresh_controls()

    def set_request(self, request: Dict[str, Any]) -> None:
        self._manual_request = self._clone_payload(request)
        self._controller.set_request(self._manual_request)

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

    def _collect_request_snapshot(self) -> Optional[Dict[str, Any]]:
        if callable(self._request_builder):
            try:
                payload = self._request_builder()
            except Exception as exc:
                self._append_log(
                    self.tr("Failed to collect latest panel/rule state: {error}").format(
                        error=str(exc)
                    )
                )
                return None
            if not isinstance(payload, dict):
                self._append_log(self.tr("Request builder returned invalid payload."))
                return None
            cloned = self._clone_payload(payload)
            self._manual_request = cloned
            self._controller.set_request(cloned)
            return cloned

        if not self._manual_request:
            self._append_log(self.tr("No request available."))
            return None

        cloned = self._clone_payload(self._manual_request)
        self._controller.set_request(cloned)
        return cloned

    def _reset_step_states(self) -> None:
        for step_id in _STEP_ORDER:
            self._update_step_row(
                step_id,
                StepStatus.IDLE,
                self.tr("Not started."),
                is_final=True,
            )

    @staticmethod
    def _status_label(status: StepStatus) -> str:
        if status == StepStatus.RUNNING:
            return "RUNNING"
        if status == StepStatus.SUCCESS:
            return "SUCCESS"
        if status == StepStatus.WARNING:
            return "WARNING"
        if status == StepStatus.ERROR:
            return "ERROR"
        if status == StepStatus.STOPPED:
            return "STOPPED"
        return "IDLE"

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
        status_label = self._step_status_labels.get(step_id)
        summary_label = self._step_summary_labels.get(step_id)
        if status_label is not None:
            status_label.setText(self._status_label(status))
        if summary_label is not None:
            text = str(summary or "").strip() or self.tr("Not started.")
            summary_label.setText(text)
        self._update_step_button(step_id, status=status, is_final=is_final)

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
        if status == StepStatus.RUNNING or (status == StepStatus.SUCCESS and not is_final):
            role = "primary"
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
        style = button.style()
        if style is not None:
            style.unpolish(button)
            style.polish(button)
        button.update()

    def _set_first_solution_label(self, seconds: Optional[float]) -> None:
        if seconds is None:
            self._first_solution_label.setText(
                self.tr("First solution: waiting for feasibility probe...")
            )
            return
        self._first_solution_label.setText(
            self.tr("First solution found at {seconds:.3f}s.").format(seconds=float(seconds))
        )

    def _refresh_controls(self) -> None:
        busy = bool(self._running or self._controller.is_busy())
        self._running = busy
        for button in self._step_run_buttons.values():
            button.setEnabled(not busy)
        self._run_all_button.setEnabled(not busy)
        self._depth_combo.setEnabled(not busy)
        self._stop_button.setEnabled(busy)
        if self._apply_recommendations_button is not None:
            can_apply = (
                not busy
                and bool(self._last_recommendations)
                and callable(self._apply_recommendations_handler)
            )
            self._apply_recommendations_button.setEnabled(can_apply)

    def _on_run_step_clicked(self, step_id: TestStepId) -> None:
        if self._controller.is_busy():
            self._append_log(self.tr("A test step is already running."))
            self._refresh_controls()
            return
        if self._collect_request_snapshot() is None:
            self._update_step_row(
                step_id,
                StepStatus.ERROR,
                self.tr("Could not prepare test request."),
                is_final=True,
            )
            return
        self._controller.start_step(step_id, depth_mode=self._depth_mode())

    def _on_run_all_clicked(self) -> None:
        if self._controller.is_busy():
            self._append_log(self.tr("A test step is already running."))
            self._refresh_controls()
            return
        self._reset_step_states()
        self._set_first_solution_label(None)
        self._set_recommendations([])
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

        for message in result_obj.messages:
            text = str(message or "").strip()
            if text:
                self._append_log(f"[{result_obj.step_id.value}] {text}")

        if result_obj.step_id == TestStepId.WEIGHT_ADVISOR:
            data = result_obj.data if isinstance(result_obj.data, dict) else {}
            recommendations = data.get("recommendations") if isinstance(data, dict) else []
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

    def _set_recommendations(self, recommendations: List[Dict[str, Any]]) -> None:
        sanitized: List[Dict[str, Any]] = []
        for item in recommendations:
            if not isinstance(item, dict):
                continue
            sanitized.append(dict(item))
        self._last_recommendations = sanitized

        table = self._recommendations_table
        table.setRowCount(len(sanitized))
        for row, item in enumerate(sanitized):
            table.setItem(row, 0, QTableWidgetItem(str(item.get("rule_name", ""))))
            table.setItem(row, 1, QTableWidgetItem(str(item.get("current_weight", ""))))
            table.setItem(row, 2, QTableWidgetItem(str(item.get("suggested_weight", ""))))
            table.setItem(row, 3, QTableWidgetItem(str(item.get("impact", ""))))
            table.setItem(row, 4, QTableWidgetItem(str(item.get("confidence", ""))))
            table.setItem(row, 5, QTableWidgetItem(str(item.get("reason", ""))))
        table.resizeColumnsToContents()
        self._refresh_controls()

    def _on_apply_recommendations_clicked(self) -> None:
        if not self._last_recommendations:
            self._append_log(self.tr("No recommendations available to apply."))
            self._refresh_controls()
            return
        handler = self._apply_recommendations_handler
        if not callable(handler):
            self._append_log(self.tr("Apply handler is not available."))
            self._refresh_controls()
            return
        try:
            applied = bool(handler(list(self._last_recommendations)))
        except Exception as exc:
            self._append_log(
                self.tr("Failed to apply recommended weights: {error}").format(error=str(exc))
            )
            self._refresh_controls()
            return
        if applied:
            self._append_log(self.tr("Recommended weights applied to active rules."))
        else:
            self._append_log(self.tr("No rule weight was changed by recommendations."))
        self._refresh_controls()

    def _on_run_all_finished(self) -> None:
        self._append_log(self.tr("Run All flow completed."))

    def _on_running_changed(self, running: bool) -> None:
        self._running = bool(running)
        self._refresh_controls()

    def _append_log(self, message: str) -> None:
        text = str(message or "").strip()
        if not text:
            return
        self._log_text.appendPlainText(text)

    def closeEvent(self, event) -> None:
        self._controller.shutdown()
        super().closeEvent(event)


__all__ = ["TestPipelineDialog"]
