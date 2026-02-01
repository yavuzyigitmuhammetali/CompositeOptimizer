"""
Solve Mode configuration panel.
"""
from __future__ import annotations

import os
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
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        self.setTitle(self.tr("Solve Mode"))

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Mode selection
        mode_group = QGroupBox(self.tr("Mode"))
        mode_layout = QVBoxLayout(mode_group)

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
        self._test_radio.setToolTip(self.tr("Objective OFF; stream every feasible solution until Stop"))
        self._mode_group.addButton(self._test_radio, 3)
        mode_layout.addWidget(self._test_radio)

        self._live_radio = QRadioButton(self.tr("LIVE (Improve + Next)"))
        self._live_radio.setToolTip(self.tr("Objective ON; improve until Next triggers a new run"))
        self._mode_group.addButton(self._live_radio, 4)
        mode_layout.addWidget(self._live_radio)

        self._live_diversified_radio = QRadioButton(self.tr("LIVE (Diversified)"))
        self._live_diversified_radio.setToolTip(
            self.tr("Same as LIVE, but bans exact repeats of prior run best solutions")
        )
        self._mode_group.addButton(self._live_diversified_radio, 5)
        mode_layout.addWidget(self._live_diversified_radio)

        self._mode_group.idClicked.connect(self._on_mode_changed)
        self._live_radio.setChecked(True)

        layout.addWidget(mode_group)

        # Mode-specific parameters
        self._params_stack = QStackedWidget()

        # Single Best params
        single_widget = QWidget()
        single_layout = QFormLayout(single_widget)
        single_layout.setContentsMargins(0, 0, 0, 0)

        self._single_time_limit = QDoubleSpinBox()
        self._single_time_limit.setRange(0, 3600)
        self._single_time_limit.setDecimals(1)
        self._single_time_limit.setValue(0)
        self._single_time_limit.setSpecialValueText(self.tr("No limit"))
        self._single_time_limit.setSuffix(" s")
        single_layout.addRow(self.tr("Time Limit:"), self._single_time_limit)

        self._single_slice = QDoubleSpinBox()
        self._single_slice.setRange(0.1, 60)
        self._single_slice.setDecimals(1)
        self._single_slice.setValue(1.0)
        self._single_slice.setSuffix(" s")
        single_layout.addRow(self.tr("Slice Time:"), self._single_slice)

        self._params_stack.addWidget(single_widget)

        # Timed params
        timed_widget = QWidget()
        timed_layout = QFormLayout(timed_widget)
        timed_layout.setContentsMargins(0, 0, 0, 0)

        self._timed_budget = QDoubleSpinBox()
        self._timed_budget.setRange(1, 3600)
        self._timed_budget.setDecimals(0)
        self._timed_budget.setValue(60)
        self._timed_budget.setSuffix(" s")
        timed_layout.addRow(self.tr("Total Budget:"), self._timed_budget)

        self._timed_slice = QDoubleSpinBox()
        self._timed_slice.setRange(0.1, 60)
        self._timed_slice.setDecimals(1)
        self._timed_slice.setValue(1.0)
        self._timed_slice.setSuffix(" s")
        timed_layout.addRow(self.tr("Slice Time:"), self._timed_slice)

        self._timed_per_attempt = QDoubleSpinBox()
        self._timed_per_attempt.setRange(0, 300)
        self._timed_per_attempt.setDecimals(1)
        self._timed_per_attempt.setValue(0)
        self._timed_per_attempt.setSpecialValueText(self.tr("Auto"))
        self._timed_per_attempt.setSuffix(" s")
        timed_layout.addRow(self.tr("Per-Attempt Cut:"), self._timed_per_attempt)

        self._params_stack.addWidget(timed_widget)

        # N-Best params
        nbest_widget = QWidget()
        nbest_layout = QFormLayout(nbest_widget)
        nbest_layout.setContentsMargins(0, 0, 0, 0)

        self._nbest_n = QSpinBox()
        self._nbest_n.setRange(1, 100)
        self._nbest_n.setValue(5)
        nbest_layout.addRow(self.tr("N Target:"), self._nbest_n)

        self._nbest_budget = QDoubleSpinBox()
        self._nbest_budget.setRange(0, 3600)
        self._nbest_budget.setDecimals(0)
        self._nbest_budget.setValue(0)
        self._nbest_budget.setSpecialValueText(self.tr("No limit"))
        self._nbest_budget.setSuffix(" s")
        nbest_layout.addRow(self.tr("Time Budget:"), self._nbest_budget)

        self._nbest_per_attempt = QDoubleSpinBox()
        self._nbest_per_attempt.setRange(0, 300)
        self._nbest_per_attempt.setDecimals(1)
        self._nbest_per_attempt.setValue(5)
        self._nbest_per_attempt.setSuffix(" s")
        nbest_layout.addRow(self.tr("Per-Attempt Cut:"), self._nbest_per_attempt)

        self._nbest_slice = QDoubleSpinBox()
        self._nbest_slice.setRange(0.1, 60)
        self._nbest_slice.setDecimals(1)
        self._nbest_slice.setValue(1.0)
        self._nbest_slice.setSuffix(" s")
        nbest_layout.addRow(self.tr("Slice Time:"), self._nbest_slice)

        self._nbest_patience = QSpinBox()
        self._nbest_patience.setRange(0, 100)
        self._nbest_patience.setValue(0)
        self._nbest_patience.setSpecialValueText(self.tr("Disabled"))
        nbest_layout.addRow(self.tr("Stall Patience:"), self._nbest_patience)

        self._params_stack.addWidget(nbest_widget)

        # TEST params
        test_widget = QWidget()
        test_layout = QFormLayout(test_widget)
        test_layout.setContentsMargins(0, 0, 0, 0)

        self._test_topn = QSpinBox()
        self._test_topn.setRange(1, 100)
        self._test_topn.setValue(10)
        test_layout.addRow(self.tr("TopN:"), self._test_topn)

        self._params_stack.addWidget(test_widget)

        # LIVE params
        live_widget = QWidget()
        live_layout = QFormLayout(live_widget)
        live_layout.setContentsMargins(0, 0, 0, 0)

        self._live_topn = QSpinBox()
        self._live_topn.setRange(1, 100)
        self._live_topn.setValue(10)
        live_layout.addRow(self.tr("TopN:"), self._live_topn)

        self._live_auto_next_time = QSpinBox()
        self._live_auto_next_time.setRange(0, 3600)
        self._live_auto_next_time.setValue(0)
        self._live_auto_next_time.setSuffix(" s")
        live_layout.addRow(self.tr("AutoNext Time:"), self._live_auto_next_time)

        self._live_auto_next_penalty = QSpinBox()
        self._live_auto_next_penalty.setRange(0, 1_000_000)
        self._live_auto_next_penalty.setValue(0)
        live_layout.addRow(self.tr("AutoNext Penalty ≤"), self._live_auto_next_penalty)

        set_widget = QWidget()
        set_layout = QHBoxLayout(set_widget)
        set_layout.setContentsMargins(0, 0, 0, 0)
        set_layout.addStretch()
        self._live_autonext_set_button = QPushButton(self.tr("SET"))
        self._live_autonext_set_button.setEnabled(False)
        self._live_autonext_set_button.clicked.connect(self._on_autonext_set_clicked)
        set_layout.addWidget(self._live_autonext_set_button)
        live_layout.addRow("", set_widget)

        self._params_stack.addWidget(live_widget)

        # LIVE (Diversified) params
        div_widget = QWidget()
        div_layout = QFormLayout(div_widget)
        div_layout.setContentsMargins(0, 0, 0, 0)

        self._div_topn = QSpinBox()
        self._div_topn.setRange(1, 100)
        self._div_topn.setValue(10)
        div_layout.addRow(self.tr("TopN:"), self._div_topn)

        self._div_auto_next_time_base = QSpinBox()
        self._div_auto_next_time_base.setRange(0, 3600)
        self._div_auto_next_time_base.setValue(0)
        self._div_auto_next_time_base.setSuffix(" s")
        div_layout.addRow(self.tr("AutoNext Time Base:"), self._div_auto_next_time_base)

        self._div_auto_next_penalty_base = QSpinBox()
        self._div_auto_next_penalty_base.setRange(0, 1_000_000)
        self._div_auto_next_penalty_base.setValue(0)
        div_layout.addRow(self.tr("AutoNext Penalty Base ≤"), self._div_auto_next_penalty_base)

        self._div_auto_next_time_step = QSpinBox()
        self._div_auto_next_time_step.setRange(0, 3600)
        self._div_auto_next_time_step.setValue(0)
        self._div_auto_next_time_step.setSuffix(" s")
        div_layout.addRow(self.tr("AutoNext Time Step:"), self._div_auto_next_time_step)

        self._div_auto_next_time_max = QSpinBox()
        self._div_auto_next_time_max.setRange(0, 3600)
        self._div_auto_next_time_max.setValue(0)
        self._div_auto_next_time_max.setSuffix(" s")
        div_layout.addRow(self.tr("AutoNext Time Max:"), self._div_auto_next_time_max)

        self._div_auto_next_penalty_step = QSpinBox()
        self._div_auto_next_penalty_step.setRange(0, 1_000_000)
        self._div_auto_next_penalty_step.setValue(0)
        div_layout.addRow(self.tr("AutoNext Penalty Step:"), self._div_auto_next_penalty_step)

        self._div_auto_next_penalty_max = QSpinBox()
        self._div_auto_next_penalty_max.setRange(0, 1_000_000)
        self._div_auto_next_penalty_max.setValue(0)
        div_layout.addRow(self.tr("AutoNext Penalty Max:"), self._div_auto_next_penalty_max)

        div_set_widget = QWidget()
        div_set_layout = QHBoxLayout(div_set_widget)
        div_set_layout.setContentsMargins(0, 0, 0, 0)
        div_set_layout.addStretch()
        self._div_autonext_set_button = QPushButton(self.tr("SET"))
        self._div_autonext_set_button.setEnabled(False)
        self._div_autonext_set_button.clicked.connect(self._on_autonext_set_clicked)
        div_set_layout.addWidget(self._div_autonext_set_button)
        div_layout.addRow("", div_set_widget)

        self._params_stack.addWidget(div_widget)

        layout.addWidget(self._params_stack)

        # Engine settings (collapsible)
        self._engine_group = QGroupBox(self.tr("Engine Settings"))
        self._engine_group.setCheckable(True)
        self._engine_group.setChecked(True)
        engine_layout = QFormLayout(self._engine_group)

        self._workers_spin = QSpinBox()
        self._workers_spin.setRange(1, os.cpu_count() or 8)
        self._workers_spin.setValue(os.cpu_count() or 8)
        self._workers_label = QLabel(self.tr("Workers:"))
        engine_layout.addRow(self._workers_label, self._workers_spin)

        self._seed_spin = QSpinBox()
        self._seed_spin.setRange(0, 999999)
        self._seed_spin.setValue(1)
        self._seed_label = QLabel(self.tr("Random Seed:"))
        engine_layout.addRow(self._seed_label, self._seed_spin)

        self._deterministic_check = QCheckBox()
        self._deterministic_check.setChecked(False)
        self._deterministic_check.stateChanged.connect(self._on_deterministic_changed)
        self._deterministic_label = QLabel(self.tr("Deterministic:"))
        engine_layout.addRow(self._deterministic_label, self._deterministic_check)

        layout.addWidget(self._engine_group)

        # Start button
        self._start_button = QPushButton(self.tr("START"))
        self._start_button.setStyleSheet(
            "QPushButton { background-color: #28a745; color: white; font-weight: bold; "
            "font-size: 14px; padding: 12px; border-radius: 6px; } "
            "QPushButton:hover { background-color: #218838; } "
            "QPushButton:disabled { background-color: #6c757d; }"
        )
        self._start_button.clicked.connect(self._on_start_clicked)
        layout.addWidget(self._start_button)

        # Stop / Next row
        action_row = QHBoxLayout()

        self._stop_button = QPushButton(self.tr("Stop"))
        self._stop_button.setEnabled(False)
        self._stop_button.setStyleSheet(
            "QPushButton { background-color: #dc3545; color: white; font-weight: bold; "
            "padding: 8px 12px; border-radius: 4px; } "
            "QPushButton:hover { background-color: #c82333; } "
            "QPushButton:disabled { background-color: #6c757d; }"
        )
        self._stop_button.clicked.connect(self._on_stop_clicked)
        action_row.addWidget(self._stop_button)

        self._next_button = QPushButton(self.tr("Next"))
        self._next_button.setEnabled(False)
        self._next_button.setStyleSheet(
            "QPushButton { background-color: #007bff; color: white; font-weight: bold; "
            "padding: 8px 12px; border-radius: 4px; } "
            "QPushButton:hover { background-color: #0069d9; } "
            "QPushButton:disabled { background-color: #6c757d; }"
        )
        self._next_button.clicked.connect(self._on_next_clicked)
        action_row.addWidget(self._next_button)

        layout.addLayout(action_row)

        # Apply initial visibility for LIVE as the default mode.
        self._on_mode_changed(self._mode_group.checkedId())

    def _on_mode_changed(self, button_id: int) -> None:
        """Handle mode selection change."""
        self._params_stack.setCurrentIndex(button_id)
        self._update_button_texts()
        self._live_autonext_set_button.setEnabled(self._is_running and button_id == 4)
        self._div_autonext_set_button.setEnabled(self._is_running and button_id == 5)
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
        if self._is_running and self._mode_group.checkedId() in (4, 5):
            self.next_requested.emit()

    def _on_autonext_set_clicked(self) -> None:
        mode_id = self._mode_group.checkedId()
        if not self._is_running or mode_id not in (4, 5):
            return
        if mode_id == 4:
            time_base = int(self._live_auto_next_time.value())
            penalty_base = int(self._live_auto_next_penalty.value())
        else:
            time_base = int(self._div_auto_next_time_base.value())
            penalty_base = int(self._div_auto_next_penalty_base.value())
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
        self._next_button.setEnabled(running and mode_id in (4, 5))
        self._live_autonext_set_button.setEnabled(running and mode_id == 4)
        self._div_autonext_set_button.setEnabled(running and mode_id == 5)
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
        else:
            self._start_button.setText(self.tr("START"))

    def get_solve_config(self) -> Dict[str, Any]:
        """Get the solve configuration."""
        mode_id = self._mode_group.checkedId()

        config = {
            "deterministic": self._deterministic_check.isChecked(),
            "num_search_workers": self._workers_spin.value(),
            "random_seed": self._seed_spin.value(),
        }

        if mode_id == 0:  # Single Best
            config["mode"] = "single_best"
            time_limit = self._single_time_limit.value()
            if time_limit > 0:
                config["time_limit_s"] = time_limit
            config["slice_time_s"] = self._single_slice.value()
        elif mode_id == 1:  # Timed
            config["mode"] = "timed"
            config["total_time_budget_s"] = self._timed_budget.value()
            config["slice_time_s"] = self._timed_slice.value()
            per_attempt = self._timed_per_attempt.value()
            if per_attempt > 0:
                config["per_attempt_cut_time_s"] = per_attempt
        elif mode_id == 2:  # N-Best
            config["mode"] = "n_best"
            config["n_best"] = self._nbest_n.value()
            budget = self._nbest_budget.value()
            if budget > 0:
                config["total_time_budget_s"] = budget
            per_attempt = self._nbest_per_attempt.value()
            if per_attempt > 0:
                config["per_attempt_cut_time_s"] = per_attempt
            patience = self._nbest_patience.value()
            if patience > 0:
                config["stall_patience"] = patience
            config["slice_time_s"] = self._nbest_slice.value()
        elif mode_id == 3:  # TEST
            config["mode"] = "test"
            config["top_n"] = self._test_topn.value()
        elif mode_id == 4:  # LIVE (Standard)
            config["mode"] = "live"
            config["top_n"] = self._live_topn.value()
            config["auto_next_time_sec"] = self._live_auto_next_time.value()
            config["auto_next_penalty_threshold"] = self._live_auto_next_penalty.value()
            config["auto_next_time_base_sec"] = self._live_auto_next_time.value()
            config["auto_next_penalty_base"] = self._live_auto_next_penalty.value()
        elif mode_id == 5:  # LIVE (Diversified)
            config["mode"] = "live_diversified"
            config["top_n"] = self._div_topn.value()
            config["auto_next_time_base_sec"] = self._div_auto_next_time_base.value()
            config["auto_next_time_step_sec"] = self._div_auto_next_time_step.value()
            config["auto_next_time_max_sec"] = self._div_auto_next_time_max.value()
            config["auto_next_penalty_base"] = self._div_auto_next_penalty_base.value()
            config["auto_next_penalty_step"] = self._div_auto_next_penalty_step.value()
            config["auto_next_penalty_max"] = self._div_auto_next_penalty_max.value()
            # Backwards-compatible base keys (treated as base).
            config["auto_next_time_sec"] = self._div_auto_next_time_base.value()
            config["auto_next_penalty_threshold"] = self._div_auto_next_penalty_base.value()
        else:  # Fallback to live
            config["mode"] = "live"
            config["top_n"] = self._live_topn.value()
            config["auto_next_time_sec"] = self._live_auto_next_time.value()
            config["auto_next_penalty_threshold"] = self._live_auto_next_penalty.value()

        return config

    def get_live_diversified_autonext_config(self) -> Dict[str, int]:
        return {
            "auto_next_time_base_sec": int(self._div_auto_next_time_base.value()),
            "auto_next_time_step_sec": int(self._div_auto_next_time_step.value()),
            "auto_next_time_max_sec": int(self._div_auto_next_time_max.value()),
            "auto_next_penalty_base": int(self._div_auto_next_penalty_base.value()),
            "auto_next_penalty_step": int(self._div_auto_next_penalty_step.value()),
            "auto_next_penalty_max": int(self._div_auto_next_penalty_max.value()),
        }

    def set_seed(self, seed: int) -> None:
        self._seed_spin.setValue(int(seed))
