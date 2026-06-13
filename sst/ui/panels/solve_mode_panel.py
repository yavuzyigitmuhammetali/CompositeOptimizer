"""
Solve Mode configuration panel.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, Optional

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from sst.ui.adaptive import ViewportClass
from sst.ui.widgets import ContextHelpButton, ContextHelpContent


@dataclass(frozen=True)
class SolveModeConfig:
    mode: str
    deterministic: bool
    num_search_workers: int
    random_seed: int
    params: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "mode": self.mode,
            "deterministic": self.deterministic,
            "num_search_workers": self.num_search_workers,
            "random_seed": self.random_seed,
        }
        payload.update(self.params)
        return payload


class SolveModePanel(QGroupBox):
    """Panel for configuring solve mode and parameters."""

    start_requested = Signal()
    stop_requested = Signal()
    next_requested = Signal()
    autonext_set_requested = Signal(int, int)
    config_changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._is_running = False
        self._config_editable = True
        self._compact_mode = False
        self._viewport_class = ViewportClass.MEDIUM
        self._global_top_n = 20
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        self.setTitle(self.tr("Solve Mode"))

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Mode selection
        self._mode_group_box = QGroupBox(self.tr("Mode"))
        mode_layout = QVBoxLayout(self._mode_group_box)

        self._mode_group = QButtonGroup(self)

        self._single_best_radio = QRadioButton(self.tr("Single Best (Deprecated)"))
        self._single_best_radio.setToolTip(self.tr("Deprecated. Use LIVE or TEST."))
        self._single_best_radio.setEnabled(False)
        self._mode_group.addButton(self._single_best_radio, 0)
        mode_layout.addWidget(self._single_best_radio)

        self._timed_radio = QRadioButton(self.tr("Timed (Deprecated)"))
        self._timed_radio.setToolTip(self.tr("Deprecated. Use LIVE or TEST."))
        self._timed_radio.setEnabled(False)
        self._mode_group.addButton(self._timed_radio, 1)
        mode_layout.addWidget(self._timed_radio)

        self._n_best_radio = QRadioButton(self.tr("N-Best (Deprecated)"))
        self._n_best_radio.setToolTip(self.tr("Deprecated. Use LIVE or TEST."))
        self._n_best_radio.setEnabled(False)
        self._mode_group.addButton(self._n_best_radio, 2)
        mode_layout.addWidget(self._n_best_radio)

        self._test_radio = QRadioButton(self.tr("TEST (Stream Feasible)"))
        self._test_radio.setToolTip(
            self.tr("Objective OFF; stream every feasible solution until Stop")
        )
        self._mode_group.addButton(self._test_radio, 3)
        mode_layout.addWidget(self._test_radio)

        self._live_radio = QRadioButton(self.tr("LIVE (Improve + Next)"))
        self._live_radio.setToolTip(
            self.tr("Objective ON; improve until Next triggers a new run")
        )
        self._mode_group.addButton(self._live_radio, 4)
        mode_layout.addWidget(self._live_radio)

        self._live_diversified_radio = QRadioButton(self.tr("LIVE (Diversified)"))
        self._live_diversified_radio.setToolTip(
            self.tr("Same as LIVE, but bans exact repeats of prior run best solutions")
        )
        self._mode_group.addButton(self._live_diversified_radio, 5)
        mode_layout.addWidget(self._live_diversified_radio)

        self._live_smart_radio = QRadioButton(self.tr("LIVE (Smart)"))
        self._live_smart_radio.setToolTip(
            self.tr(
                "Diversified LIVE with auto-next after X seconds without score improvement"
            )
        )
        self._mode_group.addButton(self._live_smart_radio, 6)
        smart_row = QWidget()
        smart_row_layout = QHBoxLayout(smart_row)
        smart_row_layout.setContentsMargins(0, 0, 0, 0)
        smart_row_layout.setSpacing(6)
        smart_row_layout.addWidget(self._live_smart_radio)
        self._live_smart_help_button = ContextHelpButton(
            content_factory=self._build_live_smart_help_content
        )
        smart_row_layout.addWidget(
            self._live_smart_help_button, 0, Qt.AlignmentFlag.AlignRight
        )
        mode_layout.addWidget(smart_row)

        self._mode_group.idClicked.connect(self._on_mode_changed)
        self._live_smart_radio.setChecked(True)

        layout.addWidget(self._mode_group_box)

        # Mode-specific parameters
        self._params_stack = QStackedWidget()

        # Single Best params
        single_widget = QWidget()
        self._single_form_layout = QFormLayout(single_widget)
        self._single_form_layout.setContentsMargins(0, 0, 0, 0)

        self._single_time_limit = QDoubleSpinBox()
        self._single_time_limit.setRange(0, 3600)
        self._single_time_limit.setDecimals(1)
        self._single_time_limit.setValue(0)
        self._single_time_limit.setSpecialValueText(self.tr("No limit"))
        self._single_time_limit.setSuffix(" s")
        self._single_form_layout.addRow(self.tr("Time Limit:"), self._single_time_limit)

        self._single_slice = QDoubleSpinBox()
        self._single_slice.setRange(0.1, 60)
        self._single_slice.setDecimals(1)
        self._single_slice.setValue(1.0)
        self._single_slice.setSuffix(" s")
        self._single_form_layout.addRow(self.tr("Slice Time:"), self._single_slice)

        self._params_stack.addWidget(single_widget)

        # Timed params
        timed_widget = QWidget()
        self._timed_form_layout = QFormLayout(timed_widget)
        self._timed_form_layout.setContentsMargins(0, 0, 0, 0)

        self._timed_budget = QDoubleSpinBox()
        self._timed_budget.setRange(1, 3600)
        self._timed_budget.setDecimals(0)
        self._timed_budget.setValue(60)
        self._timed_budget.setSuffix(" s")
        self._timed_form_layout.addRow(self.tr("Total Budget:"), self._timed_budget)

        self._timed_slice = QDoubleSpinBox()
        self._timed_slice.setRange(0.1, 60)
        self._timed_slice.setDecimals(1)
        self._timed_slice.setValue(1.0)
        self._timed_slice.setSuffix(" s")
        self._timed_form_layout.addRow(self.tr("Slice Time:"), self._timed_slice)

        self._timed_per_attempt = QDoubleSpinBox()
        self._timed_per_attempt.setRange(0, 300)
        self._timed_per_attempt.setDecimals(1)
        self._timed_per_attempt.setValue(0)
        self._timed_per_attempt.setSpecialValueText(self.tr("Auto"))
        self._timed_per_attempt.setSuffix(" s")
        self._timed_form_layout.addRow(
            self.tr("Per-Attempt Cut:"), self._timed_per_attempt
        )

        self._params_stack.addWidget(timed_widget)

        # N-Best params
        nbest_widget = QWidget()
        self._nbest_form_layout = QFormLayout(nbest_widget)
        self._nbest_form_layout.setContentsMargins(0, 0, 0, 0)

        self._nbest_n = QSpinBox()
        self._nbest_n.setRange(1, 100)
        self._nbest_n.setValue(5)
        self._nbest_form_layout.addRow(self.tr("N Target:"), self._nbest_n)

        self._nbest_budget = QDoubleSpinBox()
        self._nbest_budget.setRange(0, 3600)
        self._nbest_budget.setDecimals(0)
        self._nbest_budget.setValue(0)
        self._nbest_budget.setSpecialValueText(self.tr("No limit"))
        self._nbest_budget.setSuffix(" s")
        self._nbest_form_layout.addRow(self.tr("Time Budget:"), self._nbest_budget)

        self._nbest_per_attempt = QDoubleSpinBox()
        self._nbest_per_attempt.setRange(0, 300)
        self._nbest_per_attempt.setDecimals(1)
        self._nbest_per_attempt.setValue(5)
        self._nbest_per_attempt.setSuffix(" s")
        self._nbest_form_layout.addRow(
            self.tr("Per-Attempt Cut:"), self._nbest_per_attempt
        )

        self._nbest_slice = QDoubleSpinBox()
        self._nbest_slice.setRange(0.1, 60)
        self._nbest_slice.setDecimals(1)
        self._nbest_slice.setValue(1.0)
        self._nbest_slice.setSuffix(" s")
        self._nbest_form_layout.addRow(self.tr("Slice Time:"), self._nbest_slice)

        self._nbest_patience = QSpinBox()
        self._nbest_patience.setRange(0, 100)
        self._nbest_patience.setValue(0)
        self._nbest_patience.setSpecialValueText(self.tr("Disabled"))
        self._nbest_form_layout.addRow(self.tr("Stall Patience:"), self._nbest_patience)

        self._params_stack.addWidget(nbest_widget)

        # TEST params
        test_widget = QWidget()
        self._test_form_layout = QFormLayout(test_widget)
        self._test_form_layout.setContentsMargins(0, 0, 0, 0)

        self._params_stack.addWidget(test_widget)

        # LIVE params
        live_widget = QWidget()
        self._live_form_layout = QFormLayout(live_widget)
        self._live_form_layout.setContentsMargins(0, 0, 0, 0)

        self._live_auto_next_time = QSpinBox()
        self._live_auto_next_time.setRange(0, 3600)
        self._live_auto_next_time.setValue(0)
        self._live_auto_next_time.setSuffix(" s")
        self._live_form_layout.addRow(
            self.tr("AutoNext Time:"), self._live_auto_next_time
        )

        self._live_auto_next_penalty = QSpinBox()
        self._live_auto_next_penalty.setRange(0, 1_000_000)
        self._live_auto_next_penalty.setValue(0)
        self._live_form_layout.addRow(
            self.tr("AutoNext Penalty ≤"), self._live_auto_next_penalty
        )

        set_widget = QWidget()
        set_layout = QHBoxLayout(set_widget)
        set_layout.setContentsMargins(0, 0, 0, 0)
        set_layout.addStretch()
        self._live_autonext_set_button = QPushButton(self.tr("SET"))
        self._live_autonext_set_button.setEnabled(False)
        self._live_autonext_set_button.clicked.connect(self._on_autonext_set_clicked)
        set_layout.addWidget(self._live_autonext_set_button)
        self._live_form_layout.addRow("", set_widget)

        self._params_stack.addWidget(live_widget)

        # LIVE (Diversified) params
        div_widget = QWidget()
        self._div_form_layout = QFormLayout(div_widget)
        self._div_form_layout.setContentsMargins(0, 0, 0, 0)

        self._div_auto_next_time_base = QSpinBox()
        self._div_auto_next_time_base.setRange(0, 3600)
        self._div_auto_next_time_base.setValue(0)
        self._div_auto_next_time_base.setSuffix(" s")
        self._div_form_layout.addRow(
            self.tr("AutoNext Time Base:"), self._div_auto_next_time_base
        )

        self._div_auto_next_penalty_base = QSpinBox()
        self._div_auto_next_penalty_base.setRange(0, 1_000_000)
        self._div_auto_next_penalty_base.setValue(0)
        self._div_form_layout.addRow(
            self.tr("AutoNext Penalty Base ≤"), self._div_auto_next_penalty_base
        )

        self._div_auto_next_time_step = QSpinBox()
        self._div_auto_next_time_step.setRange(0, 3600)
        self._div_auto_next_time_step.setValue(0)
        self._div_auto_next_time_step.setSuffix(" s")
        self._div_form_layout.addRow(
            self.tr("AutoNext Time Step:"), self._div_auto_next_time_step
        )

        self._div_auto_next_time_max = QSpinBox()
        self._div_auto_next_time_max.setRange(0, 3600)
        self._div_auto_next_time_max.setValue(0)
        self._div_auto_next_time_max.setSuffix(" s")
        self._div_form_layout.addRow(
            self.tr("AutoNext Time Max:"), self._div_auto_next_time_max
        )

        self._div_auto_next_penalty_step = QSpinBox()
        self._div_auto_next_penalty_step.setRange(0, 1_000_000)
        self._div_auto_next_penalty_step.setValue(0)
        self._div_form_layout.addRow(
            self.tr("AutoNext Penalty Step:"), self._div_auto_next_penalty_step
        )

        self._div_auto_next_penalty_max = QSpinBox()
        self._div_auto_next_penalty_max.setRange(0, 1_000_000)
        self._div_auto_next_penalty_max.setValue(0)
        self._div_form_layout.addRow(
            self.tr("AutoNext Penalty Max:"), self._div_auto_next_penalty_max
        )

        div_set_widget = QWidget()
        div_set_layout = QHBoxLayout(div_set_widget)
        div_set_layout.setContentsMargins(0, 0, 0, 0)
        div_set_layout.addStretch()
        self._div_autonext_set_button = QPushButton(self.tr("SET"))
        self._div_autonext_set_button.setEnabled(False)
        self._div_autonext_set_button.clicked.connect(self._on_autonext_set_clicked)
        div_set_layout.addWidget(self._div_autonext_set_button)
        self._div_form_layout.addRow("", div_set_widget)

        self._params_stack.addWidget(div_widget)

        # LIVE (Smart) params
        smart_widget = QWidget()
        self._smart_form_layout = QFormLayout(smart_widget)
        self._smart_form_layout.setContentsMargins(0, 0, 0, 0)

        self._smart_auto_next_time = QSpinBox()
        self._smart_auto_next_time.setRange(0, 3600)
        self._smart_auto_next_time.setValue(20)
        self._smart_auto_next_time.setSuffix(" s")
        self._smart_form_layout.addRow(
            self.tr("No-Improve Time:"), self._smart_auto_next_time
        )

        self._smart_auto_next_time_max = QSpinBox()
        self._smart_auto_next_time_max.setRange(0, 3600)
        self._smart_auto_next_time_max.setValue(100)
        self._smart_auto_next_time_max.setSuffix(" s")
        self._smart_form_layout.addRow(
            self.tr("Max Improve Time:"), self._smart_auto_next_time_max
        )

        smart_set_widget = QWidget()
        smart_set_layout = QHBoxLayout(smart_set_widget)
        smart_set_layout.setContentsMargins(0, 0, 0, 0)
        smart_set_layout.addStretch()
        self._smart_autonext_set_button = QPushButton(self.tr("SET"))
        self._smart_autonext_set_button.setEnabled(False)
        self._smart_autonext_set_button.clicked.connect(self._on_autonext_set_clicked)
        smart_set_layout.addWidget(self._smart_autonext_set_button)
        self._smart_form_layout.addRow("", smart_set_widget)

        self._params_stack.addWidget(smart_widget)

        layout.addWidget(self._params_stack)

        # Engine settings (collapsible)
        self._engine_group = QGroupBox(self.tr("Engine Settings"))
        self._engine_group.setCheckable(True)
        self._engine_group.setChecked(True)
        self._engine_form_layout = QFormLayout(self._engine_group)

        self._workers_spin = QSpinBox()
        self._workers_spin.setRange(1, os.cpu_count() or 8)
        self._workers_spin.setValue(os.cpu_count() or 8)
        self._workers_label = QLabel(self.tr("Workers:"))
        self._engine_form_layout.addRow(self._workers_label, self._workers_spin)

        self._seed_spin = QSpinBox()
        self._seed_spin.setRange(0, 999999)
        self._seed_spin.setValue(1)
        self._seed_label = QLabel(self.tr("Random Seed:"))
        self._engine_form_layout.addRow(self._seed_label, self._seed_spin)

        self._deterministic_check = QCheckBox()
        self._deterministic_check.setChecked(False)
        self._deterministic_check.stateChanged.connect(self._on_deterministic_changed)
        self._deterministic_label = QLabel(self.tr("Deterministic:"))
        self._engine_form_layout.addRow(
            self._deterministic_label, self._deterministic_check
        )

        layout.addWidget(self._engine_group)

        # Embedded action controls (can be hidden when promoted to main header).
        self._action_controls_widget = QWidget()
        action_controls_layout = QVBoxLayout(self._action_controls_widget)
        action_controls_layout.setContentsMargins(0, 0, 0, 0)
        action_controls_layout.setSpacing(8)

        self._start_button = QPushButton(self.tr("START"))
        self._start_button.setProperty("role", "primary")
        self._start_button.clicked.connect(self._on_start_clicked)
        action_controls_layout.addWidget(self._start_button)

        action_row = QHBoxLayout()

        self._stop_button = QPushButton(self.tr("Stop"))
        self._stop_button.setEnabled(False)
        self._stop_button.setProperty("role", "danger")
        self._stop_button.clicked.connect(self._on_stop_clicked)
        action_row.addWidget(self._stop_button)

        self._next_button = QPushButton(self.tr("Next"))
        self._next_button.setEnabled(False)
        self._next_button.setProperty("role", "info")
        self._next_button.clicked.connect(self._on_next_clicked)
        action_row.addWidget(self._next_button)

        action_controls_layout.addLayout(action_row)
        layout.addWidget(self._action_controls_widget)

        # Apply initial visibility for LIVE (Smart) as the default mode.
        self._on_mode_changed(self._mode_group.checkedId())

    def _on_mode_changed(self, button_id: int) -> None:
        """Handle mode selection change."""
        self._params_stack.setCurrentIndex(button_id)
        self._update_button_texts()
        self._live_autonext_set_button.setEnabled(self._is_running and button_id == 4)
        self._div_autonext_set_button.setEnabled(self._is_running and button_id == 5)
        self._smart_autonext_set_button.setEnabled(self._is_running and button_id == 6)
        self._apply_mode_visibility(button_id)
        self.config_changed.emit()

    def _apply_mode_visibility(self, mode_id: int) -> None:
        # TEST mode contract: only Seed + TopN are visible; hide worker/determinism knobs.
        hide_engine_knobs = int(mode_id) == 3
        self._workers_label.setVisible(not hide_engine_knobs)
        self._workers_spin.setVisible(not hide_engine_knobs)
        self._deterministic_label.setVisible(not hide_engine_knobs)
        self._deterministic_check.setVisible(not hide_engine_knobs)

    def _on_deterministic_changed(self, state: int) -> None:
        """Handle deterministic checkbox change."""
        if state == Qt.CheckState.Checked.value:
            self._workers_spin.setValue(1)
            self._workers_spin.setEnabled(False)
        else:
            self._workers_spin.setEnabled(True)

    def _on_start_clicked(self) -> None:
        """Handle start button click."""
        if not self._is_running:
            self.start_requested.emit()

    def _on_stop_clicked(self) -> None:
        if self._is_running:
            self.stop_requested.emit()

    def _on_next_clicked(self) -> None:
        if self._is_running and self._mode_group.checkedId() in (4, 5, 6):
            self.next_requested.emit()

    def _on_autonext_set_clicked(self) -> None:
        mode_id = self._mode_group.checkedId()
        if not self._is_running or mode_id not in (4, 5, 6):
            return
        if mode_id == 4:
            time_base = int(self._live_auto_next_time.value())
            penalty_base = int(self._live_auto_next_penalty.value())
        elif mode_id == 5:
            time_base = int(self._div_auto_next_time_base.value())
            penalty_base = int(self._div_auto_next_penalty_base.value())
        else:
            time_base = int(self._smart_auto_next_time.value())
            penalty_base = 0
        self.autonext_set_requested.emit(
            time_base,
            penalty_base,
        )

    def set_running(self, running: bool) -> None:
        """Set the running state."""
        self._is_running = running
        self._start_button.setEnabled(not running)
        self._stop_button.setEnabled(running)
        mode_id = self._mode_group.checkedId()
        self._next_button.setEnabled(running and mode_id in (4, 5, 6))
        self._live_autonext_set_button.setEnabled(running and mode_id == 4)
        self._div_autonext_set_button.setEnabled(running and mode_id == 5)
        self._smart_autonext_set_button.setEnabled(running and mode_id == 6)
        if running:
            self._start_button.setText(self.tr("SOLVING..."))
        else:
            self._update_button_texts()

    def _update_button_texts(self) -> None:
        mode_id = self._mode_group.checkedId()
        if mode_id == 3:
            self._start_button.setText(self.tr("START TEST"))
        elif mode_id == 4:
            self._start_button.setText(self.tr("START LIVE"))
        elif mode_id == 5:
            self._start_button.setText(self.tr("START LIVE (DIVERSIFIED)"))
        elif mode_id == 6:
            self._start_button.setText(self.tr("START LIVE (SMART)"))
        else:
            self._start_button.setText(self.tr("START"))

    def _build_live_smart_help_content(self) -> ContextHelpContent:
        return ContextHelpContent(
            short_hint=self.tr(
                "Automatically triggers Next if no improvement arrives after the first solution."
            ),
            title=self.tr("How Does LIVE (Smart) Work?"),
            intro_text=self.tr(
                "This mode first finds a solution. Then it keeps searching for a better score for a while and moves to automatic Next when needed."
            ),
            detail_lines=(
                self.tr("1) It searches normally until the first solution is found."),
                self.tr("2) Every score improvement resets the waiting timer."),
                self.tr(
                    "3) If no improvement arrives during No-Improve Time, automatic Next runs."
                ),
                self.tr("4) If Max Improve Time expires, Next also runs."),
                self.tr(
                    "5) The next run applies diversity so it does not retry the exact same best result."
                ),
            ),
            visual_title=self.tr("Quick Flow"),
            visual_lines=(
                self.tr("FINDING_FIRST -> First solution is found"),
                self.tr("IMPROVING -> Searches for a better score"),
                self.tr("No improvement (X sec) or max time reached -> NEXT"),
                self.tr("A new run starts with a new seed and diversity"),
            ),
            closing_note=self.tr("Tip: X is the No-Improve Time value."),
        )

    @staticmethod
    def _normalize_top_n(value: Any, fallback: int = 20) -> int:
        try:
            candidate = int(value)
        except Exception:
            candidate = int(fallback)
        return max(1, min(100, int(candidate)))

    def set_global_top_n(self, top_n: int, *, emit_changed: bool = False) -> None:
        normalized = self._normalize_top_n(top_n, fallback=self._global_top_n)
        if normalized == self._global_top_n:
            return
        self._global_top_n = normalized
        if emit_changed:
            self.config_changed.emit()

    def global_top_n(self) -> int:
        return int(self._global_top_n)

    def get_solve_config(self) -> Dict[str, Any]:
        """Get the solve configuration."""
        mode_id = self._mode_group.checkedId()

        mode = "live"
        params: Dict[str, Any] = {}

        if mode_id == 0:  # Single Best
            mode = "single_best"
            time_limit = self._single_time_limit.value()
            if time_limit > 0:
                params["time_limit_s"] = time_limit
            params["slice_time_s"] = self._single_slice.value()
        elif mode_id == 1:  # Timed
            mode = "timed"
            params["total_time_budget_s"] = self._timed_budget.value()
            params["slice_time_s"] = self._timed_slice.value()
            per_attempt = self._timed_per_attempt.value()
            if per_attempt > 0:
                params["per_attempt_cut_time_s"] = per_attempt
        elif mode_id == 2:  # N-Best
            mode = "n_best"
            params["n_best"] = self._nbest_n.value()
            budget = self._nbest_budget.value()
            if budget > 0:
                params["total_time_budget_s"] = budget
            per_attempt = self._nbest_per_attempt.value()
            if per_attempt > 0:
                params["per_attempt_cut_time_s"] = per_attempt
            patience = self._nbest_patience.value()
            if patience > 0:
                params["stall_patience"] = patience
            params["slice_time_s"] = self._nbest_slice.value()
        elif mode_id == 3:  # TEST
            mode = "test"
            params["top_n"] = int(self._global_top_n)
        elif mode_id == 4:  # LIVE (Standard)
            mode = "live"
            params["top_n"] = int(self._global_top_n)
            params["auto_next_time_sec"] = self._live_auto_next_time.value()
            params["auto_next_penalty_threshold"] = self._live_auto_next_penalty.value()
            params["auto_next_time_base_sec"] = self._live_auto_next_time.value()
            params["auto_next_penalty_base"] = self._live_auto_next_penalty.value()
        elif mode_id == 5:  # LIVE (Diversified)
            mode = "live_diversified"
            params["top_n"] = int(self._global_top_n)
            params["auto_next_time_base_sec"] = self._div_auto_next_time_base.value()
            params["auto_next_time_step_sec"] = self._div_auto_next_time_step.value()
            params["auto_next_time_max_sec"] = self._div_auto_next_time_max.value()
            params["auto_next_penalty_base"] = self._div_auto_next_penalty_base.value()
            params["auto_next_penalty_step"] = self._div_auto_next_penalty_step.value()
            params["auto_next_penalty_max"] = self._div_auto_next_penalty_max.value()
            # Backwards-compatible base keys (treated as base).
            params["auto_next_time_sec"] = self._div_auto_next_time_base.value()
            params["auto_next_penalty_threshold"] = (
                self._div_auto_next_penalty_base.value()
            )
        elif mode_id == 6:  # LIVE (Smart)
            mode = "live_smart"
            params["top_n"] = int(self._global_top_n)
            params["auto_next_time_sec"] = self._smart_auto_next_time.value()
            params["auto_next_time_max_sec"] = self._smart_auto_next_time_max.value()
            params["auto_next_penalty_threshold"] = 0
        else:  # Fallback to live
            mode = "live"
            params["top_n"] = int(self._global_top_n)
            params["auto_next_time_sec"] = self._live_auto_next_time.value()
            params["auto_next_penalty_threshold"] = self._live_auto_next_penalty.value()

        config = SolveModeConfig(
            mode=mode,
            deterministic=self._deterministic_check.isChecked(),
            num_search_workers=self._workers_spin.value(),
            random_seed=self._seed_spin.value(),
            params=params,
        )
        return config.to_dict()

    @staticmethod
    def _safe_int(value: Any, fallback: int) -> int:
        try:
            return int(value)
        except Exception:
            return int(fallback)

    @staticmethod
    def _safe_float(value: Any, fallback: float) -> float:
        try:
            return float(value)
        except Exception:
            return float(fallback)

    @staticmethod
    def _set_spin_clamped(spin: QSpinBox, value: Any) -> None:
        candidate = SolveModePanel._safe_int(value, spin.value())
        spin.setValue(max(int(spin.minimum()), min(int(spin.maximum()), candidate)))

    @staticmethod
    def _set_double_spin_clamped(spin: QDoubleSpinBox, value: Any) -> None:
        candidate = SolveModePanel._safe_float(value, spin.value())
        spin.setValue(max(float(spin.minimum()), min(float(spin.maximum()), candidate)))

    def set_solve_config(
        self, config: Dict[str, Any], *, emit_changed: bool = True
    ) -> bool:
        """Apply solve configuration from an external profile payload."""
        if not isinstance(config, dict):
            return False

        mode_value = str(config.get("mode") or "live").strip().lower()
        mode_to_id = {
            "single_best": 0,
            "timed": 1,
            "n_best": 2,
            "test": 3,
            "live": 4,
            "live_diversified": 5,
            "live_smart": 6,
        }
        mode_id = mode_to_id.get(mode_value, 4)
        mode_button = self._mode_group.button(mode_id)
        if mode_button is None:
            return False

        self.blockSignals(True)
        mode_button.blockSignals(True)
        try:
            mode_button.setChecked(True)
            self._params_stack.setCurrentIndex(mode_id)
            self._apply_mode_visibility(mode_id)
            self._update_button_texts()

            self._set_spin_clamped(
                self._seed_spin, config.get("random_seed", self._seed_spin.value())
            )
            self._set_spin_clamped(
                self._workers_spin,
                config.get("num_search_workers", self._workers_spin.value()),
            )
            self._deterministic_check.setChecked(
                bool(config.get("deterministic", self._deterministic_check.isChecked()))
            )
            self._on_deterministic_changed(self._deterministic_check.checkState().value)

            self._set_double_spin_clamped(
                self._single_time_limit,
                config.get("time_limit_s", self._single_time_limit.value()),
            )
            self._set_double_spin_clamped(
                self._single_slice,
                config.get("slice_time_s", self._single_slice.value()),
            )

            self._set_double_spin_clamped(
                self._timed_budget,
                config.get("total_time_budget_s", self._timed_budget.value()),
            )
            self._set_double_spin_clamped(
                self._timed_slice, config.get("slice_time_s", self._timed_slice.value())
            )
            self._set_double_spin_clamped(
                self._timed_per_attempt,
                config.get("per_attempt_cut_time_s", self._timed_per_attempt.value()),
            )

            self._set_spin_clamped(
                self._nbest_n, config.get("n_best", self._nbest_n.value())
            )
            self._set_double_spin_clamped(
                self._nbest_budget,
                config.get("total_time_budget_s", self._nbest_budget.value()),
            )
            self._set_double_spin_clamped(
                self._nbest_per_attempt,
                config.get("per_attempt_cut_time_s", self._nbest_per_attempt.value()),
            )
            self._set_double_spin_clamped(
                self._nbest_slice, config.get("slice_time_s", self._nbest_slice.value())
            )
            self._set_spin_clamped(
                self._nbest_patience,
                config.get("stall_patience", self._nbest_patience.value()),
            )

            self._set_spin_clamped(
                self._live_auto_next_time,
                config.get("auto_next_time_sec", self._live_auto_next_time.value()),
            )
            self._set_spin_clamped(
                self._live_auto_next_penalty,
                config.get(
                    "auto_next_penalty_threshold", self._live_auto_next_penalty.value()
                ),
            )

            self._set_spin_clamped(
                self._div_auto_next_time_base,
                config.get(
                    "auto_next_time_base_sec",
                    config.get(
                        "auto_next_time_sec", self._div_auto_next_time_base.value()
                    ),
                ),
            )
            self._set_spin_clamped(
                self._div_auto_next_time_step,
                config.get(
                    "auto_next_time_step_sec", self._div_auto_next_time_step.value()
                ),
            )
            self._set_spin_clamped(
                self._div_auto_next_time_max,
                config.get(
                    "auto_next_time_max_sec", self._div_auto_next_time_max.value()
                ),
            )
            self._set_spin_clamped(
                self._div_auto_next_penalty_base,
                config.get(
                    "auto_next_penalty_base",
                    config.get(
                        "auto_next_penalty_threshold",
                        self._div_auto_next_penalty_base.value(),
                    ),
                ),
            )
            self._set_spin_clamped(
                self._div_auto_next_penalty_step,
                config.get(
                    "auto_next_penalty_step", self._div_auto_next_penalty_step.value()
                ),
            )
            self._set_spin_clamped(
                self._div_auto_next_penalty_max,
                config.get(
                    "auto_next_penalty_max", self._div_auto_next_penalty_max.value()
                ),
            )

            self._set_spin_clamped(
                self._smart_auto_next_time,
                config.get("auto_next_time_sec", self._smart_auto_next_time.value()),
            )
            self._set_spin_clamped(
                self._smart_auto_next_time_max,
                config.get(
                    "auto_next_time_max_sec", self._smart_auto_next_time_max.value()
                ),
            )

            if "engine_settings_expanded" in config:
                self._engine_group.setChecked(
                    bool(config.get("engine_settings_expanded"))
                )
        finally:
            mode_button.blockSignals(False)
            self.blockSignals(False)

        if emit_changed:
            self.config_changed.emit()
        return True

    def get_live_diversified_autonext_config(self) -> Dict[str, int]:
        return {
            "auto_next_time_base_sec": int(self._div_auto_next_time_base.value()),
            "auto_next_time_step_sec": int(self._div_auto_next_time_step.value()),
            "auto_next_time_max_sec": int(self._div_auto_next_time_max.value()),
            "auto_next_penalty_base": int(self._div_auto_next_penalty_base.value()),
            "auto_next_penalty_step": int(self._div_auto_next_penalty_step.value()),
            "auto_next_penalty_max": int(self._div_auto_next_penalty_max.value()),
        }

    def get_live_smart_autonext_config(self) -> Dict[str, int]:
        return {
            "auto_next_time_sec": int(self._smart_auto_next_time.value()),
            "auto_next_time_max_sec": int(self._smart_auto_next_time_max.value()),
        }

    def set_seed(self, seed: int) -> None:
        self._seed_spin.setValue(int(seed))

    def set_action_controls_visible(self, visible: bool) -> None:
        self._action_controls_widget.setVisible(bool(visible))

    def set_config_editable(self, editable: bool) -> None:
        self._config_editable = bool(editable)
        self._mode_group_box.setEnabled(self._config_editable)
        self._engine_group.setEnabled(self._config_editable)
        runtime_editable = self._config_editable or self._is_running
        for runtime_spin in (
            self._live_auto_next_time,
            self._live_auto_next_penalty,
            self._div_auto_next_time_base,
            self._div_auto_next_penalty_base,
            self._div_auto_next_time_step,
            self._div_auto_next_time_max,
            self._div_auto_next_penalty_step,
            self._div_auto_next_penalty_max,
            self._smart_auto_next_time,
            self._smart_auto_next_time_max,
        ):
            runtime_spin.setEnabled(runtime_editable)
        mode_id = self._mode_group.checkedId()
        self._live_autonext_set_button.setEnabled(self._is_running and mode_id == 4)
        self._div_autonext_set_button.setEnabled(self._is_running and mode_id == 5)
        self._smart_autonext_set_button.setEnabled(self._is_running and mode_id == 6)

    def start_button_text(self) -> str:
        return str(self._start_button.text())

    def set_compact_mode(self, compact: bool) -> None:
        self._compact_mode = bool(compact)
        self.setProperty("compactMode", self._compact_mode)
        layout = self.layout()
        if isinstance(layout, QVBoxLayout):
            layout.setSpacing(8 if self._compact_mode else 12)
        if self._compact_mode and not self._is_running:
            self._engine_group.setChecked(False)
        elif not self._compact_mode:
            self._engine_group.setChecked(True)

    def set_viewport_class(self, viewport: ViewportClass) -> None:
        self._viewport_class = viewport

    @staticmethod
    def _set_form_row_label(layout: QFormLayout, field: QWidget, text: str) -> None:
        label = layout.labelForField(field)
        if isinstance(label, QLabel):
            label.setText(text)

    def retranslate_ui(self) -> None:
        self.setTitle(self.tr("Solve Mode"))
        self._mode_group_box.setTitle(self.tr("Mode"))

        self._single_best_radio.setText(self.tr("Single Best (Deprecated)"))
        self._single_best_radio.setToolTip(self.tr("Deprecated. Use LIVE or TEST."))
        self._timed_radio.setText(self.tr("Timed (Deprecated)"))
        self._timed_radio.setToolTip(self.tr("Deprecated. Use LIVE or TEST."))
        self._n_best_radio.setText(self.tr("N-Best (Deprecated)"))
        self._n_best_radio.setToolTip(self.tr("Deprecated. Use LIVE or TEST."))
        self._test_radio.setText(self.tr("TEST (Stream Feasible)"))
        self._test_radio.setToolTip(
            self.tr("Objective OFF; stream every feasible solution until Stop")
        )
        self._live_radio.setText(self.tr("LIVE (Improve + Next)"))
        self._live_radio.setToolTip(
            self.tr("Objective ON; improve until Next triggers a new run")
        )
        self._live_diversified_radio.setText(self.tr("LIVE (Diversified)"))
        self._live_diversified_radio.setToolTip(
            self.tr("Same as LIVE, but bans exact repeats of prior run best solutions")
        )
        self._live_smart_radio.setText(self.tr("LIVE (Smart)"))
        self._live_smart_radio.setToolTip(
            self.tr(
                "Diversified LIVE with auto-next after X seconds without score improvement"
            )
        )
        self._live_smart_help_button.set_content(self._build_live_smart_help_content())

        self._single_time_limit.setSpecialValueText(self.tr("No limit"))
        self._timed_per_attempt.setSpecialValueText(self.tr("Auto"))
        self._nbest_budget.setSpecialValueText(self.tr("No limit"))
        self._nbest_patience.setSpecialValueText(self.tr("Disabled"))

        self._set_form_row_label(
            self._single_form_layout, self._single_time_limit, self.tr("Time Limit:")
        )
        self._set_form_row_label(
            self._single_form_layout, self._single_slice, self.tr("Slice Time:")
        )
        self._set_form_row_label(
            self._timed_form_layout, self._timed_budget, self.tr("Total Budget:")
        )
        self._set_form_row_label(
            self._timed_form_layout, self._timed_slice, self.tr("Slice Time:")
        )
        self._set_form_row_label(
            self._timed_form_layout,
            self._timed_per_attempt,
            self.tr("Per-Attempt Cut:"),
        )
        self._set_form_row_label(
            self._nbest_form_layout, self._nbest_n, self.tr("N Target:")
        )
        self._set_form_row_label(
            self._nbest_form_layout, self._nbest_budget, self.tr("Time Budget:")
        )
        self._set_form_row_label(
            self._nbest_form_layout,
            self._nbest_per_attempt,
            self.tr("Per-Attempt Cut:"),
        )
        self._set_form_row_label(
            self._nbest_form_layout, self._nbest_slice, self.tr("Slice Time:")
        )
        self._set_form_row_label(
            self._nbest_form_layout, self._nbest_patience, self.tr("Stall Patience:")
        )
        self._set_form_row_label(
            self._live_form_layout, self._live_auto_next_time, self.tr("AutoNext Time:")
        )
        self._set_form_row_label(
            self._live_form_layout,
            self._live_auto_next_penalty,
            self.tr("AutoNext Penalty ≤"),
        )
        self._set_form_row_label(
            self._div_form_layout,
            self._div_auto_next_time_base,
            self.tr("AutoNext Time Base:"),
        )
        self._set_form_row_label(
            self._div_form_layout,
            self._div_auto_next_penalty_base,
            self.tr("AutoNext Penalty Base ≤"),
        )
        self._set_form_row_label(
            self._div_form_layout,
            self._div_auto_next_time_step,
            self.tr("AutoNext Time Step:"),
        )
        self._set_form_row_label(
            self._div_form_layout,
            self._div_auto_next_time_max,
            self.tr("AutoNext Time Max:"),
        )
        self._set_form_row_label(
            self._div_form_layout,
            self._div_auto_next_penalty_step,
            self.tr("AutoNext Penalty Step:"),
        )
        self._set_form_row_label(
            self._div_form_layout,
            self._div_auto_next_penalty_max,
            self.tr("AutoNext Penalty Max:"),
        )
        self._set_form_row_label(
            self._smart_form_layout,
            self._smart_auto_next_time,
            self.tr("No-Improve Time:"),
        )
        self._set_form_row_label(
            self._smart_form_layout,
            self._smart_auto_next_time_max,
            self.tr("Max Improve Time:"),
        )

        self._live_autonext_set_button.setText(self.tr("SET"))
        self._div_autonext_set_button.setText(self.tr("SET"))
        self._smart_autonext_set_button.setText(self.tr("SET"))
        self._engine_group.setTitle(self.tr("Engine Settings"))
        self._workers_label.setText(self.tr("Workers:"))
        self._seed_label.setText(self.tr("Random Seed:"))
        self._deterministic_label.setText(self.tr("Deterministic:"))
        self._stop_button.setText(self.tr("Stop"))
        self._next_button.setText(self.tr("Next"))
        self._update_button_texts()
