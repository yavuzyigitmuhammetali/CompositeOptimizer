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

        self._single_best_radio = QRadioButton(self.tr("Single Best"))
        self._single_best_radio.setToolTip(self.tr("Find a single optimal/feasible solution"))
        self._mode_group.addButton(self._single_best_radio, 0)
        mode_layout.addWidget(self._single_best_radio)

        self._timed_radio = QRadioButton(self.tr("Timed"))
        self._timed_radio.setToolTip(self.tr("Run multiple attempts within a time budget"))
        self._mode_group.addButton(self._timed_radio, 1)
        mode_layout.addWidget(self._timed_radio)

        self._n_best_radio = QRadioButton(self.tr("N-Best"))
        self._n_best_radio.setToolTip(self.tr("Find the top N unique solutions"))
        self._mode_group.addButton(self._n_best_radio, 2)
        mode_layout.addWidget(self._n_best_radio)

        self._single_best_radio.setChecked(True)
        self._mode_group.idClicked.connect(self._on_mode_changed)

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

        layout.addWidget(self._params_stack)

        # Engine settings (collapsible)
        self._engine_group = QGroupBox(self.tr("Engine Settings"))
        self._engine_group.setCheckable(True)
        self._engine_group.setChecked(False)
        engine_layout = QFormLayout(self._engine_group)

        self._workers_spin = QSpinBox()
        self._workers_spin.setRange(1, os.cpu_count() or 8)
        self._workers_spin.setValue(os.cpu_count() or 8)
        engine_layout.addRow(self.tr("Workers:"), self._workers_spin)

        self._seed_spin = QSpinBox()
        self._seed_spin.setRange(0, 999999)
        self._seed_spin.setValue(1)
        engine_layout.addRow(self.tr("Random Seed:"), self._seed_spin)

        self._deterministic_check = QCheckBox()
        self._deterministic_check.setChecked(False)
        self._deterministic_check.stateChanged.connect(self._on_deterministic_changed)
        engine_layout.addRow(self.tr("Deterministic:"), self._deterministic_check)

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

    def _on_mode_changed(self, button_id: int) -> None:
        """Handle mode selection change."""
        self._params_stack.setCurrentIndex(button_id)
        self.config_changed.emit()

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

    def set_running(self, running: bool) -> None:
        """Set the running state."""
        self._is_running = running
        self._start_button.setEnabled(not running)
        if running:
            self._start_button.setText(self.tr("SOLVING..."))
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
        else:  # N-Best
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

        return config
