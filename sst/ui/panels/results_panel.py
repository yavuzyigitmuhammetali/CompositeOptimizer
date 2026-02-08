"""
Results panel with preview, thumbnails, and export functionality.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


@dataclass
class RunSnapshot:
    run_id: int
    seed: int
    mode: str
    started_at_monotonic: Optional[float] = None
    topn_entries: List[Dict[str, Any]] = field(default_factory=list)
    next_count: Optional[int] = None
    ban_count: Optional[int] = None
    effective_auto_next_time_sec: Optional[int] = None
    effective_auto_next_penalty: Optional[int] = None
    bans_applied: Optional[int] = None


class ResultsPanel(QWidget):
    """Panel for displaying solve results."""

    solution_selected = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._results: Optional[Dict[str, Any]] = None
        self._artifacts_dir: Optional[Path] = None
        self._image_files: List[Path] = []
        self._current_index: int = -1
        self._zoom_factor: float = 1.0
        self._streaming_preview_pixmap: Optional[QPixmap] = None
        self._leaderboard_entries: List[Dict[str, Any]] = []
        self._leaderboard_fingerprint: List[tuple] = []
        self._leaderboard_selected_signature: Optional[str] = None
        self._selected_leaderboard_entry: Optional[Dict[str, Any]] = None
        self._live_run_id: Optional[int] = None
        self._runs: Dict[int, RunSnapshot] = {}
        self._selected_run_id: Optional[int] = None
        self._live_session_active: bool = False
        self._selected_signature_by_run: Dict[Optional[int], Optional[str]] = {}
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Live Top-N leaderboard (shared for TEST/LIVE)
        self._leaderboard_group = QGroupBox(self.tr("Top-N Live Leaderboard"))
        leaderboard_layout = QVBoxLayout(self._leaderboard_group)

        run_row = QHBoxLayout()
        self._run_selector_label = QLabel(self.tr("Run:"))
        self._run_selector_combo = QComboBox()
        self._go_live_button = QPushButton(self.tr("Go to Live"))
        self._go_live_button.clicked.connect(self._go_to_live_run)
        run_row.addWidget(self._run_selector_label)
        run_row.addWidget(self._run_selector_combo, 1)
        run_row.addWidget(self._go_live_button)
        leaderboard_layout.addLayout(run_row)

        self._history_indicator_label = QLabel(
            self.tr("Viewing history — live updates continue in background")
        )
        self._history_indicator_label.setStyleSheet("color: #666; font-size: 11px;")
        leaderboard_layout.addWidget(self._history_indicator_label)

        self._session_stats_label = QLabel("")
        self._session_stats_label.setStyleSheet("color: #333; font-size: 11px;")
        leaderboard_layout.addWidget(self._session_stats_label)

        self._run_selector_label.setVisible(False)
        self._run_selector_combo.setVisible(False)
        self._go_live_button.setVisible(False)
        self._go_live_button.setEnabled(False)
        self._history_indicator_label.setVisible(False)
        self._session_stats_label.setVisible(False)

        # Avoid QComboBox emitting currentIndexChanged during widget construction on some platforms.
        self._run_selector_combo.blockSignals(True)
        self._run_selector_combo.addItem(self.tr("Live (current run)"), None)
        self._run_selector_combo.setCurrentIndex(0)
        self._run_selector_combo.blockSignals(False)

        self._leaderboard_table = QTableWidget(0, 5)
        self._leaderboard_table.setHorizontalHeaderLabels(
            [
                self.tr("Rank"),
                self.tr("Penalty"),
                self.tr("Found (s)"),
                self.tr("Solution ID"),
                self.tr("Signature"),
            ]
        )
        self._leaderboard_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._leaderboard_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._leaderboard_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._leaderboard_table.verticalHeader().setVisible(False)
        self._leaderboard_table.horizontalHeader().setStretchLastSection(True)
        self._leaderboard_table.itemSelectionChanged.connect(self._on_leaderboard_selection_changed)
        leaderboard_layout.addWidget(self._leaderboard_table)
        self._leaderboard_group.setVisible(False)

        layout.addWidget(self._leaderboard_group)

        # Main splitter (preview top, thumbnails bottom)
        self._main_splitter = QSplitter(Qt.Orientation.Vertical)

        # Preview area
        preview_widget = QWidget()
        preview_layout = QVBoxLayout(preview_widget)
        preview_layout.setContentsMargins(8, 8, 8, 8)

        # Preview header with zoom
        preview_header = QHBoxLayout()
        preview_label = QLabel(self.tr("Preview"))
        preview_label.setStyleSheet("font-weight: bold;")
        preview_header.addWidget(preview_label)

        preview_header.addStretch()

        zoom_label = QLabel(self.tr("Zoom:"))
        preview_header.addWidget(zoom_label)

        self._zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self._zoom_slider.setRange(25, 200)
        self._zoom_slider.setValue(100)
        self._zoom_slider.setFixedWidth(100)
        self._zoom_slider.valueChanged.connect(self._on_zoom_changed)
        preview_header.addWidget(self._zoom_slider)

        self._zoom_label = QLabel("100%")
        self._zoom_label.setFixedWidth(40)
        preview_header.addWidget(self._zoom_label)

        self._fit_button = QPushButton(self.tr("Fit"))
        self._fit_button.setFixedWidth(50)
        self._fit_button.clicked.connect(self._fit_to_view)
        preview_header.addWidget(self._fit_button)

        preview_layout.addLayout(preview_header)

        # Preview image
        self._preview_scroll = QScrollArea()
        self._preview_scroll.setWidgetResizable(True)
        self._preview_scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_scroll.setStyleSheet("QScrollArea { background-color: #f5f5f5; border: 1px solid #ddd; }")

        self._preview_stack = QStackedWidget()

        self._preview_label = QLabel()
        self._preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_label.setText(self.tr("No solution to display"))
        self._preview_label.setStyleSheet("color: #666;")
        self._preview_stack.addWidget(self._preview_label)

        self._grid_table = QTableWidget(0, 0)
        self._grid_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._grid_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self._grid_table.verticalHeader().setVisible(False)
        self._grid_table.horizontalHeader().setVisible(False)
        self._grid_table.setStyleSheet("QTableWidget { background-color: white; }")
        self._preview_stack.addWidget(self._grid_table)

        self._preview_scroll.setWidget(self._preview_stack)

        preview_layout.addWidget(self._preview_scroll, 1)

        self._main_splitter.addWidget(preview_widget)

        # Bottom area with details and thumbnails
        bottom_widget = QWidget()
        bottom_layout = QHBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(8, 8, 8, 8)

        # Details panel
        details_group = QGroupBox(self.tr("Solution Details"))
        details_layout = QVBoxLayout(details_group)

        self._details_text = QTextEdit()
        self._details_text.setReadOnly(True)
        self._details_text.setMaximumHeight(150)
        self._details_text.setStyleSheet("font-family: monospace; font-size: 11px;")
        details_layout.addWidget(self._details_text)

        # Export buttons
        export_layout = QHBoxLayout()

        self._export_json_button = QPushButton(self.tr("Export JSON"))
        self._export_json_button.clicked.connect(self._on_export_json)
        self._export_json_button.setEnabled(False)
        export_layout.addWidget(self._export_json_button)

        self._export_png_button = QPushButton(self.tr("Export PNG"))
        self._export_png_button.clicked.connect(self._on_export_png)
        self._export_png_button.setEnabled(False)
        export_layout.addWidget(self._export_png_button)

        self._open_folder_button = QPushButton(self.tr("Open Folder"))
        self._open_folder_button.clicked.connect(self._on_open_folder)
        self._open_folder_button.setEnabled(False)
        export_layout.addWidget(self._open_folder_button)

        details_layout.addLayout(export_layout)

        save_layout = QHBoxLayout()
        self._save_run_button = QPushButton(self.tr("Save Run…"))
        self._save_run_button.setEnabled(False)
        self._save_run_button.clicked.connect(self._on_save_run)
        save_layout.addWidget(self._save_run_button)

        self._save_session_button = QPushButton(self.tr("Save Session…"))
        self._save_session_button.setEnabled(False)
        self._save_session_button.clicked.connect(self._on_save_session)
        save_layout.addWidget(self._save_session_button)

        save_layout.addStretch()
        details_layout.addLayout(save_layout)

        bottom_layout.addWidget(details_group, 2)

        # Thumbnails list
        thumbnails_group = QGroupBox(self.tr("Solutions"))
        thumbnails_layout = QVBoxLayout(thumbnails_group)

        self._thumbnails_list = QListWidget()
        self._thumbnails_list.setViewMode(QListWidget.ViewMode.IconMode)
        self._thumbnails_list.setIconSize(self._thumbnails_list.iconSize().scaled(120, 80, Qt.AspectRatioMode.KeepAspectRatio))
        self._thumbnails_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._thumbnails_list.setMaximumHeight(150)
        self._thumbnails_list.currentRowChanged.connect(self._on_thumbnail_selected)
        thumbnails_layout.addWidget(self._thumbnails_list)

        bottom_layout.addWidget(thumbnails_group, 1)

        self._main_splitter.addWidget(bottom_widget)

        # Set splitter sizes
        self._main_splitter.setSizes([500, 200])

        layout.addWidget(self._main_splitter)

        # Connect after all controls are created; otherwise early signals can fire before attributes exist.
        self._run_selector_combo.currentIndexChanged.connect(self._on_run_selector_changed)

    def reset_session(self) -> None:
        """Reset LIVE session history (called on Stop → Start)."""
        self._runs = {}
        self._live_run_id = None
        self._selected_run_id = None
        self._selected_signature_by_run = {}
        self._live_session_active = False

        self._run_selector_combo.blockSignals(True)
        self._run_selector_combo.clear()
        self._run_selector_combo.addItem(self.tr("Live (current run)"), None)
        self._run_selector_combo.setCurrentIndex(0)
        self._run_selector_combo.blockSignals(False)

        self._run_selector_label.setVisible(False)
        self._run_selector_combo.setVisible(False)
        self._go_live_button.setVisible(False)
        self._go_live_button.setEnabled(False)
        self._history_indicator_label.setVisible(False)
        self._session_stats_label.setVisible(False)
        self._session_stats_label.setText("")

        self._save_run_button.setEnabled(False)
        self._save_session_button.setEnabled(False)

        self.clear_leaderboard(hide_group=True)

    def on_live_run_started(
        self,
        *,
        run_id: int,
        seed: int,
        mode: str = "LIVE",
        next_count: Optional[int] = None,
        ban_count: Optional[int] = None,
        effective_auto_next_time_sec: Optional[int] = None,
        effective_auto_next_penalty: Optional[int] = None,
        bans_applied: Optional[int] = None,
    ) -> None:
        """Start a new LIVE run (new seed/run_id) inside the current session."""
        run_id_i = int(run_id)
        seed_i = int(seed)

        self._live_session_active = True
        self._leaderboard_group.setVisible(True)
        self._run_selector_label.setVisible(True)
        self._run_selector_combo.setVisible(True)
        self._go_live_button.setVisible(True)

        self._live_run_id = run_id_i
        self._selected_run_id = None

        snapshot = self._runs.get(run_id_i)
        if snapshot is None:
            snapshot = RunSnapshot(
                run_id=run_id_i,
                seed=seed_i,
                mode=str(mode or "LIVE"),
                started_at_monotonic=time.monotonic(),
            )
            self._runs[run_id_i] = snapshot
        else:
            snapshot.seed = seed_i
            snapshot.mode = str(mode or snapshot.mode or "LIVE")
            snapshot.started_at_monotonic = snapshot.started_at_monotonic or time.monotonic()
        if next_count is not None:
            snapshot.next_count = int(next_count)
        if ban_count is not None:
            snapshot.ban_count = int(ban_count)
        if effective_auto_next_time_sec is not None:
            snapshot.effective_auto_next_time_sec = int(effective_auto_next_time_sec)
        if effective_auto_next_penalty is not None:
            snapshot.effective_auto_next_penalty = int(effective_auto_next_penalty)
        if bans_applied is not None:
            snapshot.bans_applied = int(bans_applied)

        # Clear only the live view for the new run.
        snapshot.topn_entries = []
        self._selected_leaderboard_entry = None
        self._leaderboard_selected_signature = None
        self._selected_signature_by_run[None] = None

        self._run_selector_combo.blockSignals(True)
        self._run_selector_combo.setCurrentIndex(0)
        self._run_selector_combo.blockSignals(False)
        self._update_history_indicator()
        self._update_session_stats()

        self.update_leaderboard([])
        self._preview_label.setText(self.tr("No solution to display"))
        self._preview_label.setPixmap(QPixmap())
        self._preview_stack.setCurrentWidget(self._preview_label)
        self._details_text.setText("")
        self._export_json_button.setEnabled(False)
        self._export_png_button.setEnabled(False)
        self._open_folder_button.setEnabled(False)

        self._save_run_button.setEnabled(True)
        self._save_session_button.setEnabled(True)

    def archive_run(self, *, run_id: int, seed: int) -> None:
        """Archive a run into the session history list (called on LIVE_NEXT_TRIGGERED)."""
        run_id_i = int(run_id)
        seed_i = int(seed)
        snapshot = self._runs.get(run_id_i)
        if snapshot is None:
            snapshot = RunSnapshot(run_id=run_id_i, seed=seed_i, mode="LIVE")
            self._runs[run_id_i] = snapshot
        snapshot.seed = seed_i

        if self._index_for_run_id(run_id_i) < 0:
            self._run_selector_combo.addItem(
                self.tr(f"Seed {seed_i} (Run {run_id_i})"),
                run_id_i,
            )

    def update_live_leaderboard(self, *, run_id: int, entries: List[Dict[str, Any]]) -> None:
        run_id_i = int(run_id)
        snapshot = self._runs.get(run_id_i)
        if snapshot is None:
            seed_guess = 0
            if entries:
                try:
                    seed_guess = int(entries[0].get("seed", 0) or 0)
                except Exception:
                    seed_guess = 0
            snapshot = RunSnapshot(run_id=run_id_i, seed=seed_guess, mode="LIVE")
            self._runs[run_id_i] = snapshot
        snapshot.topn_entries = list(entries)

        should_render = False
        if self._selected_run_id is None and self._live_run_id == run_id_i:
            should_render = True
        if self._selected_run_id is not None and self._selected_run_id == run_id_i:
            should_render = True
        if should_render:
            self.update_leaderboard(entries)
        else:
            self._update_history_indicator()

    def _index_for_run_id(self, run_id: int) -> int:
        for idx in range(self._run_selector_combo.count()):
            if self._run_selector_combo.itemData(idx) == run_id:
                return idx
        return -1

    def _on_run_selector_changed(self, _index: int) -> None:
        # Defensive: on some platforms QComboBox can emit signals during widget construction.
        if not hasattr(self, "_export_json_button"):
            return
        data = self._run_selector_combo.currentData()
        if data is None:
            self._selected_run_id = None
            entries: List[Dict[str, Any]] = []
            if self._live_run_id is not None:
                snap = self._runs.get(self._live_run_id)
                if snap is not None:
                    entries = list(snap.topn_entries)
            self._leaderboard_selected_signature = self._selected_signature_by_run.get(None)
            self._selected_leaderboard_entry = None
            self._export_json_button.setEnabled(False)
            self._export_png_button.setEnabled(False)
            self._open_folder_button.setEnabled(False)
            self.update_leaderboard(entries)
            self._update_history_indicator()
            self._update_session_stats()
            return

        try:
            run_id_i = int(data)
        except Exception:
            return
        self._selected_run_id = run_id_i
        snap = self._runs.get(run_id_i)
        entries = list(snap.topn_entries) if snap is not None else []
        self._leaderboard_selected_signature = self._selected_signature_by_run.get(run_id_i)
        self._selected_leaderboard_entry = None
        self._export_json_button.setEnabled(False)
        self._export_png_button.setEnabled(False)
        self._open_folder_button.setEnabled(False)
        self.update_leaderboard(entries)
        self._update_history_indicator()
        self._update_session_stats()

    def _go_to_live_run(self) -> None:
        self._run_selector_combo.setCurrentIndex(0)

    def _update_history_indicator(self) -> None:
        viewing_history = self._selected_run_id is not None
        self._history_indicator_label.setVisible(bool(viewing_history))
        self._go_live_button.setEnabled(bool(viewing_history))

    def _update_session_stats(self) -> None:
        snap = self._selected_run_snapshot()
        if snap is None:
            self._session_stats_label.setVisible(False)
            self._session_stats_label.setText("")
            return
        if str(snap.mode).upper() != "LIVE_DIVERSIFIED":
            self._session_stats_label.setVisible(False)
            self._session_stats_label.setText("")
            return

        parts: List[str] = []
        if snap.next_count is not None:
            parts.append(f"next_count={int(snap.next_count)}")
        if snap.ban_count is not None:
            parts.append(f"ban_count={int(snap.ban_count)}")
        if snap.bans_applied is not None:
            parts.append(f"bans_applied={int(snap.bans_applied)}")
        if snap.effective_auto_next_time_sec is not None:
            parts.append(f"auto_next_time={int(snap.effective_auto_next_time_sec)}s")
        if snap.effective_auto_next_penalty is not None:
            parts.append(f"auto_next_penalty≤{int(snap.effective_auto_next_penalty)}")
        self._session_stats_label.setText("Diversified: " + ", ".join(parts))
        self._session_stats_label.setVisible(True)

    def update_live_diversified_effective_thresholds(
        self, *, effective_time_sec: int, effective_penalty: int
    ) -> None:
        if self._live_run_id is None:
            return
        snap = self._runs.get(int(self._live_run_id))
        if snap is None or str(snap.mode).upper() != "LIVE_DIVERSIFIED":
            return
        snap.effective_auto_next_time_sec = int(effective_time_sec)
        snap.effective_auto_next_penalty = int(effective_penalty)
        self._update_session_stats()

    def apply_live_diversified_autonext_settings(
        self,
        *,
        auto_next_time_base_sec: int,
        auto_next_time_step_sec: int,
        auto_next_time_max_sec: int,
        auto_next_penalty_base: int,
        auto_next_penalty_step: int,
        auto_next_penalty_max: int,
    ) -> None:
        if self._live_run_id is None:
            return
        snap = self._runs.get(int(self._live_run_id))
        if snap is None or str(snap.mode).upper() != "LIVE_DIVERSIFIED":
            return
        next_count = int(snap.next_count or 0)

        eff_time = max(0, int(auto_next_time_base_sec) + next_count * max(0, int(auto_next_time_step_sec)))
        time_max = int(auto_next_time_max_sec)
        if time_max > 0:
            eff_time = min(eff_time, time_max)

        eff_penalty = max(0, int(auto_next_penalty_base) + next_count * max(0, int(auto_next_penalty_step)))
        penalty_max = int(auto_next_penalty_max)
        if penalty_max > 0:
            eff_penalty = min(eff_penalty, penalty_max)

        snap.effective_auto_next_time_sec = int(eff_time)
        snap.effective_auto_next_penalty = int(eff_penalty)
        self._update_session_stats()

    def clear_leaderboard(self, *, hide_group: bool = True) -> None:
        self._leaderboard_entries = []
        self._leaderboard_fingerprint = []
        self._leaderboard_selected_signature = None
        self._selected_leaderboard_entry = None
        self._streaming_preview_pixmap = None
        self._leaderboard_table.setRowCount(0)
        self._leaderboard_group.setVisible(not hide_group)
        # Clear preview/details for new runs.
        self._preview_label.setText(self.tr("No solution to display"))
        self._preview_label.setPixmap(QPixmap())
        self._preview_stack.setCurrentWidget(self._preview_label)
        self._details_text.setText("")
        self._export_json_button.setEnabled(False)
        self._export_png_button.setEnabled(False)
        self._open_folder_button.setEnabled(False)

    def update_leaderboard(self, entries: List[Dict[str, Any]]) -> None:
        if not isinstance(entries, list):
            return
        fingerprint = []
        for e in entries:
            if not isinstance(e, dict):
                continue
            payload = e.get("payload") if isinstance(e.get("payload"), dict) else {}
            raw_found = e.get("found_elapsed_ms", payload.get("found_elapsed_ms"))
            try:
                found_ms = int(raw_found) if raw_found is not None else None
            except Exception:
                found_ms = None
            fingerprint.append(
                (
                    str(e.get("signature", "")),
                    int(e.get("soft_penalty_total", 0) or 0),
                    int(e.get("solution_id", 0) or 0),
                    found_ms,
                )
            )
        if fingerprint == self._leaderboard_fingerprint:
            return
        self._leaderboard_fingerprint = fingerprint
        self._leaderboard_entries = list(entries)
        self._leaderboard_table.setRowCount(len(self._leaderboard_entries))
        for row, entry in enumerate(self._leaderboard_entries):
            rank_item = QTableWidgetItem(str(row + 1))
            penalty_item = QTableWidgetItem(str(entry.get("soft_penalty_total", "")))
            payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
            raw_found = entry.get("found_elapsed_ms", payload.get("found_elapsed_ms"))
            found_text = ""
            if raw_found is not None:
                try:
                    found_text = f"{int(raw_found) / 1000.0:.3f}"
                except Exception:
                    found_text = ""
            found_item = QTableWidgetItem(found_text)
            sol_id_item = QTableWidgetItem(str(entry.get("solution_id", "")))
            sig_item = QTableWidgetItem(str(entry.get("signature", ""))[:16])
            self._leaderboard_table.setItem(row, 0, rank_item)
            self._leaderboard_table.setItem(row, 1, penalty_item)
            self._leaderboard_table.setItem(row, 2, found_item)
            self._leaderboard_table.setItem(row, 3, sol_id_item)
            self._leaderboard_table.setItem(row, 4, sig_item)
        self._leaderboard_group.setVisible(True)

        # Keep row selection stable while streaming updates arrive.
        if self._leaderboard_selected_signature:
            for row, entry in enumerate(self._leaderboard_entries):
                if str(entry.get("signature", "")) == self._leaderboard_selected_signature:
                    self._leaderboard_table.blockSignals(True)
                    self._leaderboard_table.setCurrentCell(row, 0)
                    self._leaderboard_table.blockSignals(False)
                    break

    def _on_leaderboard_selection_changed(self) -> None:
        selected_rows = self._leaderboard_table.selectionModel().selectedRows()
        if not selected_rows:
            return
        row = int(selected_rows[0].row())
        if row < 0 or row >= len(self._leaderboard_entries):
            return
        entry = self._leaderboard_entries[row]
        self._selected_leaderboard_entry = entry
        signature = str(entry.get("signature", ""))
        if signature:
            self._leaderboard_selected_signature = signature
            view_key = self._selected_run_id
            self._selected_signature_by_run[view_key] = signature
        self._render_streaming_solution(entry, rank=row + 1)
        # Enable actions for the selected streaming solution.
        self._export_json_button.setEnabled(True)
        self._export_png_button.setEnabled(True)
        self._open_folder_button.setEnabled(True)

    def _render_streaming_solution(self, entry: Dict[str, Any], *, rank: int) -> None:
        payload = entry.get("payload") or {}
        if not isinstance(payload, dict):
            payload = {}

        grid = payload.get("grid")
        if isinstance(grid, list) and grid and all(isinstance(row, list) for row in grid):
            grid_norm = [[str(cell) for cell in row] for row in grid]
            pixmap = self._render_streaming_pixmap(
                grid=grid_norm,
                payload=payload,
                title="",
            )
            if pixmap is not None and not pixmap.isNull():
                self._streaming_preview_pixmap = pixmap
                self._set_preview_pixmap(pixmap)
            else:
                self._render_grid(grid_norm)
        else:
            self._preview_stack.setCurrentWidget(self._preview_label)
            self._preview_label.setText(self.tr("No grid payload available for this solution."))

        lines: List[str] = []
        lines.append(f"Rank: {rank}")
        lines.append(f"Solution ID: {entry.get('solution_id', 'N/A')}")
        lines.append(f"Soft penalty: {entry.get('soft_penalty_total', 'N/A')}")

        status = entry.get("status")
        if not status and isinstance(payload.get("summary"), dict):
            status = payload.get("summary", {}).get("status")
        if status:
            lines.append(f"Status: {status}")

        signature = entry.get("signature")
        if signature:
            lines.append(f"Signature: {str(signature)[:16]}…")

        breakdown = entry.get("soft_breakdown")
        if isinstance(breakdown, dict) and breakdown:
            lines.append("")
            lines.append("Rule Penalties:")
            for rule_name, penalty in sorted(breakdown.items()):
                penalty_i = int(penalty or 0)
                if penalty_i > 0:
                    lines.append(f"  {rule_name}: {penalty_i}")

        self._details_text.setText("\n".join(lines))

    def _render_streaming_pixmap(
        self, *, grid: List[List[str]], payload: Dict[str, Any], title: str
    ) -> Optional[QPixmap]:
        try:
            from sst.visualization.render_sst import render_sst
        except Exception:
            return None

        panel_names: List[str] = []
        raw_panels = payload.get("panel_names")
        if isinstance(raw_panels, list) and all(isinstance(p, str) for p in raw_panels):
            panel_names = [str(p) for p in raw_panels]
        elif isinstance(payload.get("panels"), list):
            candidates = payload.get("panels") or []
            if all(isinstance(p, str) for p in candidates):
                panel_names = [str(p) for p in candidates]
            elif all(isinstance(p, dict) for p in candidates):
                panel_names = [
                    str(p.get("name") or f"P{i + 1}") for i, p in enumerate(candidates)
                ]

        if not panel_names and grid and isinstance(grid[0], list):
            panel_names = [f"P{i + 1}" for i in range(len(grid[0]))]
        if grid and panel_names and len(panel_names) != len(grid[0]):
            # Fall back to generic panel labels to satisfy renderer contract.
            panel_names = [f"P{i + 1}" for i in range(len(grid[0]))]

        symmetry_line = bool(payload.get("symmetry_line", True))

        tmp_path: Optional[str] = None
        try:
            fd, tmp_path = tempfile.mkstemp(suffix=".png", prefix="sst_preview_")
            os.close(fd)
            render_sst(
                panels=panel_names,
                grid=grid,
                output_path=tmp_path,
                symmetry_line=symmetry_line,
                title=title,
            )
            pixmap = QPixmap(tmp_path)
            return pixmap if not pixmap.isNull() else None
        except Exception:
            return None
        finally:
            if tmp_path is not None:
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

    def _set_preview_pixmap(self, pixmap: QPixmap) -> None:
        display = pixmap
        if self._zoom_factor != 1.0 and not pixmap.isNull():
            new_width = max(1, int(pixmap.width() * self._zoom_factor))
            new_height = max(1, int(pixmap.height() * self._zoom_factor))
            display = pixmap.scaled(
                new_width,
                new_height,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        self._preview_label.setText("")
        self._preview_label.setPixmap(display)
        self._preview_label.resize(display.size())
        self._preview_stack.setCurrentWidget(self._preview_label)

    def _render_grid(self, grid: List[List[str]]) -> None:
        rows = len(grid)
        cols = max((len(r) for r in grid), default=0)
        self._grid_table.clear()
        self._grid_table.setRowCount(rows)
        self._grid_table.setColumnCount(cols)
        for r, row in enumerate(grid):
            for c in range(cols):
                value = row[c] if c < len(row) else ""
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if value.upper() == "DROP":
                    item.setBackground(Qt.GlobalColor.lightGray)
                self._grid_table.setItem(r, c, item)
        self._grid_table.resizeColumnsToContents()
        self._grid_table.resizeRowsToContents()
        self._preview_stack.setCurrentWidget(self._grid_table)

    def _on_zoom_changed(self, value: int) -> None:
        """Handle zoom slider change."""
        self._zoom_factor = value / 100.0
        self._zoom_label.setText(f"{value}%")
        self._update_preview()

    def _fit_to_view(self) -> None:
        """Fit the image to the view."""
        self._zoom_slider.setValue(100)
        self._zoom_factor = 1.0
        self._update_preview()

    def _on_thumbnail_selected(self, index: int) -> None:
        """Handle thumbnail selection."""
        if index >= 0 and index < len(self._image_files):
            self._current_index = index
            self._update_preview()
            self._update_details()
            self.solution_selected.emit(index)

    def _update_preview(self) -> None:
        """Update the preview image."""
        if self._current_index < 0 or self._current_index >= len(self._image_files):
            if self._streaming_preview_pixmap is not None and not self._streaming_preview_pixmap.isNull():
                self._set_preview_pixmap(self._streaming_preview_pixmap)
                return
            self._preview_label.setText(self.tr("No solution to display"))
            self._preview_label.setPixmap(QPixmap())
            self._preview_stack.setCurrentWidget(self._preview_label)
            return

        image_path = self._image_files[self._current_index]
        if not image_path.exists():
            self._preview_label.setText(self.tr("Image not found"))
            self._preview_stack.setCurrentWidget(self._preview_label)
            return

        pixmap = QPixmap(str(image_path))
        if pixmap.isNull():
            self._preview_label.setText(self.tr("Failed to load image"))
            self._preview_stack.setCurrentWidget(self._preview_label)
            return

        # Scale the pixmap
        if self._zoom_factor != 1.0:
            new_width = int(pixmap.width() * self._zoom_factor)
            new_height = int(pixmap.height() * self._zoom_factor)
            pixmap = pixmap.scaled(
                new_width,
                new_height,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

        self._preview_label.setPixmap(pixmap)
        self._preview_label.resize(pixmap.size())
        self._preview_stack.setCurrentWidget(self._preview_label)

    def _update_details(self) -> None:
        """Update the details panel."""
        if self._results is None or self._current_index < 0:
            self._details_text.setText("")
            return

        solutions = self._results.get("solutions", [])
        if self._current_index >= len(solutions):
            self._details_text.setText("")
            return

        sol = solutions[self._current_index]
        lines = []
        lines.append(f"Solution #{self._current_index + 1}")
        lines.append(f"Status: {sol.get('status', 'N/A')}")
        lines.append(f"Objective: {sol.get('objective_value', 'N/A')}")
        lines.append(f"Time: {sol.get('time_s', 0):.2f}s")
        lines.append(f"Seed: {sol.get('seed', 'N/A')}")

        # Metrics
        metrics = sol.get("metrics", {})
        if metrics:
            lines.append("")
            lines.append("Metrics:")
            lines.append(f"  Symmetric: {metrics.get('symmetric', 'N/A')}")
            lines.append(f"  Balanced: {metrics.get('balanced', 'N/A')}")
            lines.append(f"  Max Contiguity: {metrics.get('max_contiguity', 'N/A')}")
            lines.append(f"  Drop Monotonic: {metrics.get('drop_monotonic', 'N/A')}")
            drop_quality = metrics.get("drop_quality", {})
            if drop_quality:
                raw = drop_quality.get("strategy_id_raw")
                norm = drop_quality.get("strategy_id", "N/A")
                if raw:
                    lines.append(f"  Drop Strategy: {raw} -> {norm}")
                else:
                    lines.append(f"  Drop Strategy: {norm}")
                lines.append(f"  Drop Adjacent Pairs: {metrics.get('drop_adjacent_pairs', 'N/A')}")
                lines.append(f"  Drop Max Consecutive: {metrics.get('drop_max_consecutive', 'N/A')}")
                lines.append(f"  Drop Surface Count: {metrics.get('drop_surface_count', 'N/A')}")
                totals = drop_quality.get("totals", {})
                if totals:
                    if str(norm).upper() in {"SAWTOOTH", "SAWTOOTH_ANGLE"}:
                        lines.append(
                            f"  Valleys: {totals.get('valley_count', 'N/A')}"
                        )
                        lines.append(
                            f"  Valley depth total: {totals.get('valley_depth_total', 'N/A')}"
                        )
                    if str(norm).upper() == "SAWTOOTH_ANGLE":
                        angle_totals = totals.get("angle_valleys", {}).get("totals", {})
                        if angle_totals:
                            lines.append(
                                f"  Angle valleys: {angle_totals.get('valley_count', 'N/A')}"
                            )
                            lines.append(
                                f"  Angle valley depth total: {angle_totals.get('valley_depth_total', 'N/A')}"
                            )

        # Rule report
        rule_report = sol.get("rule_report", {})
        if rule_report:
            lines.append("")
            lines.append("Rule Penalties:")
            for rule_name, report in rule_report.items():
                penalty = report.get("penalty", 0)
                if penalty > 0:
                    lines.append(f"  {rule_name}: {penalty}")

        notes = sol.get("notes", {})
        if notes:
            lines.append("")
            lines.append("Notes:")
            for key, value in notes.items():
                lines.append(f"  {key}: {value}")

        warnings = self._results.get("warnings", [])
        if warnings:
            lines.append("")
            lines.append("Warnings:")
            for warn in warnings:
                code = warn.get("code", "WARN")
                message = warn.get("message", "")
                lines.append(f"  {code}: {message}")

        self._details_text.setText("\n".join(lines))

    def load_results(self, results: Dict[str, Any], artifacts_dir: Path) -> None:
        """Load results from a solve response."""
        self._results = results
        self._artifacts_dir = artifacts_dir
        self._export_json_button.setEnabled(True)
        self._open_folder_button.setEnabled(True)

    def load_images(self, image_files: List[Path]) -> None:
        """Load solution images for display."""
        self._image_files = list(image_files)
        self._thumbnails_list.clear()

        for i, image_path in enumerate(self._image_files):
            if image_path.exists():
                pixmap = QPixmap(str(image_path))
                if not pixmap.isNull():
                    # Create thumbnail
                    thumb = pixmap.scaled(
                        100, 60,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                    item = QListWidgetItem()
                    item.setIcon(thumb)
                    item.setText(f"#{i + 1}")
                    item.setData(Qt.ItemDataRole.UserRole, i)
                    self._thumbnails_list.addItem(item)

        # Select first solution
        if self._image_files:
            self._current_index = 0
            self._thumbnails_list.setCurrentRow(0)
            self._export_png_button.setEnabled(True)
            self._update_preview()
            self._update_details()

    def _on_export_json(self) -> None:
        """Export results to JSON file."""
        if self._selected_leaderboard_entry is not None:
            entry = dict(self._selected_leaderboard_entry)
            payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
            export_obj: Dict[str, Any] = {"solution": entry}
            request_path = payload.get("request_path")
            if isinstance(request_path, str) and request_path:
                try:
                    path = Path(request_path)
                    if path.exists():
                        export_obj["request"] = json.loads(path.read_text(encoding="utf-8"))
                except Exception:
                    pass
            default_name = f"solution_run{payload.get('run_id','')}_id{payload.get('solution_id','')}.json"
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                self.tr("Export Solution"),
                default_name,
                self.tr("JSON Files (*.json)"),
            )
            if not file_path:
                return
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(export_obj, f, indent=2)
                QMessageBox.information(
                    self,
                    self.tr("Export Successful"),
                    self.tr(f"Solution exported to {file_path}"),
                )
            except Exception as e:
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr(f"Failed to export: {e}"),
                )
            return

        if self._results is None:
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Export Results"),
            "results.json",
            self.tr("JSON Files (*.json)"),
        )

        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(self._results, f, indent=2)
                QMessageBox.information(
                    self,
                    self.tr("Export Successful"),
                    self.tr(f"Results exported to {file_path}"),
                )
            except Exception as e:
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr(f"Failed to export: {e}"),
                )

    def _selected_run_snapshot(self) -> Optional[RunSnapshot]:
        if not self._live_session_active or self._live_run_id is None:
            return None
        run_id = self._live_run_id if self._selected_run_id is None else self._selected_run_id
        if run_id is None:
            return None
        return self._runs.get(int(run_id))

    def _render_entry_png(self, *, entry: Dict[str, Any], output_path: Path) -> None:
        payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
        grid = payload.get("grid")
        if not isinstance(grid, list) or not grid or not all(isinstance(r, list) for r in grid):
            raise ValueError("No grid data for this solution.")
        grid_norm = [[str(cell) for cell in row] for row in grid]

        from sst.visualization.render_sst import render_sst

        panel_names: List[str] = []
        raw_panels = payload.get("panel_names")
        if isinstance(raw_panels, list) and all(isinstance(p, str) for p in raw_panels):
            panel_names = [str(p) for p in raw_panels]
        if not panel_names and grid_norm and isinstance(grid_norm[0], list):
            panel_names = [f"P{i + 1}" for i in range(len(grid_norm[0]))]

        symmetry_line = bool(payload.get("symmetry_line", True))
        render_sst(
            panels=panel_names,
            grid=grid_norm,
            symmetry_line=symmetry_line,
            title="",
            output_path=str(output_path),
        )

    def _on_save_run(self) -> None:
        snapshot = self._selected_run_snapshot()
        if snapshot is None:
            return

        out_dir = QFileDialog.getExistingDirectory(self, self.tr("Save Run Export"), "")
        if not out_dir:
            return
        out_path = Path(out_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        entries = list(snapshot.topn_entries)
        run_summary = {
            "run_id": snapshot.run_id,
            "seed": snapshot.seed,
            "mode": snapshot.mode,
            "next_count": snapshot.next_count,
            "ban_count": snapshot.ban_count,
            "effective_auto_next_time_sec": snapshot.effective_auto_next_time_sec,
            "effective_auto_next_penalty": snapshot.effective_auto_next_penalty,
            "bans_applied": snapshot.bans_applied,
            "exported_at_ms": int(time.time() * 1000),
            "topn": [
                {
                    "rank": idx + 1,
                    "solution_id": e.get("solution_id"),
                    "soft_penalty_total": e.get("soft_penalty_total"),
                    "found_elapsed_ms": e.get("found_elapsed_ms"),
                    "signature": e.get("signature"),
                    "status": e.get("status"),
                }
                for idx, e in enumerate(entries)
            ],
        }
        (out_path / "run_summary.json").write_text(
            json.dumps(run_summary, indent=2), encoding="utf-8"
        )

        for idx, entry in enumerate(entries):
            rank = idx + 1
            solution_id = entry.get("solution_id") or rank
            json_path = out_path / f"solution_{rank}_{solution_id}.json"
            png_path = out_path / f"solution_{rank}_{solution_id}.png"

            solution_obj = {
                "rank": rank,
                "run_id": snapshot.run_id,
                "seed": snapshot.seed,
                "mode": snapshot.mode,
                "next_count": snapshot.next_count,
                "ban_count": snapshot.ban_count,
                "effective_auto_next_time_sec": snapshot.effective_auto_next_time_sec,
                "effective_auto_next_penalty": snapshot.effective_auto_next_penalty,
                "bans_applied": snapshot.bans_applied,
                "entry": entry,
            }
            json_path.write_text(json.dumps(solution_obj, indent=2), encoding="utf-8")
            try:
                self._render_entry_png(entry=entry, output_path=png_path)
            except Exception:
                # PNG is best-effort; keep JSON export robust.
                pass

        QMessageBox.information(
            self,
            self.tr("Export Successful"),
            self.tr(f"Run exported to {out_path}"),
        )

    def _on_save_session(self) -> None:
        if not self._live_session_active or self._live_run_id is None:
            return

        out_dir = QFileDialog.getExistingDirectory(self, self.tr("Save Session Export"), "")
        if not out_dir:
            return
        root = Path(out_dir) / "session_export"
        runs_root = root / "runs"
        runs_root.mkdir(parents=True, exist_ok=True)

        archived_run_ids: List[int] = []
        for idx in range(1, self._run_selector_combo.count()):
            data = self._run_selector_combo.itemData(idx)
            try:
                if data is not None:
                    archived_run_ids.append(int(data))
            except Exception:
                continue
        run_ids = archived_run_ids + [int(self._live_run_id)]

        session_summary = {
            "exported_at_ms": int(time.time() * 1000),
            "live_run_id": int(self._live_run_id),
            "runs": [],
        }

        for run_id in run_ids:
            snap = self._runs.get(int(run_id))
            if snap is None:
                continue
            run_dir = runs_root / str(run_id)
            sol_dir = run_dir / "solutions"
            sol_dir.mkdir(parents=True, exist_ok=True)

            entries = list(snap.topn_entries)
            run_summary = {
                "run_id": snap.run_id,
                "seed": snap.seed,
                "mode": snap.mode,
                "next_count": snap.next_count,
                "ban_count": snap.ban_count,
                "effective_auto_next_time_sec": snap.effective_auto_next_time_sec,
                "effective_auto_next_penalty": snap.effective_auto_next_penalty,
                "bans_applied": snap.bans_applied,
                "exported_at_ms": int(time.time() * 1000),
                "topn": [
                    {
                        "rank": idx + 1,
                        "solution_id": e.get("solution_id"),
                        "soft_penalty_total": e.get("soft_penalty_total"),
                        "found_elapsed_ms": e.get("found_elapsed_ms"),
                        "signature": e.get("signature"),
                        "status": e.get("status"),
                    }
                    for idx, e in enumerate(entries)
                ],
            }
            (run_dir / "run_summary.json").write_text(
                json.dumps(run_summary, indent=2), encoding="utf-8"
            )

            for idx, entry in enumerate(entries):
                rank = idx + 1
                solution_id = entry.get("solution_id") or rank
                json_path = sol_dir / f"solution_{rank}_{solution_id}.json"
                png_path = sol_dir / f"solution_{rank}_{solution_id}.png"
                json_path.write_text(
                    json.dumps(
                        {
                            "rank": rank,
                            "run_id": snap.run_id,
                            "seed": snap.seed,
                            "mode": snap.mode,
                            "next_count": snap.next_count,
                            "ban_count": snap.ban_count,
                            "effective_auto_next_time_sec": snap.effective_auto_next_time_sec,
                            "effective_auto_next_penalty": snap.effective_auto_next_penalty,
                            "bans_applied": snap.bans_applied,
                            "entry": entry,
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                try:
                    self._render_entry_png(entry=entry, output_path=png_path)
                except Exception:
                    pass

            session_summary["runs"].append(
                {
                    "run_id": snap.run_id,
                    "seed": snap.seed,
                    "mode": snap.mode,
                    "next_count": snap.next_count,
                    "ban_count": snap.ban_count,
                    "effective_auto_next_time_sec": snap.effective_auto_next_time_sec,
                    "effective_auto_next_penalty": snap.effective_auto_next_penalty,
                    "bans_applied": snap.bans_applied,
                    "topn_count": len(entries),
                    "is_live": snap.run_id == int(self._live_run_id),
                }
            )

        (root / "session_summary.json").write_text(
            json.dumps(session_summary, indent=2), encoding="utf-8"
        )

        QMessageBox.information(
            self,
            self.tr("Export Successful"),
            self.tr(f"Session exported to {root}"),
        )

    def _on_export_png(self) -> None:
        """Export current image to PNG file."""
        if self._selected_leaderboard_entry is not None:
            entry = self._selected_leaderboard_entry
            payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
            grid = payload.get("grid")
            if not isinstance(grid, list) or not grid or not all(isinstance(r, list) for r in grid):
                QMessageBox.warning(self, self.tr("Export Failed"), self.tr("No grid data for this solution."))
                return
            grid_norm = [[str(cell) for cell in row] for row in grid]

            file_path, _ = QFileDialog.getSaveFileName(
                self,
                self.tr("Export Image"),
                f"solution_run{payload.get('run_id','')}_id{payload.get('solution_id','')}.png",
                self.tr("PNG Files (*.png)"),
            )
            if not file_path:
                return
            try:
                from sst.visualization.render_sst import render_sst

                panel_names: List[str] = []
                raw_panels = payload.get("panel_names")
                if isinstance(raw_panels, list) and all(isinstance(p, str) for p in raw_panels):
                    panel_names = [str(p) for p in raw_panels]
                if not panel_names and grid_norm and isinstance(grid_norm[0], list):
                    panel_names = [f"P{i + 1}" for i in range(len(grid_norm[0]))]

                symmetry_line = bool(payload.get("symmetry_line", True))
                render_sst(
                    panels=panel_names,
                    grid=grid_norm,
                    symmetry_line=symmetry_line,
                    title="",
                    output_path=file_path,
                )
                QMessageBox.information(
                    self,
                    self.tr("Export Successful"),
                    self.tr(f"Image exported to {file_path}"),
                )
            except Exception as e:
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr(f"Failed to export: {e}"),
                )
            return

        if self._current_index < 0 or self._current_index >= len(self._image_files):
            return

        source_path = self._image_files[self._current_index]
        if not source_path.exists():
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Export Image"),
            f"solution_{self._current_index + 1}.png",
            self.tr("PNG Files (*.png)"),
        )

        if file_path:
            try:
                import shutil
                shutil.copy(source_path, file_path)
                QMessageBox.information(
                    self,
                    self.tr("Export Successful"),
                    self.tr(f"Image exported to {file_path}"),
                )
            except Exception as e:
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr(f"Failed to export: {e}"),
                )

    def _on_open_folder(self) -> None:
        """Open the artifacts folder."""
        open_path: Optional[Path] = None
        if self._selected_leaderboard_entry is not None:
            payload = (
                self._selected_leaderboard_entry.get("payload")
                if isinstance(self._selected_leaderboard_entry.get("payload"), dict)
                else {}
            )
            solution_dir = payload.get("solution_dir")
            artifacts_dir = payload.get("artifacts_dir")
            for candidate in (solution_dir, artifacts_dir):
                if isinstance(candidate, str) and candidate:
                    path = Path(candidate)
                    if path.exists():
                        open_path = path
                        break
            if open_path is None and isinstance(artifacts_dir, str) and artifacts_dir:
                open_path = Path(artifacts_dir)
        if open_path is None:
            if self._artifacts_dir is None or not self._artifacts_dir.exists():
                return
            open_path = self._artifacts_dir
        if not open_path.exists():
            return

        try:
            if sys.platform == "darwin":
                subprocess.run(["open", str(open_path)])
            elif sys.platform == "win32":
                os.startfile(str(open_path))
            else:
                subprocess.run(["xdg-open", str(open_path)])
        except Exception as e:
            QMessageBox.warning(
                self,
                self.tr("Error"),
                self.tr(f"Failed to open folder: {e}"),
            )

    def clear(self) -> None:
        """Clear all results."""
        self._results = None
        self._artifacts_dir = None
        self._image_files = []
        self._current_index = -1
        self._thumbnails_list.clear()
        self._preview_label.setText(self.tr("No solution to display"))
        self._preview_label.setPixmap(QPixmap())
        self._preview_stack.setCurrentWidget(self._preview_label)
        self._details_text.setText("")
        self._export_json_button.setEnabled(False)
        self._export_png_button.setEnabled(False)
        self._open_folder_button.setEnabled(False)
