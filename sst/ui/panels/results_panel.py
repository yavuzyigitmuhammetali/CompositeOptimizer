"""
Results panel with preview, thumbnails, and export functionality.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from copy import deepcopy
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QObject, QLocale, QSettings, QThread, Signal, Slot, Qt
from PySide6.QtGui import QColor, QFont, QPalette, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QToolButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from sst.leaderboard import signature_from_grid
from sst.ui.adaptive import ViewportClass
from sst.ui.dialogs.abd_report_dialog import AbdReportDialog
from sst.ui.dialogs.solution_edit_dialog import SolutionEditDialog
from sst.ui.leaderboard_state import (
    leaderboard_entry_fingerprint,
    leaderboard_fingerprint,
)
from sst.ui.platform import open_path_in_file_manager
from sst.ui.theme import polish_window_surface
from sst.ui.xlsx_export import WorkbookCell, WorksheetSpec, write_workbook
from sst.locale_utils import build_locale_resolution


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


_ALL_RUNS_SELECTOR_DATA = 0
_VARIANTS_SELECTOR_DATA = "__variants__"


class _RunSelectorCombo(QComboBox):
    def count(self) -> int:  # type: ignore[override]
        total = int(super().count())
        has_live_selector = any(self.itemData(idx) is None for idx in range(total))
        if (
            total > 0
            and has_live_selector
            and self.itemData(0) == _ALL_RUNS_SELECTOR_DATA
        ):
            return total - 1
        return total

    def actual_count(self) -> int:
        return int(super().count())


class _DetailedPdfExportWorker(QObject):
    completed = Signal(str)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        *,
        grid: List[List[str]],
        panel_names: List[str],
        solver_rule_report: Dict[str, Any],
        materials: Dict[str, Any],
        output_pdf_path: str,
        artifacts_dir: str,
        symmetry_line: bool,
        report_language: str,
    ) -> None:
        super().__init__()
        self.grid = grid
        self.panel_names = panel_names
        self.solver_rule_report = solver_rule_report
        self.materials = dict(materials)
        self.output_pdf_path = output_pdf_path
        self.artifacts_dir = artifacts_dir
        self.symmetry_line = symmetry_line
        self.report_language = str(report_language)

    @Slot()
    def run(self) -> None:
        try:
            from sst.reporting import build_detailed_pdf_report, evaluate_sst_detailed

            report = evaluate_sst_detailed(
                grid=self.grid,
                panel_names=self.panel_names,
                solver_rule_report=self.solver_rule_report,
                materials=self.materials,
                output_dir=self.artifacts_dir,
                symmetry_line=self.symmetry_line,
                language=self.report_language,
            )
            build_detailed_pdf_report(
                report=report,
                output_path=self.output_pdf_path,
                language=self.report_language,
            )
            self.completed.emit(self.output_pdf_path)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()


class _AbdReportWorker(QObject):
    completed = Signal(dict)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        *,
        grid: List[List[str]],
        panel_names: List[str],
        materials: Dict[str, Any],
    ) -> None:
        super().__init__()
        self.grid = [[str(cell) for cell in row] for row in grid]
        self.panel_names = [str(name) for name in panel_names]
        self.materials = dict(materials)

    @Slot()
    def run(self) -> None:
        try:
            from sst.abd import compute_abd_report

            report = compute_abd_report(
                grid=self.grid,
                panel_names=self.panel_names,
                materials=self.materials,
            )
            self.completed.emit(report.to_dict())
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()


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
        self._selected_signature_by_run: Dict[Any, Optional[str]] = {}
        self._manual_variants: List[Dict[str, Any]] = []
        self._manual_variant_counter: int = 0
        self._topn_available: bool = False
        self._topn_expanded: bool = True
        self._compact_mode = False
        self._viewport_class = ViewportClass.MEDIUM
        self._detailed_pdf_thread: Optional[QThread] = None
        self._detailed_pdf_worker: Optional[_DetailedPdfExportWorker] = None
        self._detailed_export_available: bool = False
        self._abd_thread: Optional[QThread] = None
        self._abd_worker: Optional[_AbdReportWorker] = None
        self._abd_available: bool = False
        self._abd_unavailable_reason: str = ""
        self._abd_report_dialog: Optional[AbdReportDialog] = None
        self._workspace_splitter: Optional[QSplitter] = None
        self._topn_sidebar_width_px: Optional[int] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Live Top-N leaderboard (shared for TEST/LIVE)
        self._leaderboard_group = QGroupBox("")
        self._leaderboard_group.setObjectName("topNFooter")
        self._leaderboard_group.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        leaderboard_layout = QVBoxLayout(self._leaderboard_group)

        run_row = QHBoxLayout()
        self._run_selector_label = QLabel(self.tr("Run:"))
        self._run_selector_combo = _RunSelectorCombo()
        self._go_live_button = QPushButton(self.tr("Go to Live"))
        self._go_live_button.clicked.connect(self._go_to_live_run)
        run_row.addWidget(self._run_selector_label)
        run_row.addWidget(self._run_selector_combo, 1)
        run_row.addWidget(self._go_live_button)
        leaderboard_layout.addLayout(run_row)

        self._history_indicator_label = QLabel(
            self.tr("Viewing history — live updates continue in background")
        )
        self._history_indicator_label.setProperty("variant", "muted")
        leaderboard_layout.addWidget(self._history_indicator_label)

        self._session_stats_label = QLabel("")
        self._session_stats_label.setProperty("variant", "muted")
        leaderboard_layout.addWidget(self._session_stats_label)

        self._run_selector_label.setVisible(False)
        self._run_selector_combo.setVisible(False)
        self._go_live_button.setVisible(False)
        self._go_live_button.setEnabled(False)
        self._history_indicator_label.setVisible(False)
        self._session_stats_label.setVisible(False)

        # Avoid QComboBox emitting currentIndexChanged during widget construction on some platforms.
        self._run_selector_combo.blockSignals(True)
        self._run_selector_combo.addItem(
            self.tr("All (session)"), _ALL_RUNS_SELECTOR_DATA
        )
        self._run_selector_combo.addItem(self.tr("Live (current run)"), None)
        self._run_selector_combo.setCurrentIndex(0)
        self._run_selector_combo.blockSignals(False)

        self._leaderboard_table = QTableWidget(0, 6)
        self._leaderboard_table.setHorizontalHeaderLabels(
            [
                self.tr("Rank"),
                self.tr("Run"),
                self.tr("Found (s)"),
                self.tr("Penalty"),
                self.tr("Solution ID"),
                self.tr("Signature"),
            ]
        )
        self._leaderboard_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._leaderboard_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._leaderboard_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self._leaderboard_table.verticalHeader().setVisible(False)
        self._leaderboard_table.horizontalHeader().setStretchLastSection(True)
        self._leaderboard_table.itemSelectionChanged.connect(
            self._on_leaderboard_selection_changed
        )
        self._leaderboard_table.cellDoubleClicked.connect(
            self._on_leaderboard_cell_double_clicked
        )
        leaderboard_layout.addWidget(self._leaderboard_table)
        self._leaderboard_group.setVisible(False)
        self._topn_toggle_button = QToolButton()
        self._topn_toggle_button.setCheckable(True)
        self._topn_toggle_button.setChecked(True)
        self._topn_toggle_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self._topn_toggle_button.setArrowType(Qt.ArrowType.DownArrow)
        self._topn_toggle_button.setText(self.tr("Top-N Live Leaderboard"))
        self._topn_toggle_button.toggled.connect(self._on_topn_toggle_changed)
        self._topn_toggle_button.setAutoRaise(True)

        self._topn_footer_widget = QWidget()
        topn_layout = QVBoxLayout(self._topn_footer_widget)
        topn_layout.setContentsMargins(0, 0, 0, 0)
        topn_layout.setSpacing(4)
        topn_layout.addWidget(self._topn_toggle_button)
        topn_layout.addWidget(self._leaderboard_group, 1)
        self._topn_footer_widget.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Expanding,
        )
        self._topn_footer_widget.setVisible(False)

        # Preview area spans the whole right workspace.
        self._preview_widget = QWidget()
        self._preview_widget.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Expanding,
        )
        preview_layout = QVBoxLayout(self._preview_widget)
        preview_layout.setContentsMargins(8, 8, 8, 8)
        preview_layout.setSpacing(8)

        # Preview header with zoom and actions.
        preview_header = QHBoxLayout()
        self._preview_title_label = QLabel(self.tr("Preview"))
        self._preview_title_label.setProperty("variant", "value")
        preview_header.addWidget(self._preview_title_label)

        preview_header.addStretch()

        zoom_label = QLabel(self.tr("Zoom:"))
        preview_header.addWidget(zoom_label)

        self._zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self._zoom_slider.setRange(1, 200)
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

        actions_row = QHBoxLayout()
        actions_row.addStretch()

        self._calculate_abd_button = QPushButton(self.tr("Calculate ABD"))
        self._calculate_abd_button.clicked.connect(self._on_calculate_abd)
        self._calculate_abd_button.setEnabled(False)
        actions_row.addWidget(self._calculate_abd_button)

        self._edit_solution_button = QPushButton(self.tr("Edit Solution…"))
        self._edit_solution_button.clicked.connect(self._on_edit_solution)
        self._edit_solution_button.setEnabled(False)
        actions_row.addWidget(self._edit_solution_button)

        self._export_json_button = QPushButton(self.tr("Export JSON"))
        self._export_json_button.clicked.connect(self._on_export_json)
        self._export_json_button.setEnabled(False)
        actions_row.addWidget(self._export_json_button)

        self._export_png_button = QPushButton(self.tr("Export PNG"))
        self._export_png_button.clicked.connect(self._on_export_png)
        self._export_png_button.setEnabled(False)
        actions_row.addWidget(self._export_png_button)

        self._export_excel_button = QPushButton(self.tr("Export Excel"))
        self._export_excel_button.clicked.connect(self._on_export_excel)
        self._export_excel_button.setEnabled(False)
        actions_row.addWidget(self._export_excel_button)

        self._export_detailed_pdf_button = QPushButton(self.tr("Export Detailed PDF"))
        self._export_detailed_pdf_button.clicked.connect(self._on_export_detailed_pdf)
        self._export_detailed_pdf_button.setEnabled(False)
        actions_row.addWidget(self._export_detailed_pdf_button)

        self._open_folder_button = QPushButton(self.tr("Open Folder"))
        self._open_folder_button.clicked.connect(self._on_open_folder)
        self._open_folder_button.setEnabled(False)
        actions_row.addWidget(self._open_folder_button)

        self._save_run_button = QPushButton(self.tr("Save Run…"))
        self._save_run_button.setEnabled(False)
        self._save_run_button.clicked.connect(self._on_save_run)
        actions_row.addWidget(self._save_run_button)

        self._save_session_button = QPushButton(self.tr("Save Session…"))
        self._save_session_button.setEnabled(False)
        self._save_session_button.clicked.connect(self._on_save_session)
        actions_row.addWidget(self._save_session_button)

        preview_layout.addLayout(actions_row)

        # Preview image
        self._preview_scroll = QScrollArea()
        self._preview_scroll.setObjectName("previewScroll")
        self._preview_scroll.setWidgetResizable(True)
        self._preview_scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._preview_stack = QStackedWidget()

        self._preview_label = QLabel()
        self._preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_label.setText(self.tr("No solution to display"))
        self._preview_label.setProperty("variant", "muted")
        self._preview_stack.addWidget(self._preview_label)

        self._grid_table = QTableWidget(0, 0)
        self._grid_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._grid_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self._grid_table.verticalHeader().setVisible(False)
        self._grid_table.horizontalHeader().setVisible(False)
        self._preview_stack.addWidget(self._grid_table)

        self._preview_scroll.setWidget(self._preview_stack)
        preview_layout.addWidget(self._preview_scroll, 1)

        # Keep details in-memory for existing workflows/tests without occupying UI space.
        self._details_text = QTextEdit(self)
        self._details_text.setObjectName("detailsText")
        self._details_text.setReadOnly(True)
        self._details_text.hide()

        # Keep thumbnail list off-layout as a compatibility cache.
        self._thumbnails_list = QListWidget(self)
        self._thumbnails_list.hide()
        self._thumbnails_list.currentRowChanged.connect(self._on_thumbnail_selected)

        self._workspace_splitter = QSplitter(Qt.Orientation.Horizontal)
        self._workspace_splitter.setChildrenCollapsible(False)
        self._workspace_splitter.addWidget(self._topn_footer_widget)
        self._workspace_splitter.addWidget(self._preview_widget)
        self._workspace_splitter.setStretchFactor(0, 0)
        self._workspace_splitter.setStretchFactor(1, 1)
        self._workspace_splitter.splitterMoved.connect(
            self._on_workspace_splitter_moved
        )
        layout.addWidget(self._workspace_splitter, 1)
        self._update_sidebar_visibility()

        # Connect after all controls are created; otherwise early signals can fire before attributes exist.
        self._run_selector_combo.currentIndexChanged.connect(
            self._on_run_selector_changed
        )

    def reset_session(self) -> None:
        """Reset LIVE session history (called on Stop → Start)."""
        self._runs = {}
        self._live_run_id = None
        self._selected_run_id = _ALL_RUNS_SELECTOR_DATA
        self._selected_signature_by_run = {}
        self._live_session_active = False
        self._manual_variants = []
        self._manual_variant_counter = 0

        self._run_selector_combo.blockSignals(True)
        self._run_selector_combo.clear()
        self._run_selector_combo.addItem(
            self.tr("All (session)"), _ALL_RUNS_SELECTOR_DATA
        )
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
        self._set_abd_available(False, self.tr("Select a solution first."))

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
        was_session_active = bool(self._live_session_active)

        self._live_session_active = True
        self._topn_available = True
        self._update_sidebar_visibility()
        self._run_selector_label.setVisible(True)
        self._run_selector_combo.setVisible(True)
        self._go_live_button.setVisible(True)
        live_selector_index = self._live_selector_index()
        had_live_selector = live_selector_index >= 0
        if live_selector_index < 0:
            self._run_selector_combo.insertItem(1, self.tr("Live (current run)"), None)
        else:
            self._run_selector_combo.setItemText(
                live_selector_index, self.tr("Live (current run)")
            )

        self._live_run_id = run_id_i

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
            snapshot.started_at_monotonic = (
                snapshot.started_at_monotonic or time.monotonic()
            )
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
        self._selected_signature_by_run[None] = None

        if not was_session_active:
            self._selected_run_id = _ALL_RUNS_SELECTOR_DATA
            self._selected_leaderboard_entry = None
            self._leaderboard_selected_signature = None
            self._selected_signature_by_run[_ALL_RUNS_SELECTOR_DATA] = None
            self._run_selector_combo.blockSignals(True)
            self._run_selector_combo.setCurrentIndex(0)
            self._run_selector_combo.blockSignals(False)
        elif not had_live_selector:
            self._selected_run_id = None
            self._selected_leaderboard_entry = None
            self._leaderboard_selected_signature = self._selected_signature_by_run.get(
                None
            )
            self._run_selector_combo.blockSignals(True)
            self._run_selector_combo.setCurrentIndex(self._live_selector_index())
            self._run_selector_combo.blockSignals(False)
        elif self._selected_run_id is None:
            self._selected_leaderboard_entry = None
            self._leaderboard_selected_signature = None

        self._refresh_current_view()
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

        if self._live_run_id == run_id_i:
            live_selector_index = self._live_selector_index()
            if live_selector_index >= 0:
                self._run_selector_combo.removeItem(live_selector_index)

        if self._index_for_run_id(run_id_i) < 0:
            self._run_selector_combo.addItem(
                self.tr("Seed {seed} (Run {run_id})").format(
                    seed=seed_i, run_id=run_id_i
                ),
                run_id_i,
            )

    def update_live_leaderboard(
        self, *, run_id: int, entries: List[Dict[str, Any]]
    ) -> None:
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
        if self._selected_run_id == _ALL_RUNS_SELECTOR_DATA:
            should_render = True
        elif self._selected_run_id is None and self._live_run_id == run_id_i:
            should_render = True
        if self._selected_run_id is not None and self._selected_run_id == run_id_i:
            should_render = True
        if should_render:
            self._refresh_current_view()
        else:
            self._update_history_indicator()
            self._update_session_stats()

    def _index_for_run_id(self, run_id: int) -> int:
        for idx in range(self._run_selector_combo.actual_count()):
            if self._run_selector_combo.itemData(idx) == run_id:
                return idx
        return -1

    def _live_selector_index(self) -> int:
        for idx in range(self._run_selector_combo.actual_count()):
            if self._run_selector_combo.itemData(idx) is None:
                return idx
        return -1

    def _on_run_selector_changed(self, _index: int) -> None:
        # Defensive: on some platforms QComboBox can emit signals during widget construction.
        if not hasattr(self, "_export_json_button"):
            return
        data = self._run_selector_combo.currentData()
        if data == _ALL_RUNS_SELECTOR_DATA:
            self._selected_run_id = _ALL_RUNS_SELECTOR_DATA
            self._leaderboard_selected_signature = self._selected_signature_by_run.get(
                _ALL_RUNS_SELECTOR_DATA
            )
            self._selected_leaderboard_entry = None
            self._export_json_button.setEnabled(False)
            self._export_png_button.setEnabled(False)
            self._export_excel_button.setEnabled(False)
            self._edit_solution_button.setEnabled(False)
            self._open_folder_button.setEnabled(False)
            self._set_detailed_export_available(False)
            self._update_abd_button_state()
            self._refresh_current_view()
            return
        if data is None:
            self._selected_run_id = None
            self._leaderboard_selected_signature = self._selected_signature_by_run.get(
                None
            )
            self._selected_leaderboard_entry = None
            self._export_json_button.setEnabled(False)
            self._export_png_button.setEnabled(False)
            self._export_excel_button.setEnabled(False)
            self._edit_solution_button.setEnabled(False)
            self._open_folder_button.setEnabled(False)
            self._set_detailed_export_available(False)
            self._update_abd_button_state()
            self._refresh_current_view()
            return
        if data == _VARIANTS_SELECTOR_DATA:
            self._selected_run_id = _VARIANTS_SELECTOR_DATA
            self._leaderboard_selected_signature = self._selected_signature_by_run.get(
                _VARIANTS_SELECTOR_DATA
            )
            self._selected_leaderboard_entry = None
            self._export_json_button.setEnabled(False)
            self._export_png_button.setEnabled(False)
            self._export_excel_button.setEnabled(False)
            self._edit_solution_button.setEnabled(False)
            self._open_folder_button.setEnabled(False)
            self._set_detailed_export_available(False)
            self._update_abd_button_state()
            self._refresh_current_view()
            return

        try:
            run_id_i = int(data)
        except Exception:
            return
        self._selected_run_id = run_id_i
        snap = self._runs.get(run_id_i)
        entries = list(snap.topn_entries) if snap is not None else []
        self._leaderboard_selected_signature = self._selected_signature_by_run.get(
            run_id_i
        )
        self._selected_leaderboard_entry = None
        self._export_json_button.setEnabled(False)
        self._export_png_button.setEnabled(False)
        self._export_excel_button.setEnabled(False)
        self._edit_solution_button.setEnabled(False)
        self._open_folder_button.setEnabled(False)
        self._set_detailed_export_available(False)
        self._update_abd_button_state()
        self._refresh_current_view()

    def _go_to_live_run(self) -> None:
        index = self._live_selector_index()
        if index >= 0:
            self._run_selector_combo.setCurrentIndex(index)

    def _on_topn_toggle_changed(self, expanded: bool) -> None:
        self._topn_expanded = bool(expanded)
        self._topn_toggle_button.setArrowType(
            Qt.ArrowType.DownArrow if self._topn_expanded else Qt.ArrowType.RightArrow
        )
        self._update_sidebar_visibility()

    def _update_sidebar_visibility(self) -> None:
        # Keep Top-N as a collapsible left sidebar next to preview.
        self._topn_footer_widget.setVisible(self._topn_available)
        if not self._topn_available:
            return
        self._leaderboard_group.setVisible(self._topn_expanded)
        self._topn_toggle_button.setArrowType(
            Qt.ArrowType.DownArrow if self._topn_expanded else Qt.ArrowType.RightArrow
        )
        if self._topn_expanded:
            self._topn_footer_widget.setMinimumWidth(
                self._leaderboard_sidebar_min_width()
            )
            self._topn_footer_widget.setMaximumWidth(
                self._leaderboard_sidebar_max_width()
            )
        else:
            self._topn_footer_widget.setMinimumWidth(0)
            self._topn_footer_widget.setMaximumWidth(
                self._leaderboard_collapsed_width()
            )
        self._apply_sidebar_splitter_size()

    @Slot(int, int)
    def _on_workspace_splitter_moved(self, _pos: int, _index: int) -> None:
        if (
            not self._topn_available
            or not self._topn_expanded
            or self._workspace_splitter is None
        ):
            return
        sizes = self._workspace_splitter.sizes()
        if len(sizes) < 2:
            return
        left = int(sizes[0])
        if left <= 0:
            return
        self._topn_sidebar_width_px = left

    def _apply_sidebar_splitter_size(self) -> None:
        if self._workspace_splitter is None:
            return
        sizes = self._workspace_splitter.sizes()
        total = sum(int(s) for s in sizes)
        if total <= 0:
            total = max(2, int(self.width()) or 2)

        if self._topn_expanded and self._topn_available:
            preferred = (
                int(self._topn_sidebar_width_px)
                if self._topn_sidebar_width_px is not None
                else self._leaderboard_sidebar_width()
            )
            min_width = self._leaderboard_sidebar_min_width()
            max_width = min(
                self._leaderboard_sidebar_max_width(), max(min_width, total - 200)
            )
            left = min(max(preferred, min_width), max_width)
        else:
            left = self._leaderboard_collapsed_width() if self._topn_available else 0
        right = max(1, total - int(left))
        self._workspace_splitter.setSizes([int(left), right])

    def _leaderboard_sidebar_width(self) -> int:
        if self._viewport_class == ViewportClass.SMALL:
            base = 420
        elif self._viewport_class == ViewportClass.LARGE:
            base = 560
        else:
            base = 480
        if self._compact_mode:
            base = max(360, base - 60)
        return base

    @staticmethod
    def _leaderboard_sidebar_min_width() -> int:
        return 300

    @staticmethod
    def _leaderboard_sidebar_max_width() -> int:
        return 900

    @staticmethod
    def _leaderboard_collapsed_width() -> int:
        return 48

    def _update_history_indicator(self) -> None:
        if not self._live_session_active:
            self._history_indicator_label.setVisible(False)
            self._go_live_button.setEnabled(False)
            return
        if self._selected_run_id == _ALL_RUNS_SELECTOR_DATA:
            self._history_indicator_label.setText(
                self.tr(
                    "Showing all unique session results and manual variants — live updates are included automatically"
                )
            )
            self._history_indicator_label.setVisible(True)
            self._go_live_button.setEnabled(True)
            return
        if self._variants_view_selected(self._selected_run_id):
            self._history_indicator_label.setText(
                self.tr("Viewing manual variants — solver runs continue in background")
            )
            self._history_indicator_label.setVisible(True)
            self._go_live_button.setEnabled(True)
            return
        if self._selected_run_id is not None:
            self._history_indicator_label.setText(
                self.tr(
                    "Viewing Run {run_id} history — live updates continue in background"
                ).format(run_id=int(self._selected_run_id))
            )
            self._history_indicator_label.setVisible(True)
            self._go_live_button.setEnabled(True)
            return
        self._history_indicator_label.setVisible(False)
        self._go_live_button.setEnabled(False)

    def _update_session_stats(self) -> None:
        if not self._live_session_active or not self._runs:
            self._session_stats_label.setVisible(False)
            self._session_stats_label.setText("")
            return

        parts: List[str] = []
        if self._selected_run_id == _ALL_RUNS_SELECTOR_DATA:
            parts.append(
                self.tr(
                    "Session: {solutions} unique solver solutions, {variants} manual variants across {runs} runs."
                ).format(
                    solutions=len(self._session_unique_entries()),
                    variants=len(self._manual_variants),
                    runs=len(self._runs),
                )
            )
            parts.append(self.tr("Lower penalty is better."))
        elif self._variants_view_selected(self._selected_run_id):
            parts.append(
                self.tr("Variants: {count} manual variants in this session.").format(
                    count=len(self._manual_variants)
                )
            )
            parts.append(
                self.tr(
                    "Manual variants are audit-driven and do not have a solver penalty."
                )
            )
        else:
            snap = self._selected_run_snapshot()
            if snap is None:
                self._session_stats_label.setVisible(False)
                self._session_stats_label.setText("")
                return
            label = (
                self.tr("Current run")
                if self._selected_run_id is None
                else self.tr("Run {run_id}").format(run_id=int(snap.run_id))
            )
            parts.append(
                self.tr("{label}: {solutions} unique solutions.").format(
                    label=label,
                    solutions=len(snap.topn_entries),
                )
            )
            parts.append(self.tr("Lower penalty is better."))
            if str(snap.mode).upper() == "LIVE_DIVERSIFIED":
                diversified_parts: List[str] = []
                if snap.next_count is not None:
                    diversified_parts.append(f"next_count={int(snap.next_count)}")
                if snap.ban_count is not None:
                    diversified_parts.append(f"ban_count={int(snap.ban_count)}")
                if snap.bans_applied is not None:
                    diversified_parts.append(f"bans_applied={int(snap.bans_applied)}")
                if snap.effective_auto_next_time_sec is not None:
                    diversified_parts.append(
                        f"auto_next_time={int(snap.effective_auto_next_time_sec)}s"
                    )
                if snap.effective_auto_next_penalty is not None:
                    diversified_parts.append(
                        f"auto_next_penalty≤{int(snap.effective_auto_next_penalty)}"
                    )
                if diversified_parts:
                    parts.append(
                        self.tr("Diversified: {stats}").format(
                            stats=", ".join(diversified_parts)
                        )
                    )
        self._session_stats_label.setText(" ".join(parts))
        self._session_stats_label.setVisible(True)

    @staticmethod
    def _normalize_positive_int(value: Any) -> Optional[int]:
        try:
            normalized = int(value)
        except Exception:
            return None
        return normalized if normalized > 0 else None

    @staticmethod
    def _entry_kind(entry: Dict[str, Any]) -> str:
        return str(entry.get("entry_kind") or "solver")

    @classmethod
    def _is_manual_variant_entry(cls, entry: Dict[str, Any]) -> bool:
        return cls._entry_kind(entry) == "manual_variant"

    @staticmethod
    def _manual_edit_payload(entry: Dict[str, Any]) -> Dict[str, Any]:
        payload = entry.get("manual_edit")
        return dict(payload) if isinstance(payload, dict) else {}

    @classmethod
    def _is_manually_edited_entry(cls, entry: Dict[str, Any]) -> bool:
        return bool(cls._manual_edit_payload(entry))

    @staticmethod
    def _variants_view_selected(selected_run_id: Any) -> bool:
        return selected_run_id == _VARIANTS_SELECTOR_DATA

    def _variants_selector_index(self) -> int:
        for idx in range(self._run_selector_combo.actual_count()):
            if self._run_selector_combo.itemData(idx) == _VARIANTS_SELECTOR_DATA:
                return idx
        return -1

    def _ensure_variants_selector_entry(self) -> None:
        idx = self._variants_selector_index()
        if self._manual_variants:
            if idx < 0:
                self._run_selector_combo.addItem(
                    self.tr("Variants"), _VARIANTS_SELECTOR_DATA
                )
            else:
                self._run_selector_combo.setItemText(idx, self.tr("Variants"))
            return
        if idx >= 0:
            self._run_selector_combo.removeItem(idx)

    def _manual_variant_entries(self) -> List[Dict[str, Any]]:
        return list(self._manual_variants)

    def _entry_run_display_text(self, entry: Dict[str, Any]) -> str:
        if self._is_manual_variant_entry(entry):
            return self.tr("Variant")
        run_id = self._entry_run_id(entry)
        return "" if run_id is None else str(int(run_id))

    def _entry_penalty_display_text(self, entry: Dict[str, Any]) -> str:
        if self._is_manual_variant_entry(entry):
            return self.tr("N/A")
        value = entry.get("soft_penalty_total", "")
        return "" if value is None else str(value)

    @staticmethod
    def _entry_payload(entry: Dict[str, Any]) -> Dict[str, Any]:
        payload = entry.get("payload")
        return dict(payload) if isinstance(payload, dict) else {}

    def _entry_run_id(self, entry: Dict[str, Any]) -> Optional[int]:
        if self._is_manual_variant_entry(entry):
            return None
        payload = self._entry_payload(entry)
        return self._normalize_positive_int(payload.get("run_id", entry.get("run_id")))

    def _entry_sort_key(self, entry: Dict[str, Any]) -> Tuple[int, int, int, int]:
        payload = self._entry_payload(entry)
        try:
            penalty = int(entry.get("soft_penalty_total", 10**9) or 10**9)
        except Exception:
            penalty = 10**9
        try:
            timestamp = int(
                entry.get("timestamp_ms", payload.get("timestamp_ms", 10**15)) or 10**15
            )
        except Exception:
            timestamp = 10**15
        run_id = self._entry_run_id(entry) or 10**9
        try:
            solution_id = int(
                entry.get("solution_id", payload.get("solution_id", 10**9)) or 10**9
            )
        except Exception:
            solution_id = 10**9
        return (penalty, timestamp, run_id, solution_id)

    def _entry_with_run_context(
        self, entry: Dict[str, Any], *, fallback_run_id: int
    ) -> Dict[str, Any]:
        normalized = dict(entry)
        run_id = self._entry_run_id(entry) or int(fallback_run_id)
        normalized["run_id"] = run_id
        payload = self._entry_payload(entry)
        if payload:
            payload.setdefault("run_id", run_id)
            normalized["payload"] = payload
        return normalized

    def _session_unique_entries(self) -> List[Dict[str, Any]]:
        unique_entries: Dict[str, Dict[str, Any]] = {}
        for run_id in sorted(self._runs.keys()):
            snapshot = self._runs.get(int(run_id))
            if snapshot is None:
                continue
            for entry in snapshot.topn_entries:
                if not isinstance(entry, dict):
                    continue
                normalized = self._entry_with_run_context(
                    entry, fallback_run_id=int(run_id)
                )
                signature = str(normalized.get("signature", "") or "")
                identity = signature or leaderboard_entry_fingerprint(normalized)
                previous = unique_entries.get(identity)
                if previous is None or self._entry_sort_key(
                    normalized
                ) < self._entry_sort_key(previous):
                    unique_entries[identity] = normalized
        return sorted(unique_entries.values(), key=self._entry_sort_key)

    def _current_view_entries(self) -> List[Dict[str, Any]]:
        if self._variants_view_selected(self._selected_run_id):
            return self._manual_variant_entries()
        if self._selected_run_id == _ALL_RUNS_SELECTOR_DATA:
            return self._manual_variant_entries() + self._session_unique_entries()
        if self._selected_run_id is None:
            if self._live_run_id is None:
                return []
            snapshot = self._runs.get(int(self._live_run_id))
            return list(snapshot.topn_entries) if snapshot is not None else []
        snapshot = self._runs.get(int(self._selected_run_id))
        return list(snapshot.topn_entries) if snapshot is not None else []

    def _refresh_current_view(self) -> None:
        self.update_leaderboard(self._current_view_entries())
        self._update_history_indicator()
        self._update_session_stats()
        save_run_enabled = False
        if self._live_session_active:
            if self._variants_view_selected(self._selected_run_id):
                save_run_enabled = bool(self._manual_variants)
            elif self._selected_run_id != _ALL_RUNS_SELECTOR_DATA:
                save_run_enabled = self._selected_run_snapshot() is not None
        self._save_run_button.setEnabled(save_run_enabled)
        self._save_session_button.setEnabled(bool(self._live_session_active))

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

        eff_time = max(
            0,
            int(auto_next_time_base_sec)
            + next_count * max(0, int(auto_next_time_step_sec)),
        )
        time_max = int(auto_next_time_max_sec)
        if time_max > 0:
            eff_time = min(eff_time, time_max)

        eff_penalty = max(
            0,
            int(auto_next_penalty_base)
            + next_count * max(0, int(auto_next_penalty_step)),
        )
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
        self._topn_available = not hide_group
        self._update_sidebar_visibility()
        # Clear preview/details for new runs.
        self._preview_label.setText(self.tr("No solution to display"))
        self._preview_label.setPixmap(QPixmap())
        self._preview_stack.setCurrentWidget(self._preview_label)
        self._details_text.setText("")
        self._export_json_button.setEnabled(False)
        self._export_png_button.setEnabled(False)
        self._export_excel_button.setEnabled(False)
        self._open_folder_button.setEnabled(False)
        self._set_detailed_export_available(False)
        self._set_abd_available(False, self.tr("Select a solution first."))

    def update_leaderboard(self, entries: List[Dict[str, Any]]) -> None:
        if not isinstance(entries, list):
            return
        fingerprint = leaderboard_fingerprint(entries)
        if fingerprint == self._leaderboard_fingerprint:
            return
        self._leaderboard_fingerprint = fingerprint
        self._leaderboard_entries = list(entries)
        self._leaderboard_table.setRowCount(len(self._leaderboard_entries))
        for row, entry in enumerate(self._leaderboard_entries):
            rank_item = QTableWidgetItem(str(row + 1))
            run_item = QTableWidgetItem(self._entry_run_display_text(entry))
            penalty_item = QTableWidgetItem(self._entry_penalty_display_text(entry))
            payload = (
                entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
            )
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
            hover_summary = self._build_soft_rule_hover_summary(entry)
            for item in (
                rank_item,
                run_item,
                found_item,
                penalty_item,
                sol_id_item,
                sig_item,
            ):
                item.setToolTip(hover_summary)
            if self._is_manual_variant_entry(entry):
                font = QFont(rank_item.font())
                font.setItalic(True)
                run_item.setFont(font)
                penalty_item.setFont(font)
                variant_bg = QColor(
                    self.palette().color(QPalette.ColorRole.AlternateBase)
                )
                variant_fg = QColor(self.palette().color(QPalette.ColorRole.Text))
                for item in (
                    rank_item,
                    run_item,
                    found_item,
                    penalty_item,
                    sol_id_item,
                    sig_item,
                ):
                    item.setBackground(variant_bg)
                    item.setForeground(variant_fg)
            self._leaderboard_table.setItem(row, 0, rank_item)
            self._leaderboard_table.setItem(row, 1, run_item)
            self._leaderboard_table.setItem(row, 2, found_item)
            self._leaderboard_table.setItem(row, 3, penalty_item)
            self._leaderboard_table.setItem(row, 4, sol_id_item)
            self._leaderboard_table.setItem(row, 5, sig_item)
        self._topn_available = True
        self._update_sidebar_visibility()

        # Keep row selection stable while streaming updates arrive.
        matched_row: Optional[int] = None
        if self._leaderboard_selected_signature:
            for row, entry in enumerate(self._leaderboard_entries):
                if (
                    str(entry.get("signature", ""))
                    == self._leaderboard_selected_signature
                ):
                    matched_row = row
                    self._leaderboard_table.blockSignals(True)
                    self._leaderboard_table.setCurrentCell(row, 0)
                    self._leaderboard_table.selectRow(row)
                    self._leaderboard_table.blockSignals(False)
                    break
        if matched_row is not None:
            self._apply_leaderboard_selection(
                self._leaderboard_entries[matched_row], row=matched_row
            )
            return

        selected_rows = self._leaderboard_table.selectionModel().selectedRows()
        if selected_rows:
            row = int(selected_rows[0].row())
            if 0 <= row < len(self._leaderboard_entries):
                self._apply_leaderboard_selection(
                    self._leaderboard_entries[row], row=row
                )
                return

        self._clear_leaderboard_selection()

    def _extract_soft_rule_penalties(
        self, entry: Dict[str, Any]
    ) -> List[tuple[str, int]]:
        penalties: Dict[str, int] = {}

        breakdown = entry.get("soft_breakdown")
        if isinstance(breakdown, dict):
            for rule_name, penalty in breakdown.items():
                if not isinstance(rule_name, str):
                    continue
                try:
                    penalties[str(rule_name)] = int(penalty or 0)
                except Exception:
                    continue

        payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
        rule_report = payload.get("rule_report")
        if isinstance(rule_report, dict):
            for rule_name, report in rule_report.items():
                if not isinstance(rule_name, str) or rule_name in penalties:
                    continue
                penalty_value = report
                if isinstance(report, dict):
                    penalty_value = report.get("penalty", 0)
                try:
                    penalties[str(rule_name)] = int(penalty_value or 0)
                except Exception:
                    continue

        return sorted(penalties.items(), key=lambda item: (-item[1], item[0].lower()))

    def _build_soft_rule_hover_summary(self, entry: Dict[str, Any]) -> str:
        try:
            total = int(entry.get("soft_penalty_total", 0) or 0)
        except Exception:
            total = 0

        penalties = self._extract_soft_rule_penalties(entry)
        non_zero = [
            (rule_name, penalty) for rule_name, penalty in penalties if penalty > 0
        ]
        shown = non_zero if non_zero else penalties
        if not shown:
            return self.tr("Soft penalties: none")

        lines = [self.tr("Soft penalties (total {total}):").format(total=total)]
        max_lines = 8
        for rule_name, penalty in shown[:max_lines]:
            lines.append(f"{rule_name}: {penalty}")
        remaining = len(shown) - max_lines
        if remaining > 0:
            lines.append(self.tr("... and {count} more").format(count=remaining))
        manual_summary = self._manual_entry_summary(entry)
        if manual_summary:
            lines.append("")
            lines.append(manual_summary)
        return "\n".join(lines)

    def _manual_entry_summary(self, entry: Dict[str, Any]) -> str:
        manual_edit = self._manual_edit_payload(entry)
        if not manual_edit:
            return ""
        source_run = manual_edit.get("source_run_id")
        source_solution = manual_edit.get("source_solution_id")
        if self._is_manual_variant_entry(entry):
            return self.tr(
                "Manual variant from Run {run_id}, Solution {solution_id}"
            ).format(
                run_id=source_run if source_run not in (None, "") else "—",
                solution_id=source_solution
                if source_solution not in (None, "")
                else "—",
            )
        original_penalty = manual_edit.get(
            "original_solver_penalty", entry.get("soft_penalty_total", "")
        )
        return self.tr(
            "Manually edited solver solution. Original solver penalty: {penalty}"
        ).format(
            penalty=original_penalty if original_penalty not in (None, "") else "—"
        )

    def _find_manual_variant_by_signature(
        self, signature: str
    ) -> Optional[Dict[str, Any]]:
        for entry in self._manual_variants:
            if str(entry.get("signature", "") or "") == str(signature or ""):
                return entry
        return None

    def _locate_entry_storage(
        self, entry: Dict[str, Any]
    ) -> tuple[Optional[List[Dict[str, Any]]], Optional[int]]:
        if self._is_manual_variant_entry(entry):
            target_signature = str(entry.get("signature", "") or "")
            target_solution = str(entry.get("solution_id", "") or "")
            for index, candidate in enumerate(self._manual_variants):
                if candidate is entry:
                    return self._manual_variants, index
                if (
                    target_signature
                    and str(candidate.get("signature", "") or "") != target_signature
                ):
                    continue
                if (
                    target_solution
                    and str(candidate.get("solution_id", "") or "") != target_solution
                ):
                    continue
                return self._manual_variants, index
            return None, None

        target_signature = str(entry.get("signature", "") or "")
        target_solution = str(entry.get("solution_id", "") or "")
        target_run = self._entry_run_id(entry)
        candidate_runs = (
            [target_run] if target_run is not None else sorted(self._runs.keys())
        )
        for run_id in candidate_runs:
            if run_id is None:
                continue
            snapshot = self._runs.get(int(run_id))
            if snapshot is None:
                continue
            for index, candidate in enumerate(snapshot.topn_entries):
                if candidate is entry:
                    return snapshot.topn_entries, index
                candidate_signature = str(candidate.get("signature", "") or "")
                candidate_solution = str(candidate.get("solution_id", "") or "")
                if target_signature and candidate_signature != target_signature:
                    continue
                if target_solution and candidate_solution != target_solution:
                    continue
                return snapshot.topn_entries, index
        return None, None

    def _extract_entry_for_editor(
        self,
        entry: Dict[str, Any],
    ) -> tuple[List[List[str]], List[str], Dict[str, Any]]:
        payload = self._entry_payload(entry)
        raw_grid = payload.get("grid")
        if (
            not isinstance(raw_grid, list)
            or not raw_grid
            or not all(isinstance(row, list) for row in raw_grid)
        ):
            raise ValueError(self.tr("No grid payload available for this solution."))
        grid = [[str(cell) for cell in row] for row in raw_grid]
        width = len(grid[0])
        for row_idx, row in enumerate(grid):
            if len(row) != width:
                raise ValueError(
                    self.tr(
                        "Selected solution grid has inconsistent width at row {row}."
                    ).format(row=row_idx + 1)
                )
        panel_names = self._resolve_payload_panel_names(payload, width)
        materials = self._extract_materials_for_payload(payload)
        return grid, panel_names, materials

    def _build_manual_edit_metadata(
        self,
        *,
        source_entry: Dict[str, Any],
        save_mode: str,
        audit_delta: Any,
        variant_index: Optional[int] = None,
    ) -> Dict[str, Any]:
        payload = self._entry_payload(source_entry)
        existing = self._manual_edit_payload(source_entry)
        manual_edit: Dict[str, Any] = {
            "save_mode": str(save_mode),
            "edited_at_ms": int(time.time() * 1000),
            "parent_signature": str(source_entry.get("signature", "") or ""),
            "root_source_signature": str(
                existing.get("root_source_signature")
                or source_entry.get("signature", "")
                or ""
            ),
            "source_run_id": existing.get(
                "source_run_id", payload.get("run_id", source_entry.get("run_id"))
            ),
            "source_solution_id": existing.get(
                "source_solution_id",
                payload.get("solution_id", source_entry.get("solution_id")),
            ),
            "original_solver_penalty": existing.get(
                "original_solver_penalty",
                source_entry.get("soft_penalty_total"),
            ),
            "original_solver_status": existing.get(
                "original_solver_status",
                source_entry.get("status"),
            ),
            "original_solver_rule_report": deepcopy(
                existing.get("original_solver_rule_report")
                if isinstance(existing.get("original_solver_rule_report"), dict)
                else (
                    payload.get("rule_report")
                    if isinstance(payload.get("rule_report"), dict)
                    else {}
                )
            ),
            "change_notes": list(getattr(audit_delta, "change_notes", []) or []),
            "audit_snapshot": (
                audit_delta.current_report.to_dict()
                if hasattr(audit_delta, "current_report")
                else {}
            ),
        }
        if variant_index is not None:
            manual_edit["variant_index"] = int(variant_index)
        return manual_edit

    def _manual_variant_solution_id(self, variant_index: int) -> str:
        return f"V{int(variant_index)}"

    def _entry_export_stem(self, entry: Dict[str, Any], *, prefix: str) -> str:
        payload = self._entry_payload(entry)
        solution_id = entry.get("solution_id", payload.get("solution_id", ""))
        if self._is_manual_variant_entry(entry):
            return f"{prefix}_variant_{solution_id or 'manual'}"
        run_id = payload.get("run_id", entry.get("run_id", ""))
        return f"{prefix}_run{run_id}_id{solution_id}"

    def _build_manual_variant_entry(
        self,
        *,
        source_entry: Dict[str, Any],
        grid: List[List[str]],
        panel_names: List[str],
        materials: Dict[str, Any],
        audit_delta: Any,
    ) -> Dict[str, Any]:
        self._manual_variant_counter += 1
        variant_index = int(self._manual_variant_counter)
        payload = deepcopy(self._entry_payload(source_entry))
        payload["grid"] = [list(row) for row in grid]
        payload["panel_names"] = [str(name) for name in panel_names]
        payload["materials"] = dict(materials)
        payload["mode"] = "MANUAL_VARIANT"
        payload["solution_id"] = self._manual_variant_solution_id(variant_index)
        payload.pop("run_id", None)
        payload["rule_report"] = {}

        manual_edit = self._build_manual_edit_metadata(
            source_entry=source_entry,
            save_mode="variant",
            audit_delta=audit_delta,
            variant_index=variant_index,
        )
        payload["manual_edit"] = deepcopy(manual_edit)
        signature = signature_from_grid(grid)
        return {
            "entry_kind": "manual_variant",
            "solution_id": self._manual_variant_solution_id(variant_index),
            "timestamp_ms": int(time.time() * 1000),
            "mode": "MANUAL_VARIANT",
            "run_id": None,
            "seed": source_entry.get("seed", payload.get("seed")),
            "status": "MANUAL",
            "soft_penalty_total": None,
            "soft_breakdown": {},
            "hard_summary": 0,
            "signature": signature,
            "found_elapsed_ms": source_entry.get(
                "found_elapsed_ms", payload.get("found_elapsed_ms")
            ),
            "payload": payload,
            "manual_edit": manual_edit,
        }

    def _apply_manual_replace(
        self,
        *,
        source_entry: Dict[str, Any],
        grid: List[List[str]],
        panel_names: List[str],
        materials: Dict[str, Any],
        audit_delta: Any,
    ) -> Optional[str]:
        storage, index = self._locate_entry_storage(source_entry)
        if storage is None or index is None:
            return None
        payload = deepcopy(self._entry_payload(storage[index]))
        payload["grid"] = [list(row) for row in grid]
        payload["panel_names"] = [str(name) for name in panel_names]
        payload["materials"] = dict(materials)
        payload["rule_report"] = {}

        manual_edit = self._build_manual_edit_metadata(
            source_entry=storage[index],
            save_mode="replace",
            audit_delta=audit_delta,
            variant_index=self._manual_edit_payload(storage[index]).get("variant_index")
            if self._is_manual_variant_entry(storage[index])
            else None,
        )
        payload["manual_edit"] = deepcopy(manual_edit)
        updated_entry = dict(storage[index])
        updated_entry["payload"] = payload
        updated_entry["signature"] = signature_from_grid(grid)
        updated_entry["manual_edit"] = manual_edit
        updated_entry["timestamp_ms"] = int(time.time() * 1000)
        if self._is_manual_variant_entry(updated_entry):
            updated_entry["entry_kind"] = "manual_variant"
            updated_entry["status"] = "MANUAL"
            updated_entry["soft_penalty_total"] = None
            updated_entry["soft_breakdown"] = {}
        storage[index] = updated_entry
        return str(updated_entry.get("signature", "") or "")

    def _on_edit_solution(self) -> None:
        entry = self._selected_leaderboard_entry
        if entry is None:
            return
        try:
            grid, panel_names, materials = self._extract_entry_for_editor(entry)
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr("Edit Solution"),
                self.tr("Failed to prepare the solution editor: {error}").format(
                    error=exc
                ),
            )
            return

        label = self.tr("Solution {solution_id}").format(
            solution_id=entry.get("solution_id", "—")
        )
        dialog = SolutionEditDialog(
            grid=grid,
            panel_names=panel_names,
            materials=materials,
            entry_label=label,
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        result = dialog.edit_result()
        save_mode = str(result.get("save_mode") or "")
        edited_grid = result.get("grid")
        edited_panel_names = result.get("panel_names")
        edited_materials = result.get("materials")
        audit_delta = result.get("audit_delta")

        if save_mode not in {"replace", "variant"}:
            return
        if not isinstance(edited_grid, list) or not edited_grid:
            return
        if not isinstance(edited_panel_names, list) or not edited_panel_names:
            edited_panel_names = panel_names
        if not isinstance(edited_materials, dict):
            edited_materials = materials

        if save_mode == "replace":
            signature = self._apply_manual_replace(
                source_entry=entry,
                grid=edited_grid,
                panel_names=edited_panel_names,
                materials=edited_materials,
                audit_delta=audit_delta,
            )
            if not signature:
                QMessageBox.warning(
                    self,
                    self.tr("Edit Solution"),
                    self.tr("The selected solution could not be updated."),
                )
                return
            self._leaderboard_selected_signature = signature
            self._selected_signature_by_run[self._selected_run_id] = signature
            if self._is_manual_variant_entry(entry):
                self._selected_signature_by_run[_VARIANTS_SELECTOR_DATA] = signature
            else:
                source_run_id = self._entry_run_id(entry)
                if source_run_id is not None:
                    self._selected_signature_by_run[source_run_id] = signature
            self._refresh_current_view()
            return

        signature = signature_from_grid(edited_grid)
        existing = self._find_manual_variant_by_signature(signature)
        if existing is None:
            variant_entry = self._build_manual_variant_entry(
                source_entry=entry,
                grid=edited_grid,
                panel_names=edited_panel_names,
                materials=edited_materials,
                audit_delta=audit_delta,
            )
            self._manual_variants.insert(0, variant_entry)
            self._ensure_variants_selector_entry()
            signature = str(variant_entry.get("signature", "") or "")
        else:
            signature = str(existing.get("signature", "") or "")

        current_view = self._selected_run_id
        self._leaderboard_selected_signature = signature
        self._selected_signature_by_run[_VARIANTS_SELECTOR_DATA] = signature
        if current_view not in {_ALL_RUNS_SELECTOR_DATA, _VARIANTS_SELECTOR_DATA}:
            variants_index = self._variants_selector_index()
            if variants_index >= 0:
                self._run_selector_combo.setCurrentIndex(variants_index)
        else:
            self._selected_signature_by_run[current_view] = signature
            self._refresh_current_view()

    def _on_leaderboard_selection_changed(self) -> None:
        selected_rows = self._leaderboard_table.selectionModel().selectedRows()
        if not selected_rows:
            return
        row = int(selected_rows[0].row())
        if row < 0 or row >= len(self._leaderboard_entries):
            return
        self._apply_leaderboard_selection(self._leaderboard_entries[row], row=row)

    def _apply_leaderboard_selection(self, entry: Dict[str, Any], *, row: int) -> None:
        self._selected_leaderboard_entry = entry
        signature = str(entry.get("signature", ""))
        if signature:
            self._leaderboard_selected_signature = signature
            view_key = self._selected_run_id
            self._selected_signature_by_run[view_key] = signature
        self._render_streaming_solution(entry, rank=row + 1)
        self._export_json_button.setEnabled(True)
        self._export_png_button.setEnabled(True)
        self._export_excel_button.setEnabled(True)
        self._edit_solution_button.setEnabled(True)
        self._open_folder_button.setEnabled(True)
        self._set_detailed_export_available(True)
        self._update_abd_button_state()

    def _clear_leaderboard_selection(self) -> None:
        self._selected_leaderboard_entry = None
        self._leaderboard_selected_signature = None
        view_key = self._selected_run_id
        self._selected_signature_by_run.pop(view_key, None)
        self._export_json_button.setEnabled(False)
        self._export_png_button.setEnabled(False)
        self._export_excel_button.setEnabled(False)
        self._edit_solution_button.setEnabled(False)
        self._open_folder_button.setEnabled(False)
        self._set_detailed_export_available(False)
        self._update_abd_button_state()

    def _on_leaderboard_cell_double_clicked(self, row: int, _column: int) -> None:
        if row < 0 or row >= len(self._leaderboard_entries):
            return
        self._show_entry_report_dialog(
            entry=self._leaderboard_entries[row], rank=row + 1
        )

    def _show_entry_report_dialog(self, *, entry: Dict[str, Any], rank: int) -> None:
        dialog = QDialog(self)
        dialog.setObjectName("solutionReportDialog")
        polish_window_surface(dialog)
        dialog.setWindowTitle(
            self.tr("Solution Report - Rank {rank}").format(rank=rank)
        )
        dialog.resize(980, 720)

        layout = QVBoxLayout(dialog)
        report_text = QTextEdit(dialog)
        report_text.setObjectName("solutionReportText")
        report_text.setReadOnly(True)
        report_text.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        report_text.setPlainText(self._build_entry_report_text(entry=entry, rank=rank))
        layout.addWidget(report_text, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=dialog)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        dialog.exec()

    @staticmethod
    def _is_report_scalar(value: Any) -> bool:
        return isinstance(value, (str, int, float, bool)) or value is None

    @staticmethod
    def _humanize_report_key(key: Any) -> str:
        text = str(key or "").replace("_", " ").strip()
        if not text:
            return str(key)
        words = [w for w in text.split(" ") if w]
        return " ".join(word[:1].upper() + word[1:] for word in words)

    def _append_report_mapping_lines(
        self, lines: List[str], data: Dict[str, Any]
    ) -> bool:
        added = False
        for key in sorted(data.keys(), key=lambda item: str(item).lower()):
            value = data.get(key)
            label = self._humanize_report_key(key)
            if self._is_report_scalar(value):
                lines.append(f"  {label}: {value}")
                added = True
                continue
            if isinstance(value, list):
                scalar_values = [str(v) for v in value if self._is_report_scalar(v)]
                if scalar_values:
                    lines.append(f"  {label}: {', '.join(scalar_values)}")
                    added = True
                continue
            if isinstance(value, dict):
                nested_added = False
                for sub_key in sorted(value.keys(), key=lambda item: str(item).lower()):
                    sub_value = value.get(sub_key)
                    if not self._is_report_scalar(sub_value):
                        continue
                    sub_label = self._humanize_report_key(sub_key)
                    lines.append(f"  {label} - {sub_label}: {sub_value}")
                    added = True
                    nested_added = True
                if nested_added:
                    continue
        return added

    def _build_entry_report_text(self, *, entry: Dict[str, Any], rank: int) -> str:
        payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
        lines: List[str] = [self.tr("Solution Report"), "=" * 84, ""]

        run_id = payload.get("run_id", entry.get("run_id", "N/A"))
        solution_id = entry.get("solution_id", payload.get("solution_id", "N/A"))
        soft_penalty = entry.get("soft_penalty_total", "N/A")
        lines.append(self.tr("Summary:"))
        lines.append(f"  {self.tr('Rank: {rank}').format(rank=rank)}")
        lines.append(f"  {self.tr('Run ID: {run_id}').format(run_id=run_id)}")
        lines.append(
            f"  {self.tr('Solution ID: {solution_id}').format(solution_id=solution_id)}"
        )
        lines.append(
            f"  {self.tr('Soft penalty: {penalty}').format(penalty=soft_penalty)}"
        )

        raw_found = entry.get("found_elapsed_ms", payload.get("found_elapsed_ms"))
        if raw_found is not None:
            try:
                found_seconds = int(raw_found) / 1000.0
                lines.append(
                    f"  {self.tr('Found elapsed: {seconds:.3f}s').format(seconds=found_seconds)}"
                )
            except Exception:
                pass

        raw_timestamp = entry.get("timestamp_ms")
        if raw_timestamp is not None:
            try:
                found_at = datetime.fromtimestamp(int(raw_timestamp) / 1000.0)
                lines.append(
                    f"  {self.tr('Found at: {value}').format(value=found_at.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3])}"
                )
            except Exception:
                pass

        status = entry.get("status")
        if not status and isinstance(payload.get("summary"), dict):
            status = payload.get("summary", {}).get("status")
        if status:
            lines.append(f"  {self.tr('Status: {status}').format(status=status)}")

        signature = entry.get("signature")
        if signature:
            lines.append(
                f"  {self.tr('Signature: {signature}').format(signature=str(signature))}"
            )
        manual_summary = self._manual_entry_summary(entry)
        if manual_summary:
            lines.append(f"  {manual_summary}")
            manual_edit = self._manual_edit_payload(entry)
            change_notes = manual_edit.get("change_notes")
            if isinstance(change_notes, list):
                for note in change_notes[:5]:
                    lines.append(f"    - {note}")

        lines.append("")
        lines.append(self.tr("Soft Rule Penalties:"))
        penalties = self._extract_soft_rule_penalties(entry)
        non_zero_penalties = [
            (rule_name, penalty) for rule_name, penalty in penalties if penalty > 0
        ]
        shown_penalties = non_zero_penalties if non_zero_penalties else penalties
        if penalties:
            for rule_name, penalty in shown_penalties:
                lines.append(f"  {rule_name}: {penalty}")
        else:
            lines.append(self.tr("  none"))

        rule_report = payload.get("rule_report")
        lines.append("")
        lines.append(self.tr("Rule Penalties:"))
        added_rule_details = False
        if isinstance(rule_report, dict):
            for rule_name in sorted(
                rule_report.keys(), key=lambda name: str(name).lower()
            ):
                report = rule_report.get(rule_name)
                penalty_i = 0
                count_i = 0
                if isinstance(report, dict):
                    try:
                        penalty_i = int(report.get("penalty", 0) or 0)
                    except Exception:
                        penalty_i = 0
                    try:
                        count_i = int(report.get("count", 0) or 0)
                    except Exception:
                        count_i = 0
                elif self._is_report_scalar(report):
                    try:
                        penalty_i = int(report or 0)
                    except Exception:
                        penalty_i = 0

                if penalty_i <= 0 and count_i <= 0:
                    continue
                if penalty_i > 0 and count_i > 0:
                    lines.append(
                        "  "
                        + self.tr(
                            "{rule}: {penalty} points, {count} violations"
                        ).format(
                            rule=rule_name,
                            penalty=penalty_i,
                            count=count_i,
                        )
                    )
                elif penalty_i > 0:
                    lines.append(
                        "  "
                        + self.tr("{rule}: {penalty} points").format(
                            rule=rule_name,
                            penalty=penalty_i,
                        )
                    )
                else:
                    lines.append(
                        "  "
                        + self.tr("{rule}: {count} violations").format(
                            rule=rule_name,
                            count=count_i,
                        )
                    )
                added_rule_details = True
        if not added_rule_details:
            lines.append(self.tr("  none"))

        summary = payload.get("summary")
        metrics = payload.get("metrics")
        added_metrics = False
        if isinstance(summary, dict) or isinstance(metrics, dict):
            lines.append("")
            lines.append(self.tr("Metrics:"))
            if isinstance(summary, dict):
                added_metrics = (
                    self._append_report_mapping_lines(lines, summary) or added_metrics
                )
            if isinstance(metrics, dict):
                added_metrics = (
                    self._append_report_mapping_lines(lines, metrics) or added_metrics
                )
            if not added_metrics:
                lines.append(self.tr("  none"))

        grid = payload.get("grid")
        lines.append("")
        if (
            isinstance(grid, list)
            and grid
            and all(isinstance(row, list) for row in grid)
        ):
            grid_norm = [[str(cell) for cell in row] for row in grid]
            row_count = len(grid_norm)
            col_count = max((len(row) for row in grid_norm), default=0)
            lines.append(
                self.tr("Grid ({rows}x{cols}):").format(rows=row_count, cols=col_count)
            )
            for idx, row_values in enumerate(grid_norm):
                lines.append(f"  {idx + 1:03d}: {' | '.join(row_values)}")
        else:
            lines.append(self.tr("No grid payload available for this solution."))
        return "\n".join(lines)

    def _render_streaming_solution(self, entry: Dict[str, Any], *, rank: int) -> None:
        payload = entry.get("payload") or {}
        if not isinstance(payload, dict):
            payload = {}

        grid = payload.get("grid")
        if (
            isinstance(grid, list)
            and grid
            and all(isinstance(row, list) for row in grid)
        ):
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
                self._render_grid(
                    grid_norm,
                    headers=self._resolve_visual_panel_headers(
                        payload=payload, grid=grid_norm
                    ),
                )
        else:
            self._preview_stack.setCurrentWidget(self._preview_label)
            self._preview_label.setText(
                self.tr("No grid payload available for this solution.")
            )

        lines: List[str] = []
        lines.append(self.tr("Rank: {rank}").format(rank=rank))
        lines.append(
            self.tr("Solution ID: {solution_id}").format(
                solution_id=entry.get("solution_id", "N/A")
            )
        )
        lines.append(
            self.tr("Soft penalty: {penalty}").format(
                penalty=entry.get("soft_penalty_total", "N/A")
            )
        )

        status = entry.get("status")
        if not status and isinstance(payload.get("summary"), dict):
            status = payload.get("summary", {}).get("status")
        if status:
            lines.append(self.tr("Status: {status}").format(status=status))

        signature = entry.get("signature")
        if signature:
            lines.append(
                self.tr("Signature: {signature}…").format(signature=str(signature)[:16])
            )
        manual_summary = self._manual_entry_summary(entry)
        if manual_summary:
            lines.append(manual_summary)

        breakdown = entry.get("soft_breakdown")
        if isinstance(breakdown, dict) and breakdown:
            lines.append("")
            lines.append(self.tr("Rule Penalties:"))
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

        panel_names = self._resolve_visual_panel_headers(payload=payload, grid=grid)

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

    @staticmethod
    def _panel_ply_counts(grid: List[List[str]]) -> List[int]:
        if not grid or not isinstance(grid[0], list):
            return []
        width = len(grid[0])
        counts = [0] * width
        for row in grid:
            for idx in range(min(width, len(row))):
                cell_value = str(row[idx]).strip()
                if cell_value and cell_value.upper() != "DROP":
                    counts[idx] += 1
        return counts

    @staticmethod
    def _format_visual_panel_header(panel_name: str, ply_count: int) -> str:
        return f"{max(0, int(ply_count))} PLY\n({str(panel_name)})"

    @classmethod
    def _visual_panel_headers_from_names(
        cls, panel_names: List[str], grid: List[List[str]]
    ) -> List[str]:
        counts = cls._panel_ply_counts(grid)
        if len(panel_names) != len(counts):
            panel_names = [f"P{i + 1}" for i in range(len(counts))]
        return [
            cls._format_visual_panel_header(panel_names[idx], counts[idx])
            for idx in range(len(counts))
        ]

    @staticmethod
    def _resolve_payload_panel_names(payload: Dict[str, Any], width: int) -> List[str]:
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
        if len(panel_names) != int(width):
            panel_names = [f"P{i + 1}" for i in range(int(width))]
        return panel_names

    def _resolve_visual_panel_headers(
        self, *, payload: Dict[str, Any], grid: List[List[str]]
    ) -> List[str]:
        width = len(grid[0]) if grid and isinstance(grid[0], list) else 0
        panel_names = self._resolve_payload_panel_names(payload, width)
        return self._visual_panel_headers_from_names(panel_names, grid)

    @staticmethod
    def _normalize_export_grid(raw_grid: Any) -> List[List[str]]:
        if (
            not isinstance(raw_grid, list)
            or not raw_grid
            or not all(isinstance(row, list) for row in raw_grid)
        ):
            return []
        width = max((len(row) for row in raw_grid), default=0)
        if width <= 0:
            return []
        return [
            [str(row[col]) if col < len(row) else "" for col in range(width)]
            for row in raw_grid
        ]

    @staticmethod
    def _format_elapsed_seconds(raw_value: Any) -> str:
        if raw_value in (None, ""):
            return ""
        try:
            return f"{int(raw_value) / 1000.0:.3f}"
        except Exception:
            return str(raw_value)

    @staticmethod
    def _excel_grid_style_for_value(value: Any) -> str:
        normalized = str(value or "").strip().upper()
        if normalized == "0":
            return "grid_cell_0"
        if normalized == "90":
            return "grid_cell_90"
        if normalized == "+45":
            return "grid_cell_p45"
        if normalized == "-45":
            return "grid_cell_m45"
        if normalized == "DROP":
            return "grid_cell_drop"
        return "grid_cell"

    def _selected_entry_rank(self, entry: Dict[str, Any]) -> Optional[int]:
        signature = str(entry.get("signature", "") or "")
        for index, candidate in enumerate(self._leaderboard_entries, start=1):
            if candidate is entry:
                return index
            if signature and str(candidate.get("signature", "") or "") == signature:
                return index
        return None

    @staticmethod
    def _rule_rows_for_export(
        *,
        breakdown: Any,
        rule_report: Any,
    ) -> List[Tuple[str, int, Any]]:
        penalties: Dict[str, int] = {}
        counts: Dict[str, Any] = {}
        all_names: set[str] = set()

        if isinstance(breakdown, dict):
            for rule_name, penalty in breakdown.items():
                if not isinstance(rule_name, str):
                    continue
                all_names.add(rule_name)
                try:
                    penalties[rule_name] = int(penalty or 0)
                except Exception:
                    penalties[rule_name] = 0

        if isinstance(rule_report, dict):
            for rule_name, report in rule_report.items():
                if not isinstance(rule_name, str):
                    continue
                all_names.add(rule_name)
                penalty_value: Any = report
                count_value: Any = ""
                if isinstance(report, dict):
                    penalty_value = report.get("penalty", penalties.get(rule_name, 0))
                    count_value = report.get("count", "")
                try:
                    penalties[rule_name] = int(penalty_value or 0)
                except Exception:
                    penalties.setdefault(rule_name, 0)
                if count_value not in (None, ""):
                    try:
                        counts[rule_name] = int(count_value)
                    except Exception:
                        counts[rule_name] = str(count_value)

        return [
            (rule_name, penalties.get(rule_name, 0), counts.get(rule_name, ""))
            for rule_name in sorted(
                all_names, key=lambda name: (-penalties.get(name, 0), name.lower())
            )
        ]

    def _build_excel_grid_sheet(
        self,
        *,
        sheet_name: str,
        grid: List[List[str]],
        headers: List[str],
    ) -> WorksheetSpec:
        if not grid:
            rows = [
                [
                    WorkbookCell(self.tr("Row"), "bold_center"),
                ]
            ]
            return WorksheetSpec(
                name=sheet_name, rows=rows, freeze_top_row=True, column_widths=[8]
            )

        width = max((len(row) for row in grid), default=0)
        if len(headers) != width:
            headers = [f"P{i + 1}" for i in range(width)]

        rows: List[List[WorkbookCell]] = [
            [WorkbookCell(self.tr("Row"), "grid_header")]
            + [WorkbookCell(header, "grid_header") for header in headers]
        ]
        for row_index, row in enumerate(grid, start=1):
            normalized_row = [
                row[col] if col < len(row) else "" for col in range(width)
            ]
            rows.append(
                [WorkbookCell(row_index, "grid_index")]
                + [
                    WorkbookCell(value, self._excel_grid_style_for_value(value))
                    for value in normalized_row
                ]
            )

        header_height = 34 if any("\n" in header for header in headers) else 22
        return WorksheetSpec(
            name=sheet_name,
            rows=rows,
            freeze_top_row=True,
            column_widths=[8] + [14] * width,
            row_heights={1: header_height},
        )

    def _selected_entry_workbook_sheets(
        self, entry: Dict[str, Any]
    ) -> List[WorksheetSpec]:
        payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
        grid = self._normalize_export_grid(payload.get("grid"))
        headers = (
            self._resolve_visual_panel_headers(payload=payload, grid=grid)
            if grid
            else []
        )
        rank = self._selected_entry_rank(entry)
        status = entry.get("status")
        if not status and isinstance(payload.get("summary"), dict):
            status = payload.get("summary", {}).get("status")

        summary_rows: List[List[Any | WorkbookCell]] = [
            [
                WorkbookCell(self.tr("Field"), "bold"),
                WorkbookCell(self.tr("Value"), "bold"),
            ],
        ]
        if rank is not None:
            summary_rows.append([self.tr("Rank"), rank])
        summary_rows.extend(
            [
                [self.tr("Run ID"), payload.get("run_id", entry.get("run_id", ""))],
                [self.tr("Seed"), payload.get("seed", entry.get("seed", ""))],
                [self.tr("Mode"), payload.get("mode", entry.get("mode", ""))],
                [
                    self.tr("Solution ID"),
                    entry.get("solution_id", payload.get("solution_id", "")),
                ],
                [self.tr("Status"), status or ""],
                [self.tr("Soft penalty"), self._entry_penalty_display_text(entry)],
                [
                    self.tr("Found (s)"),
                    self._format_elapsed_seconds(
                        entry.get("found_elapsed_ms", payload.get("found_elapsed_ms"))
                    ),
                ],
                [self.tr("Signature"), entry.get("signature", "")],
                [self.tr("Rows"), len(grid)],
                [self.tr("Panels"), len(grid[0]) if grid else 0],
            ]
        )
        manual_edit = self._manual_edit_payload(entry)
        if manual_edit:
            summary_rows.extend(
                [
                    [
                        self.tr("Entry Type"),
                        self.tr("Manual Variant")
                        if self._is_manual_variant_entry(entry)
                        else self.tr("Edited Solver Solution"),
                    ],
                    [self.tr("Source Run"), manual_edit.get("source_run_id", "")],
                    [
                        self.tr("Source Solution"),
                        manual_edit.get("source_solution_id", ""),
                    ],
                    [
                        self.tr("Original Solver Penalty"),
                        manual_edit.get("original_solver_penalty", ""),
                    ],
                ]
            )

        sheets = [
            WorksheetSpec(
                name=self.tr("Summary"),
                rows=summary_rows,
                column_widths=[18, 28],
            )
        ]
        if grid:
            sheets.append(
                self._build_excel_grid_sheet(
                    sheet_name=self.tr("Grid"), grid=grid, headers=headers
                )
            )

        rule_rows = self._rule_rows_for_export(
            breakdown=entry.get("soft_breakdown"),
            rule_report=payload.get("rule_report"),
        )
        if rule_rows:
            rule_sheet_rows: List[List[Any | WorkbookCell]] = [
                [
                    WorkbookCell(self.tr("Rule"), "bold"),
                    WorkbookCell(self.tr("Penalty"), "bold"),
                    WorkbookCell(self.tr("Violations"), "bold"),
                ]
            ]
            for rule_name, penalty, count in rule_rows:
                rule_sheet_rows.append([rule_name, penalty, count])
            sheets.append(
                WorksheetSpec(
                    name=self.tr("Rule Penalties"),
                    rows=rule_sheet_rows,
                    freeze_top_row=True,
                    column_widths=[28, 12, 12],
                )
            )
        return sheets

    def _results_workbook_sheets(self) -> List[WorksheetSpec]:
        if self._results is None:
            raise ValueError(self.tr("No results available for Excel export."))

        raw_solutions = self._results.get("solutions")
        solutions = (
            [solution for solution in raw_solutions if isinstance(solution, dict)]
            if isinstance(raw_solutions, list)
            else []
        )

        result_rows: List[List[Any | WorkbookCell]] = [
            [
                WorkbookCell("#", "bold_center"),
                WorkbookCell(self.tr("Solution ID"), "bold"),
                WorkbookCell(self.tr("Status"), "bold"),
                WorkbookCell(self.tr("Objective"), "bold"),
                WorkbookCell(self.tr("Found (s)"), "bold"),
                WorkbookCell(self.tr("Rows"), "bold"),
                WorkbookCell(self.tr("Panels"), "bold"),
            ]
        ]

        sheets: List[WorksheetSpec] = []
        for index, solution in enumerate(solutions, start=1):
            grid = self._normalize_export_grid(solution.get("grid"))
            payload = dict(solution)
            headers = (
                self._resolve_visual_panel_headers(payload=payload, grid=grid)
                if grid
                else []
            )

            status = solution.get("status")
            if not status and isinstance(solution.get("summary"), dict):
                status = solution.get("summary", {}).get("status")

            objective = (
                solution.get("objective")
                if solution.get("objective") not in (None, "")
                else solution.get("soft_penalty_total")
            )
            if objective in (None, "") and isinstance(solution.get("summary"), dict):
                objective = solution.get("summary", {}).get("objective_value", "")

            result_rows.append(
                [
                    index,
                    solution.get("solution_id", ""),
                    status or "",
                    objective if objective not in (None, "") else "",
                    self._format_elapsed_seconds(solution.get("found_elapsed_ms")),
                    len(grid),
                    len(grid[0]) if grid else 0,
                ]
            )

            if grid:
                sheets.append(
                    self._build_excel_grid_sheet(
                        sheet_name=self.tr("Solution {index}").format(index=index),
                        grid=grid,
                        headers=headers,
                    )
                )

        workbook_sheets: List[WorksheetSpec] = [
            WorksheetSpec(
                name=self.tr("Results"),
                rows=result_rows,
                freeze_top_row=True,
                column_widths=[6, 12, 14, 14, 12, 10, 10],
            )
        ]
        warnings = self._results.get("warnings")
        if isinstance(warnings, list) and warnings:
            warning_rows: List[List[Any | WorkbookCell]] = [
                [
                    WorkbookCell(self.tr("Code"), "bold"),
                    WorkbookCell(self.tr("Message"), "bold_wrap"),
                ]
            ]
            for warning in warnings:
                if not isinstance(warning, dict):
                    continue
                warning_rows.append(
                    [warning.get("code", ""), warning.get("message", "")]
                )
            if len(warning_rows) > 1:
                workbook_sheets.append(
                    WorksheetSpec(
                        name=self.tr("Warnings"),
                        rows=warning_rows,
                        freeze_top_row=True,
                        column_widths=[14, 60],
                    )
                )
        workbook_sheets.extend(sheets)
        return workbook_sheets

    def _render_grid(
        self, grid: List[List[str]], *, headers: Optional[List[str]] = None
    ) -> None:
        rows = len(grid)
        cols = max((len(r) for r in grid), default=0)
        self._grid_table.clear()
        self._grid_table.setRowCount(rows)
        self._grid_table.setColumnCount(cols)
        if headers and len(headers) == cols:
            self._grid_table.setHorizontalHeaderLabels(
                [str(header) for header in headers]
            )
        else:
            self._grid_table.setHorizontalHeaderLabels(
                [f"P{i + 1}" for i in range(cols)]
            )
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
            self._update_abd_button_state()
            self.solution_selected.emit(index)

    def _update_preview(self) -> None:
        """Update the preview image."""
        if self._current_index < 0 or self._current_index >= len(self._image_files):
            if (
                self._streaming_preview_pixmap is not None
                and not self._streaming_preview_pixmap.isNull()
            ):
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
            new_width = max(1, int(pixmap.width() * self._zoom_factor))
            new_height = max(1, int(pixmap.height() * self._zoom_factor))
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
        lines.append(self.tr("Solution #{index}").format(index=self._current_index + 1))
        lines.append(
            self.tr("Status: {status}").format(status=sol.get("status", "N/A"))
        )
        lines.append(
            self.tr("Objective: {objective}").format(
                objective=sol.get("objective_value", "N/A")
            )
        )
        lines.append(
            self.tr("Time: {seconds:.2f}s").format(seconds=float(sol.get("time_s", 0)))
        )
        lines.append(self.tr("Seed: {seed}").format(seed=sol.get("seed", "N/A")))

        # Metrics
        metrics = sol.get("metrics", {})
        if metrics:
            lines.append("")
            lines.append(self.tr("Metrics:"))
            lines.append(
                self.tr("  Symmetric: {value}").format(
                    value=metrics.get("symmetric", "N/A")
                )
            )
            lines.append(
                self.tr("  Balanced: {value}").format(
                    value=metrics.get("balanced", "N/A")
                )
            )
            lines.append(
                self.tr("  Max Contiguity: {value}").format(
                    value=metrics.get("max_contiguity", "N/A")
                )
            )
            lines.append(
                self.tr("  Drop Monotonic: {value}").format(
                    value=metrics.get("drop_monotonic", "N/A")
                )
            )
            drop_quality = metrics.get("drop_quality", {})
            if drop_quality:
                raw = drop_quality.get("strategy_id_raw")
                norm = drop_quality.get("strategy_id", "N/A")
                if raw:
                    lines.append(
                        self.tr("  Drop Strategy: {raw} -> {norm}").format(
                            raw=raw, norm=norm
                        )
                    )
                else:
                    lines.append(self.tr("  Drop Strategy: {norm}").format(norm=norm))
                lines.append(
                    self.tr("  Drop Adjacent Pairs: {value}").format(
                        value=metrics.get("drop_adjacent_pairs", "N/A")
                    )
                )
                lines.append(
                    self.tr("  Drop Max Consecutive: {value}").format(
                        value=metrics.get("drop_max_consecutive", "N/A")
                    )
                )
                lines.append(
                    self.tr("  Drop Surface Count: {value}").format(
                        value=metrics.get("drop_surface_count", "N/A")
                    )
                )
                totals = drop_quality.get("totals", {})
                if totals:
                    norm_upper = str(norm).upper()
                    if norm_upper in {"SAWTOOTH", "SAWTOOTH_ANGLE"}:
                        lines.append(
                            self.tr("  Valleys: {value}").format(
                                value=totals.get("valley_count", "N/A")
                            )
                        )
                        lines.append(
                            self.tr("  Valley depth total: {value}").format(
                                value=totals.get("valley_depth_total", "N/A")
                            )
                        )
                    if norm_upper == "SAWTOOTH_ANGLE":
                        angle_totals = totals.get("angle_valleys", {}).get("totals", {})
                        if angle_totals:
                            lines.append(
                                self.tr("  Angle valleys: {value}").format(
                                    value=angle_totals.get("valley_count", "N/A")
                                )
                            )
                            lines.append(
                                self.tr("  Angle valley depth total: {value}").format(
                                    value=angle_totals.get("valley_depth_total", "N/A")
                                )
                            )
                    if norm_upper == "PLY_DROP_ALTERNATION":
                        cross_val = totals.get(
                            "alternation_conflicts",
                            totals.get("cross_boundary_same_angle", "N/A"),
                        )
                        lines.append(
                            self.tr("  Alternation conflicts: {value}").format(
                                value=cross_val
                            )
                        )
                    if norm_upper == "SAME_ANGLE_ORDER_BREAK":
                        order_val = totals.get("same_angle_order_conflicts", "N/A")
                        cross_val = totals.get(
                            "alternation_conflicts",
                            totals.get("cross_boundary_same_angle", "N/A"),
                        )
                        lines.append(
                            self.tr("  Same-angle order conflicts: {value}").format(
                                value=order_val
                            )
                        )
                        lines.append(
                            self.tr("  Alternation conflicts: {value}").format(
                                value=cross_val
                            )
                        )

        # Rule report
        rule_report = sol.get("rule_report", {})
        if rule_report:
            lines.append("")
            lines.append(self.tr("Rule Penalties:"))
            for rule_name, report in rule_report.items():
                penalty = report.get("penalty", 0)
                if penalty > 0:
                    lines.append(f"  {rule_name}: {penalty}")

        notes = sol.get("notes", {})
        if notes:
            lines.append("")
            lines.append(self.tr("Notes:"))
            for key, value in notes.items():
                lines.append(f"  {key}: {value}")

        warnings = self._results.get("warnings", [])
        if warnings:
            lines.append("")
            lines.append(self.tr("Warnings:"))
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
        self._export_excel_button.setEnabled(True)
        self._open_folder_button.setEnabled(True)
        self._set_detailed_export_available(False)
        self._update_abd_button_state()

    def _set_abd_available(self, available: bool, reason: str = "") -> None:
        self._abd_available = bool(available)
        self._abd_unavailable_reason = str(reason or "")
        thread = self._abd_thread
        if thread is not None and thread.isRunning():
            self._calculate_abd_button.setEnabled(False)
            self._calculate_abd_button.setToolTip(
                self.tr("ABD calculation in progress.")
            )
            return
        self._calculate_abd_button.setEnabled(self._abd_available)
        if self._abd_available:
            self._calculate_abd_button.setToolTip(
                self.tr("Compute ply-by-ply and panel ABD matrices.")
            )
        else:
            self._calculate_abd_button.setToolTip(
                self._abd_unavailable_reason or self.tr("ABD calculation unavailable.")
            )

    def _update_abd_button_state(self) -> None:
        try:
            self._current_abd_source()
        except Exception as exc:
            self._set_abd_available(False, str(exc))
            return
        self._set_abd_available(True, "")

    def _current_abd_source(self) -> Tuple[List[List[str]], List[str], Dict[str, Any]]:
        if self._selected_leaderboard_entry is not None:
            return self._extract_entry_for_abd(self._selected_leaderboard_entry)
        return self._extract_current_solution_for_abd()

    def _extract_entry_for_abd(
        self,
        entry: Dict[str, Any],
    ) -> Tuple[List[List[str]], List[str], Dict[str, Any]]:
        payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
        return self._normalize_abd_source(
            grid=payload.get("grid"),
            panel_names=payload.get("panel_names"),
            materials=self._extract_materials_for_payload(payload),
        )

    def _extract_current_solution_for_abd(
        self,
    ) -> Tuple[List[List[str]], List[str], Dict[str, Any]]:
        if self._results is None:
            raise ValueError(self.tr("Select a solution first."))
        solutions = self._results.get("solutions")
        if not isinstance(solutions, list) or not solutions:
            raise ValueError(
                self.tr("No solved result is available for ABD calculation.")
            )
        if self._current_index < 0 or self._current_index >= len(solutions):
            raise ValueError(self.tr("Select a solution first."))
        solution = solutions[self._current_index]
        if not isinstance(solution, dict):
            raise ValueError(self.tr("Selected solution payload is invalid."))
        materials = {}
        if isinstance(solution.get("materials"), dict):
            materials = dict(solution.get("materials") or {})
        elif isinstance(self._results.get("solver"), dict) and isinstance(
            self._results.get("solver", {}).get("materials"),
            dict,
        ):
            materials = dict(self._results.get("solver", {}).get("materials") or {})
        else:
            materials = self._extract_materials_for_payload({})
        return self._normalize_abd_source(
            grid=solution.get("grid"),
            panel_names=solution.get("panel_names"),
            materials=materials,
        )

    def _normalize_abd_source(
        self,
        *,
        grid: Any,
        panel_names: Any,
        materials: Dict[str, Any],
    ) -> Tuple[List[List[str]], List[str], Dict[str, Any]]:
        if (
            not isinstance(grid, list)
            or not grid
            or not all(isinstance(row, list) for row in grid)
        ):
            raise ValueError(self.tr("No grid data available for ABD calculation."))
        grid_norm = [[str(cell) for cell in row] for row in grid]
        width = len(grid_norm[0])
        if width <= 0 or any(len(row) != width for row in grid_norm):
            raise ValueError(self.tr("Selected solution grid has inconsistent width."))
        if isinstance(panel_names, list) and len(panel_names) == width:
            resolved_panel_names = [str(name) for name in panel_names]
        else:
            resolved_panel_names = [f"P{i + 1}" for i in range(width)]

        from sst.abd import validate_materials_config

        validation = validate_materials_config(
            materials,
            panel_names=resolved_panel_names,
            panel_ply_counts={
                resolved_panel_names[idx]: sum(
                    1 for row in grid_norm if row[idx] != "DROP"
                )
                for idx in range(width)
            },
        )
        if validation.errors:
            raise ValueError(validation.errors[0])
        return grid_norm, resolved_panel_names, dict(validation.normalized)

    def _extract_materials_for_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if isinstance(payload.get("materials"), dict):
            return dict(payload.get("materials") or {})
        request_path = payload.get("request_path")
        request = self._load_request_payload(request_path)
        if isinstance(request.get("materials"), dict):
            return dict(request.get("materials") or {})
        if isinstance(self._results, dict):
            solver = self._results.get("solver")
            if isinstance(solver, dict) and isinstance(solver.get("materials"), dict):
                return dict(solver.get("materials") or {})
        from sst.abd import default_materials_config

        return default_materials_config()

    def _load_request_payload(self, request_path: Any) -> Dict[str, Any]:
        candidates: List[Path] = []
        if isinstance(request_path, str) and request_path:
            candidates.append(Path(request_path))
        if self._artifacts_dir is not None:
            candidates.append(self._artifacts_dir / "request.json")
        for candidate in candidates:
            try:
                if candidate.exists():
                    raw = json.loads(candidate.read_text(encoding="utf-8"))
                    if isinstance(raw, dict):
                        return raw
            except Exception:
                continue
        return {}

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
                        100,
                        60,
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
            self._export_excel_button.setEnabled(self._results is not None)
            self._set_detailed_export_available(False)
            self._update_preview()
            self._update_details()
            self._update_abd_button_state()

    def _on_export_json(self) -> None:
        """Export results to JSON file."""
        if self._selected_leaderboard_entry is not None:
            entry = dict(self._selected_leaderboard_entry)
            payload = (
                entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
            )
            export_obj: Dict[str, Any] = {"solution": entry}
            request_path = payload.get("request_path")
            if isinstance(request_path, str) and request_path:
                try:
                    path = Path(request_path)
                    if path.exists():
                        export_obj["request"] = json.loads(
                            path.read_text(encoding="utf-8")
                        )
                except Exception:
                    pass
            default_name = f"{self._entry_export_stem(entry, prefix='solution')}.json"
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
                    json.dump(export_obj, f, indent=2, ensure_ascii=False)
                QMessageBox.information(
                    self,
                    self.tr("Export Successful"),
                    self.tr("Solution exported to {path}").format(path=file_path),
                )
            except Exception as e:
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr("Failed to export: {error}").format(error=e),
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
                    json.dump(self._results, f, indent=2, ensure_ascii=False)
                QMessageBox.information(
                    self,
                    self.tr("Export Successful"),
                    self.tr("Results exported to {path}").format(path=file_path),
                )
            except Exception as e:
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr("Failed to export: {error}").format(error=e),
                )

    def _on_export_excel(self) -> None:
        if self._selected_leaderboard_entry is not None:
            entry = self._selected_leaderboard_entry
            payload = (
                entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
            )
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                self.tr("Export Solution Workbook"),
                f"{self._entry_export_stem(entry, prefix='solution')}.xlsx",
                self.tr("Excel Files (*.xlsx)"),
            )
            if not file_path:
                return
            try:
                write_workbook(file_path, self._selected_entry_workbook_sheets(entry))
                QMessageBox.information(
                    self,
                    self.tr("Export Successful"),
                    self.tr("Excel exported to {path}").format(path=file_path),
                )
            except Exception as exc:
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr("Failed to export Excel: {error}").format(error=exc),
                )
            return

        if self._results is None:
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Export Results Workbook"),
            "results.xlsx",
            self.tr("Excel Files (*.xlsx)"),
        )
        if not file_path:
            return
        try:
            write_workbook(file_path, self._results_workbook_sheets())
            QMessageBox.information(
                self,
                self.tr("Export Successful"),
                self.tr("Excel exported to {path}").format(path=file_path),
            )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr("Export Failed"),
                self.tr("Failed to export Excel: {error}").format(error=exc),
            )

    def _selected_run_snapshot(self) -> Optional[RunSnapshot]:
        if not self._live_session_active or self._live_run_id is None:
            return None
        if self._selected_run_id == _ALL_RUNS_SELECTOR_DATA:
            return None
        if self._variants_view_selected(self._selected_run_id):
            return None
        run_id = (
            self._live_run_id
            if self._selected_run_id is None
            else self._selected_run_id
        )
        if run_id is None:
            return None
        try:
            return self._runs.get(int(run_id))
        except Exception:
            return None

    def _set_detailed_export_available(self, available: bool) -> None:
        self._detailed_export_available = bool(available)
        thread = self._detailed_pdf_thread
        if thread is not None and thread.isRunning():
            self._export_detailed_pdf_button.setEnabled(False)
            return
        self._export_detailed_pdf_button.setEnabled(self._detailed_export_available)

    def _resolve_report_language(self) -> str:
        configured = str(QSettings().value("ui/language", "system") or "system")
        locale_name = str(QLocale.system().name() or "")
        return build_locale_resolution(configured, system_locale=locale_name).language

    def _extract_entry_for_detailed_report(
        self, entry: Dict[str, Any]
    ) -> Tuple[List[List[str]], List[str], Dict[str, Any], Dict[str, Any], bool]:
        payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
        raw_grid = payload.get("grid")
        if (
            not isinstance(raw_grid, list)
            or not raw_grid
            or not all(isinstance(row, list) for row in raw_grid)
        ):
            raise ValueError("No grid data for selected solution.")
        grid = [[str(cell) for cell in row] for row in raw_grid]
        width = len(grid[0])
        if width <= 0:
            raise ValueError("Grid has zero width.")
        for row_idx, row in enumerate(grid):
            if len(row) != width:
                raise ValueError(f"Inconsistent grid width at row {row_idx + 1}.")

        panel_names: List[str] = []
        raw_panels = payload.get("panel_names")
        if isinstance(raw_panels, list) and len(raw_panels) == width:
            panel_names = [str(name) for name in raw_panels]
        if not panel_names:
            panel_names = [f"P{i + 1}" for i in range(width)]

        solver_rule_report: Dict[str, Any] = {}
        if not self._is_manually_edited_entry(entry):
            if isinstance(payload.get("rule_report"), dict):
                solver_rule_report = dict(payload.get("rule_report") or {})
            elif isinstance(entry.get("rule_report"), dict):
                solver_rule_report = dict(entry.get("rule_report") or {})

        materials = self._extract_materials_for_payload(payload)
        symmetry_line = bool(payload.get("symmetry_line", True))
        return grid, panel_names, solver_rule_report, materials, symmetry_line

    def _on_export_detailed_pdf(self) -> None:
        thread = self._detailed_pdf_thread
        if thread is not None and thread.isRunning():
            return
        entry = self._selected_leaderboard_entry
        if entry is None:
            QMessageBox.warning(
                self,
                self.tr("Export Failed"),
                self.tr("Select a leaderboard solution first."),
            )
            return

        try:
            grid, panel_names, solver_rule_report, materials, symmetry_line = (
                self._extract_entry_for_detailed_report(entry)
            )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr("Export Failed"),
                self.tr("Failed to prepare detailed report input: {error}").format(
                    error=exc
                ),
            )
            return

        payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
        default_name = f"{self._entry_export_stem(entry, prefix='detailed_report')}.pdf"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Export Detailed PDF"),
            default_name,
            self.tr("PDF Files (*.pdf)"),
        )
        if not file_path:
            return

        output_pdf = Path(file_path)
        artifacts_dir = output_pdf.parent / f"{output_pdf.stem}_assets"
        report_language = self._resolve_report_language()

        worker = _DetailedPdfExportWorker(
            grid=grid,
            panel_names=panel_names,
            solver_rule_report=solver_rule_report,
            materials=materials,
            output_pdf_path=str(output_pdf),
            artifacts_dir=str(artifacts_dir),
            symmetry_line=symmetry_line,
            report_language=report_language,
        )
        thread = QThread(self)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.completed.connect(self._on_detailed_pdf_export_completed)
        worker.failed.connect(self._on_detailed_pdf_export_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._on_detailed_pdf_worker_finished)

        self._detailed_pdf_worker = worker
        self._detailed_pdf_thread = thread
        self._export_detailed_pdf_button.setEnabled(False)
        thread.start()

    @Slot(str)
    def _on_detailed_pdf_export_completed(self, output_path: str) -> None:
        QMessageBox.information(
            self,
            self.tr("Export Successful"),
            self.tr("Detailed PDF exported to {path}").format(path=output_path),
        )

    @Slot(str)
    def _on_detailed_pdf_export_failed(self, error: str) -> None:
        message = str(error)
        lowered = message.lower()
        if "reportlab" in lowered:
            message = (
                "Missing dependency: reportlab. "
                "Install with 'python3 -m pip install reportlab pypdf'."
            )
        QMessageBox.warning(
            self,
            self.tr("Export Failed"),
            self.tr("Failed to export detailed PDF: {error}").format(error=message),
        )

    @Slot()
    def _on_detailed_pdf_worker_finished(self) -> None:
        self._detailed_pdf_worker = None
        self._detailed_pdf_thread = None
        self._set_detailed_export_available(
            self._selected_leaderboard_entry is not None
        )

    def _on_calculate_abd(self) -> None:
        thread = self._abd_thread
        if thread is not None and thread.isRunning():
            return
        try:
            grid, panel_names, materials = self._current_abd_source()
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr("ABD Calculation"),
                self.tr("Cannot prepare ABD input: {error}").format(error=exc),
            )
            self._update_abd_button_state()
            return

        worker = _AbdReportWorker(
            grid=grid,
            panel_names=panel_names,
            materials=materials,
        )
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.completed.connect(self._on_abd_completed)
        worker.failed.connect(self._on_abd_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._on_abd_worker_finished)
        self._abd_worker = worker
        self._abd_thread = thread
        self._set_abd_available(False, self.tr("ABD calculation in progress."))
        thread.start()

    @Slot(dict)
    def _on_abd_completed(self, report: Dict[str, Any]) -> None:
        dialog = AbdReportDialog(report=report, parent=self)
        dialog.finished.connect(lambda _result=0: self._on_abd_dialog_finished())
        self._abd_report_dialog = dialog
        dialog.exec()

    @Slot()
    def _on_abd_dialog_finished(self) -> None:
        self._abd_report_dialog = None

    @Slot(str)
    def _on_abd_failed(self, error: str) -> None:
        QMessageBox.warning(
            self,
            self.tr("ABD Calculation Failed"),
            self.tr("Failed to compute ABD report: {error}").format(error=error),
        )

    @Slot()
    def _on_abd_worker_finished(self) -> None:
        self._abd_worker = None
        self._abd_thread = None
        self._update_abd_button_state()

    def _render_entry_png(self, *, entry: Dict[str, Any], output_path: Path) -> None:
        payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
        grid = payload.get("grid")
        if (
            not isinstance(grid, list)
            or not grid
            or not all(isinstance(r, list) for r in grid)
        ):
            raise ValueError("No grid data for this solution.")
        grid_norm = [[str(cell) for cell in row] for row in grid]

        from sst.visualization.render_sst import render_sst

        panel_names = self._resolve_visual_panel_headers(
            payload=payload, grid=grid_norm
        )

        symmetry_line = bool(payload.get("symmetry_line", True))
        render_sst(
            panels=panel_names,
            grid=grid_norm,
            symmetry_line=symmetry_line,
            title="",
            output_path=str(output_path),
        )

    @staticmethod
    def _write_json_file(path: Path, payload: Dict[str, Any]) -> None:
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def _export_collection_entry(
        self,
        *,
        out_dir: Path,
        file_prefix: str,
        entry: Dict[str, Any],
        rank: int,
        collection_summary: Dict[str, Any],
    ) -> None:
        solution_id = entry.get("solution_id") or rank
        json_path = out_dir / f"{file_prefix}_{rank}_{solution_id}.json"
        png_path = out_dir / f"{file_prefix}_{rank}_{solution_id}.png"
        export_payload: Dict[str, Any] = {
            "rank": rank,
            "entry_kind": self._entry_kind(entry),
            "entry": entry,
        }
        export_payload.update(collection_summary)
        self._write_json_file(json_path, export_payload)
        try:
            self._render_entry_png(entry=entry, output_path=png_path)
        except Exception:
            pass

    def _manual_variants_export_summary(self) -> Dict[str, Any]:
        entries = self._manual_variant_entries()
        return {
            "collection_kind": "manual_variants",
            "selector": "variants",
            "live_run_id": int(self._live_run_id)
            if self._live_run_id is not None
            else None,
            "exported_at_ms": int(time.time() * 1000),
            "variant_count": len(entries),
            "topn": [
                {
                    "rank": idx + 1,
                    "solution_id": entry.get("solution_id"),
                    "soft_penalty_total": self._entry_penalty_display_text(entry),
                    "found_elapsed_ms": entry.get("found_elapsed_ms"),
                    "signature": entry.get("signature"),
                    "status": entry.get("status"),
                    "entry_kind": self._entry_kind(entry),
                    "source_run_id": self._manual_edit_payload(entry).get(
                        "source_run_id"
                    ),
                    "source_solution_id": self._manual_edit_payload(entry).get(
                        "source_solution_id"
                    ),
                }
                for idx, entry in enumerate(entries)
            ],
        }

    def _on_save_run(self) -> None:
        if self._variants_view_selected(self._selected_run_id):
            entries = self._manual_variant_entries()
            if not entries:
                return

            out_dir = QFileDialog.getExistingDirectory(
                self, self.tr("Save Run Export"), ""
            )
            if not out_dir:
                return
            out_path = Path(out_dir)
            out_path.mkdir(parents=True, exist_ok=True)

            summary = self._manual_variants_export_summary()
            self._write_json_file(out_path / "run_summary.json", summary)
            self._write_json_file(out_path / "variants_summary.json", summary)

            for idx, entry in enumerate(entries):
                self._export_collection_entry(
                    out_dir=out_path,
                    file_prefix="variant",
                    entry=entry,
                    rank=idx + 1,
                    collection_summary={
                        "collection_kind": "manual_variants",
                        "selector": "variants",
                    },
                )

            QMessageBox.information(
                self,
                self.tr("Export Successful"),
                self.tr("Run exported to {path}").format(path=out_path),
            )
            return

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
            "collection_kind": "solver_run",
            "topn": [
                {
                    "rank": idx + 1,
                    "solution_id": e.get("solution_id"),
                    "soft_penalty_total": self._entry_penalty_display_text(e),
                    "found_elapsed_ms": e.get("found_elapsed_ms"),
                    "signature": e.get("signature"),
                    "status": e.get("status"),
                    "entry_kind": self._entry_kind(e),
                }
                for idx, e in enumerate(entries)
            ],
        }
        self._write_json_file(out_path / "run_summary.json", run_summary)

        for idx, entry in enumerate(entries):
            self._export_collection_entry(
                out_dir=out_path,
                file_prefix="solution",
                entry=entry,
                rank=idx + 1,
                collection_summary={
                    "run_id": snapshot.run_id,
                    "seed": snapshot.seed,
                    "mode": snapshot.mode,
                    "next_count": snapshot.next_count,
                    "ban_count": snapshot.ban_count,
                    "effective_auto_next_time_sec": snapshot.effective_auto_next_time_sec,
                    "effective_auto_next_penalty": snapshot.effective_auto_next_penalty,
                    "bans_applied": snapshot.bans_applied,
                    "collection_kind": "solver_run",
                },
            )

        QMessageBox.information(
            self,
            self.tr("Export Successful"),
            self.tr("Run exported to {path}").format(path=out_path),
        )

    def _on_save_session(self) -> None:
        if not self._live_session_active or self._live_run_id is None:
            return

        out_dir = QFileDialog.getExistingDirectory(
            self, self.tr("Save Session Export"), ""
        )
        if not out_dir:
            return
        root = Path(out_dir) / "session_export"
        runs_root = root / "runs"
        runs_root.mkdir(parents=True, exist_ok=True)
        variants_root = root / "manual_variants"

        archived_run_ids: List[int] = []
        for idx in range(1, self._run_selector_combo.actual_count()):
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
            "manual_variants": {
                "count": len(self._manual_variants),
                "selector": "variants",
            },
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
                "collection_kind": "solver_run",
                "topn": [
                    {
                        "rank": idx + 1,
                        "solution_id": e.get("solution_id"),
                        "soft_penalty_total": self._entry_penalty_display_text(e),
                        "found_elapsed_ms": e.get("found_elapsed_ms"),
                        "signature": e.get("signature"),
                        "status": e.get("status"),
                        "entry_kind": self._entry_kind(e),
                    }
                    for idx, e in enumerate(entries)
                ],
            }
            self._write_json_file(run_dir / "run_summary.json", run_summary)

            for idx, entry in enumerate(entries):
                self._export_collection_entry(
                    out_dir=sol_dir,
                    file_prefix="solution",
                    entry=entry,
                    rank=idx + 1,
                    collection_summary={
                        "run_id": snap.run_id,
                        "seed": snap.seed,
                        "mode": snap.mode,
                        "next_count": snap.next_count,
                        "ban_count": snap.ban_count,
                        "effective_auto_next_time_sec": snap.effective_auto_next_time_sec,
                        "effective_auto_next_penalty": snap.effective_auto_next_penalty,
                        "bans_applied": snap.bans_applied,
                        "collection_kind": "solver_run",
                    },
                )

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

        if self._manual_variants:
            variants_root.mkdir(parents=True, exist_ok=True)
            variants_summary = self._manual_variants_export_summary()
            self._write_json_file(
                variants_root / "variants_summary.json", variants_summary
            )
            session_summary["manual_variants"]["items"] = list(
                variants_summary.get("topn", [])
            )
            for idx, entry in enumerate(self._manual_variant_entries()):
                self._export_collection_entry(
                    out_dir=variants_root,
                    file_prefix="variant",
                    entry=entry,
                    rank=idx + 1,
                    collection_summary={
                        "collection_kind": "manual_variants",
                        "selector": "variants",
                    },
                )

        self._write_json_file(root / "session_summary.json", session_summary)

        QMessageBox.information(
            self,
            self.tr("Export Successful"),
            self.tr("Session exported to {path}").format(path=root),
        )

    def _on_export_png(self) -> None:
        """Export current image to PNG file."""
        if self._selected_leaderboard_entry is not None:
            entry = self._selected_leaderboard_entry
            payload = (
                entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
            )
            grid = payload.get("grid")
            if (
                not isinstance(grid, list)
                or not grid
                or not all(isinstance(r, list) for r in grid)
            ):
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr("No grid data for this solution."),
                )
                return
            grid_norm = [[str(cell) for cell in row] for row in grid]

            file_path, _ = QFileDialog.getSaveFileName(
                self,
                self.tr("Export Image"),
                f"{self._entry_export_stem(entry, prefix='solution')}.png",
                self.tr("PNG Files (*.png)"),
            )
            if not file_path:
                return
            try:
                from sst.visualization.render_sst import render_sst

                panel_names = self._resolve_visual_panel_headers(
                    payload=payload, grid=grid_norm
                )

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
                    self.tr("Image exported to {path}").format(path=file_path),
                )
            except Exception as e:
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr("Failed to export: {error}").format(error=e),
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
                    self.tr("Image exported to {path}").format(path=file_path),
                )
            except Exception as e:
                QMessageBox.warning(
                    self,
                    self.tr("Export Failed"),
                    self.tr("Failed to export: {error}").format(error=e),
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

        if not open_path_in_file_manager(open_path):
            QMessageBox.warning(
                self,
                self.tr("Error"),
                self.tr("Failed to open folder: {error}").format(
                    error="open command failed"
                ),
            )

    def set_compact_mode(self, compact: bool) -> None:
        self._compact_mode = bool(compact)
        self.setProperty("compactMode", self._compact_mode)
        self._zoom_slider.setFixedWidth(80 if self._compact_mode else 100)
        self._update_sidebar_visibility()

    def set_viewport_class(self, viewport: ViewportClass) -> None:
        self._viewport_class = viewport
        if viewport == ViewportClass.SMALL:
            self._zoom_slider.setFixedWidth(70)
        elif viewport == ViewportClass.LARGE:
            self._zoom_slider.setFixedWidth(120)
        else:
            self._zoom_slider.setFixedWidth(100)
        self._update_sidebar_visibility()

    def retranslate_ui(self) -> None:
        self._leaderboard_group.setTitle("")
        self._topn_toggle_button.setText(self.tr("Top-N Live Leaderboard"))
        self._run_selector_label.setText(self.tr("Run:"))
        self._go_live_button.setText(self.tr("Go to Live"))
        self._ensure_variants_selector_entry()
        if self._run_selector_combo.actual_count() > 0:
            self._run_selector_combo.setItemText(0, self.tr("All (session)"))
        live_selector_index = self._live_selector_index()
        if live_selector_index >= 0:
            self._run_selector_combo.setItemText(
                live_selector_index, self.tr("Live (current run)")
            )
        for idx in range(1, self._run_selector_combo.actual_count()):
            if idx == live_selector_index:
                continue
            data = self._run_selector_combo.itemData(idx)
            try:
                run_id = int(data)
            except Exception:
                continue
            snap = self._runs.get(run_id)
            if snap is None:
                continue
            self._run_selector_combo.setItemText(
                idx,
                self.tr("Seed {seed} (Run {run_id})").format(
                    seed=int(snap.seed), run_id=run_id
                ),
            )

        self._leaderboard_table.setHorizontalHeaderLabels(
            [
                self.tr("Rank"),
                self.tr("Run"),
                self.tr("Penalty"),
                self.tr("Found (s)"),
                self.tr("Solution ID"),
                self.tr("Signature"),
            ]
        )
        self._preview_title_label.setText(self.tr("Preview"))
        self._zoom_label.setText(f"{int(self._zoom_factor * 100)}%")
        self._fit_button.setText(self.tr("Fit"))
        if (
            self._preview_stack.currentWidget() == self._preview_label
            and self._preview_label.pixmap() is None
        ):
            self._preview_label.setText(self.tr("No solution to display"))

        self._calculate_abd_button.setText(self.tr("Calculate ABD"))
        self._edit_solution_button.setText(self.tr("Edit Solution…"))
        self._export_json_button.setText(self.tr("Export JSON"))
        self._export_png_button.setText(self.tr("Export PNG"))
        self._export_excel_button.setText(self.tr("Export Excel"))
        self._export_detailed_pdf_button.setText(self.tr("Export Detailed PDF"))
        self._open_folder_button.setText(self.tr("Open Folder"))
        self._save_run_button.setText(self.tr("Save Run…"))
        self._save_session_button.setText(self.tr("Save Session…"))

        self._update_history_indicator()
        self._update_session_stats()
        self._update_abd_button_state()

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
        self._export_excel_button.setEnabled(False)
        self._edit_solution_button.setEnabled(False)
        self._open_folder_button.setEnabled(False)
        self._set_detailed_export_available(False)
        self._set_abd_available(False, self.tr("Select a solution first."))
        self._set_abd_available(False, self.tr("Select a solution first."))
