"""
Results panel with preview, thumbnails, and export functionality.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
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
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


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
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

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

        self._preview_label = QLabel()
        self._preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_label.setText(self.tr("No solution to display"))
        self._preview_label.setStyleSheet("color: #666;")
        self._preview_scroll.setWidget(self._preview_label)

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
            self._preview_label.setText(self.tr("No solution to display"))
            self._preview_label.setPixmap(QPixmap())
            return

        image_path = self._image_files[self._current_index]
        if not image_path.exists():
            self._preview_label.setText(self.tr("Image not found"))
            return

        pixmap = QPixmap(str(image_path))
        if pixmap.isNull():
            self._preview_label.setText(self.tr("Failed to load image"))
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
                lines.append(f"  Drop Midplane Violations: {metrics.get('drop_midplane_violations', 'N/A')}")
                totals = drop_quality.get("totals", {})
                if totals:
                    lines.append(f"  Drop Bin Deviation: {totals.get('bin_deviation_sum', 'N/A')}")
                    lines.append(f"  Drop Cumulative Deviation: {totals.get('cumulative_deviation_sum', 'N/A')}")
                lines.append(f"  Drop Overlap: {metrics.get('drop_cross_boundary_overlap', 'N/A')}")

        # Rule report
        rule_report = sol.get("rule_report", {})
        if rule_report:
            lines.append("")
            lines.append("Rule Penalties:")
            for rule_name, report in rule_report.items():
                penalty = report.get("penalty", 0)
                if rule_name == "DropOffStrategy":
                    lines.append(f"  {rule_name}: {penalty}")
                    base_raw = report.get("base_weight_raw")
                    base_eff = report.get("base_weight_effective")
                    if base_raw is not None and base_eff is not None:
                        lines.append(f"    base_weight: {base_raw} -> {base_eff}")
                    components_active = report.get("components_active", [])
                    if components_active:
                        lines.append(
                            f"    components_active: {', '.join(components_active)}"
                        )
                    raw = report.get("strategy_id_raw")
                    norm = report.get("strategy_id", None)
                    if raw is not None and norm is not None:
                        lines.append(f"    strategy: {raw} -> {norm}")
                    components = report.get("components", {})
                    for comp_name, comp_report in components.items():
                        comp_penalty = comp_report.get("penalty", 0)
                        comp_weight = comp_report.get("effective_weight", 0)
                        terms = comp_report.get("terms", 0)
                        lines.append(
                            f"    {comp_name}: {comp_penalty} (w={comp_weight}, terms={terms})"
                        )
                elif penalty > 0:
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

    def _on_export_png(self) -> None:
        """Export current image to PNG file."""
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
        if self._artifacts_dir is None or not self._artifacts_dir.exists():
            return

        try:
            if sys.platform == "darwin":
                subprocess.run(["open", str(self._artifacts_dir)])
            elif sys.platform == "win32":
                os.startfile(str(self._artifacts_dir))
            else:
                subprocess.run(["xdg-open", str(self._artifacts_dir)])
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
        self._details_text.setText("")
        self._export_json_button.setEnabled(False)
        self._export_png_button.setEnabled(False)
        self._open_folder_button.setEnabled(False)
