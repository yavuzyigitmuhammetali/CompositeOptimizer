"""
Basic Mode panel for panel configuration.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from sst.abd import clone_materials_config, default_materials_config, validate_materials_config
from sst.model.types import CountsSemantics
from sst.solve.validation import InputValidator
from sst.ui.adaptive import ViewportClass
from sst.ui.dialogs.material_setup_dialog import MaterialSetupDialog
from sst.ui.panels.paint_grid_dialog import PaintGridDialog
from sst.ui.panels.paint_lock_logic import PaintState, build_paint_state
from sst.validation.orientation_percentage import (
    evaluate_orientation_percentage_panels,
    format_orientation_percentage_message,
    normalize_orientation_pct_params,
)


class ConfigurePanelsDialog(QDialog):
    """Dialog for configuring panel specifications."""

    def __init__(self, panels: List[Dict[str, Any]], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._panels = [dict(p) for p in panels]  # Deep copy
        self._compact_mode = False
        self._warning_messages: List[str] = []
        self._setup_ui()
        self._load_panels()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        self.setWindowTitle(self.tr("Configure Panels"))
        self.setMinimumSize(600, 400)

        layout = QVBoxLayout(self)

        # Instructions
        self._instructions_label = QLabel(self.tr(
            "Configure the ply counts for each panel. The sum of all counts determines "
            "the panel thickness. Panels must be ordered from thickest to thinnest."
        ))
        self._instructions_label.setWordWrap(True)
        self._instructions_label.setProperty("variant", "muted")
        layout.addWidget(self._instructions_label)

        # Table
        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels([
            self.tr("Panel"),
            self.tr("0\u00b0"),
            self.tr("90\u00b0"),
            self.tr("+45\u00b0"),
            self.tr("-45\u00b0"),
            self.tr("Total"),
        ])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(0, 60)
        self._table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(5, 60)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self._table)

        # Validation summary
        self._validation_label = QLabel()
        self._validation_label.setWordWrap(True)
        self._validation_label.setProperty("variant", "muted")
        layout.addWidget(self._validation_label)

        # Collapsible warnings area (collapsed by default for compact UI).
        self._warnings_container = QWidget()
        warnings_layout = QVBoxLayout(self._warnings_container)
        warnings_layout.setContentsMargins(0, 0, 0, 0)
        warnings_layout.setSpacing(2)

        self._warnings_toggle = QToolButton()
        self._warnings_toggle.setCheckable(True)
        self._warnings_toggle.setChecked(False)
        self._warnings_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self._warnings_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._warnings_toggle.setAutoRaise(True)
        self._warnings_toggle.toggled.connect(self._on_warnings_toggled)
        warnings_layout.addWidget(self._warnings_toggle)

        self._warnings_label = QLabel()
        self._warnings_label.setWordWrap(True)
        self._warnings_label.setProperty("variant", "muted")
        warnings_body = QWidget()
        warnings_body_layout = QVBoxLayout(warnings_body)
        warnings_body_layout.setContentsMargins(0, 0, 0, 0)
        warnings_body_layout.setSpacing(0)
        warnings_body_layout.addWidget(self._warnings_label)

        self._warnings_scroll = QScrollArea()
        self._warnings_scroll.setWidgetResizable(True)
        self._warnings_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._warnings_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._warnings_scroll.setMinimumHeight(72)
        self._warnings_scroll.setMaximumHeight(150)
        self._warnings_scroll.setWidget(warnings_body)
        self._warnings_scroll.setVisible(False)
        warnings_layout.addWidget(self._warnings_scroll)

        self._warnings_container.setVisible(False)
        layout.addWidget(self._warnings_container)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_panels(self) -> None:
        """Load panels into the table."""
        self._table.setRowCount(len(self._panels))

        for row, panel in enumerate(self._panels):
            # Panel name (read-only)
            name_item = QTableWidgetItem(panel.get("name", f"P{row + 1}"))
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._table.setItem(row, 0, name_item)

            # Count columns
            for col, field in enumerate(["count0", "count90", "count45", "countm45"]):
                editor = self._create_count_editor(
                    row=row,
                    field=field,
                    value=int(panel.get(field, 0) or 0),
                )
                self._table.setCellWidget(row, col + 1, editor)

            # Total (read-only)
            total = self._calculate_total(panel)
            total_item = QTableWidgetItem(str(total))
            total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            total_item.setTextAlignment(int(Qt.AlignmentFlag.AlignCenter))
            self._table.setItem(row, 5, total_item)

        self._validate()

    def _calculate_total(self, panel: Dict[str, Any]) -> int:
        """Calculate total thickness for a panel."""
        return (
            panel.get("count0", 0) +
            panel.get("count90", 0) +
            panel.get("count45", 0) +
            panel.get("countm45", 0)
        )

    def _create_count_editor(self, *, row: int, field: str, value: int) -> QSpinBox:
        editor = QSpinBox()
        editor.setRange(0, 1_000_000_000)
        editor.setValue(max(0, int(value)))
        editor.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        editor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        editor.valueChanged.connect(
            lambda new_value, row=row, field=field: self._on_count_changed(
                row=row,
                field=field,
                value=int(new_value),
            )
        )
        return editor

    def _on_count_changed(self, *, row: int, field: str, value: int) -> None:
        self._panels[row][field] = max(0, int(value))
        total = self._calculate_total(self._panels[row])
        total_item = self._table.item(row, 5)
        if total_item is not None:
            total_item.setText(str(total))
        self._validate()

    def _validate(self) -> Dict[str, List[str]]:
        """Validate the panel configuration."""
        errors: List[str] = []
        warnings: List[str] = []

        # Check for empty panels
        for i, panel in enumerate(self._panels):
            total = self._calculate_total(panel)
            if total == 0:
                errors.append(self.tr("Panel {idx} has zero thickness").format(idx=i + 1))

        # Check panel order (thickest to thinnest)
        for i in range(len(self._panels) - 1):
            t_left = self._calculate_total(self._panels[i])
            t_right = self._calculate_total(self._panels[i + 1])
            if t_left < t_right:
                errors.append(
                    self.tr("Panel {left} ({t_left}) is thinner than panel {right} ({t_right})").format(
                        left=i + 1,
                        t_left=t_left,
                        right=i + 2,
                        t_right=t_right,
                    )
                )

        # Balance warnings
        for i, panel in enumerate(self._panels):
            if panel.get("count45", 0) != panel.get("countm45", 0):
                warnings.append(
                    self.tr(
                        "Panel {idx}: +45 and -45 counts are not balanced (+45={plus}, -45={minus})."
                    ).format(
                        idx=i + 1,
                        plus=panel.get("count45", 0),
                        minus=panel.get("countm45", 0),
                    )
                )

        # Orientation percentage warnings (Boeing default bounds)
        bounds, results = evaluate_orientation_percentage_panels(self._panels, None)
        for result in results:
            if result.ok:
                continue
            warnings.append(format_orientation_percentage_message(result, bounds))

        self._warning_messages = warnings
        self._update_warnings_disclosure()

        # Update compact validation summary
        if errors:
            lines = [self.tr("\u2717 Errors:")] + [f"- {msg}" for msg in errors]
            if warnings:
                lines.append(
                    self.tr("\u26a0 {count} warning(s) available (expand below).").format(
                        count=len(warnings)
                    )
                )
            self._validation_label.setText("\n".join(lines))
            self._validation_label.setProperty("validationState", "error")
        elif warnings:
            self._validation_label.setText(
                self.tr("\u26a0 {count} warning(s) available (expand below).").format(
                    count=len(warnings)
                )
            )
            self._validation_label.setProperty("validationState", "warning")
        else:
            self._validation_label.setText(self.tr("\u2713 Panel configuration is valid"))
            self._validation_label.setProperty("validationState", "ok")

        return {"errors": errors, "warnings": warnings}

    def _update_warnings_disclosure(self) -> None:
        has_warnings = bool(self._warning_messages)
        self._warnings_container.setVisible(has_warnings)
        if not has_warnings:
            self._warnings_toggle.blockSignals(True)
            self._warnings_toggle.setChecked(False)
            self._warnings_toggle.blockSignals(False)
            self._warnings_toggle.setArrowType(Qt.ArrowType.RightArrow)
            self._warnings_label.clear()
            self._warnings_scroll.setVisible(False)
            self._warnings_toggle.setText(self.tr("Warnings"))
            return

        count_text = self.tr("Warnings ({count})").format(count=len(self._warning_messages))
        self._warnings_toggle.setText(count_text)
        self._warnings_label.setText("\n".join(f"\u2022 {msg}" for msg in self._warning_messages))
        self._warnings_scroll.setVisible(self._warnings_toggle.isChecked())
        self._warnings_toggle.setArrowType(
            Qt.ArrowType.DownArrow if self._warnings_toggle.isChecked() else Qt.ArrowType.RightArrow
        )

    def _on_warnings_toggled(self, expanded: bool) -> None:
        self._warnings_scroll.setVisible(bool(expanded))
        self._warnings_toggle.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )

    def _on_accept(self) -> None:
        """Handle accept button."""
        results = self._validate()
        if results["errors"]:
            result = QMessageBox.warning(
                self,
                self.tr("Validation Warning"),
                self.tr("The panel configuration has issues:\n\n") + "\n".join(results["errors"]) +
                self.tr("\n\nDo you want to save anyway?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if result != QMessageBox.StandardButton.Yes:
                return

        self.accept()

    def get_panels(self) -> List[Dict[str, Any]]:
        """Get the configured panels."""
        return self._panels

    def set_compact_mode(self, compact: bool) -> None:
        self._compact_mode = bool(compact)
        self.setProperty("compactMode", self._compact_mode)
        self._table.verticalHeader().setDefaultSectionSize(22 if self._compact_mode else 28)
        if hasattr(self, "_warnings_scroll"):
            self._warnings_scroll.setMaximumHeight(120 if self._compact_mode else 150)

    def retranslate_ui(self) -> None:
        self.setWindowTitle(self.tr("Configure Panels"))
        self._instructions_label.setText(
            self.tr(
                "Configure the ply counts for each panel. The sum of all counts determines "
                "the panel thickness. Panels must be ordered from thickest to thinnest."
            )
        )
        self._table.setHorizontalHeaderLabels(
            [
                self.tr("Panel"),
                self.tr("0\u00b0"),
                self.tr("90\u00b0"),
                self.tr("+45\u00b0"),
                self.tr("-45\u00b0"),
                self.tr("Total"),
            ]
        )
        self._validate()


class BasicModePanel(QGroupBox):
    """Panel for Basic Mode configuration."""

    panels_changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._panels: List[Dict[str, Any]] = []
        self._rules_config: List[Dict[str, Any]] = []
        self._materials: Dict[str, Any] = default_materials_config()
        self._material_validation_errors: List[str] = []
        self._material_validation_warnings: List[str] = []
        self._paint_explicit_cells: List[Dict[str, Any]] = []
        self._paint_rows: int = 0
        self._paint_panel_count: int = 0
        self._paint_state = PaintState(
            explicit_cells=[],
            derived_grid=[],
            lock_map={},
            lock_payload=[],
            errors=[],
        )
        self._compact_mode = False
        self._viewport_class = ViewportClass.MEDIUM
        self._setup_ui()
        self._set_default_panels(8)

    def _setup_ui(self) -> None:
        """Set up the UI."""
        self.setTitle(self.tr("Basic Mode Inputs"))

        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        self._main_layout = layout

        # Panel count
        count_layout = QHBoxLayout()
        self._count_label = QLabel(self.tr("Number of Panels:"))
        count_layout.addWidget(self._count_label)

        self._panel_count_spin = QSpinBox()
        self._panel_count_spin.setRange(1, 20)
        self._panel_count_spin.setValue(8)
        self._panel_count_spin.valueChanged.connect(self._on_panel_count_changed)
        count_layout.addWidget(self._panel_count_spin)

        count_layout.addStretch()
        layout.addLayout(count_layout)

        # Configure button
        self._configure_button = QPushButton(self.tr("Configure Panels..."))
        self._configure_button.clicked.connect(self._on_configure_clicked)
        layout.addWidget(self._configure_button)

        self._paint_button = QPushButton(self.tr("Configure Paint Grid..."))
        self._paint_button.clicked.connect(self._on_configure_paint_clicked)
        layout.addWidget(self._paint_button)

        self._material_button = QPushButton(self.tr("Material Setup..."))
        self._material_button.clicked.connect(self._on_configure_materials_clicked)
        layout.addWidget(self._material_button)

        # Summary label
        self._summary_label = QLabel()
        self._summary_label.setWordWrap(True)
        self._summary_label.setProperty("variant", "muted")
        layout.addWidget(self._summary_label)

        self._paint_summary_label = QLabel()
        self._paint_summary_label.setWordWrap(True)
        self._paint_summary_label.setProperty("variant", "muted")
        layout.addWidget(self._paint_summary_label)

        self._materials_summary_label = QLabel()
        self._materials_summary_label.setWordWrap(True)
        self._materials_summary_label.setProperty("variant", "muted")
        layout.addWidget(self._materials_summary_label)

        # Validation indicators
        self._validation_frame = QGroupBox(self.tr("Validation"))
        self._validation_layout = QFormLayout(self._validation_frame)
        self._validation_layout.setContentsMargins(8, 8, 8, 8)

        self._order_indicator = QLabel()
        self._validation_layout.addRow(self.tr("Panel Order:"), self._order_indicator)

        self._symmetry_indicator = QLabel()
        self._validation_layout.addRow(self.tr("Symmetry Parity:"), self._symmetry_indicator)

        self._balance_indicator = QLabel()
        self._validation_layout.addRow(self.tr("Balance:"), self._balance_indicator)

        self._orientation_indicator = QLabel()
        self._orientation_indicator.setWordWrap(True)
        self._validation_layout.addRow(self.tr("Orientation %:"), self._orientation_indicator)

        self._paint_indicator = QLabel()
        self._paint_indicator.setWordWrap(True)
        self._validation_layout.addRow(self.tr("Paint Locks:"), self._paint_indicator)

        self._materials_indicator = QLabel()
        self._materials_indicator.setWordWrap(True)
        self._validation_layout.addRow(self.tr("Materials:"), self._materials_indicator)

        layout.addWidget(self._validation_frame)

        self._update_summary()
        self._update_validation()

    def _set_default_panels(self, count: int) -> None:
        """Set up default panels."""
        default_panels = [
            {"name": "P1", "count0": 16, "count90": 16, "count45": 8, "countm45": 8},
            {"name": "P2", "count0": 14, "count90": 14, "count45": 8, "countm45": 8},
            {"name": "P3", "count0": 12, "count90": 12, "count45": 8, "countm45": 8},
            {"name": "P4", "count0": 10, "count90": 10, "count45": 8, "countm45": 8},
            {"name": "P5", "count0": 8, "count90": 8, "count45": 8, "countm45": 8},
            {"name": "P6", "count0": 6, "count90": 6, "count45": 8, "countm45": 8},
            {"name": "P7", "count0": 4, "count90": 4, "count45": 8, "countm45": 8},
            {"name": "P8", "count0": 2, "count90": 2, "count45": 8, "countm45": 8},
        ]

        if count <= len(default_panels):
            self._panels = [dict(panel) for panel in default_panels[:count]]
        else:
            self._panels = [dict(panel) for panel in default_panels]
            for i in range(len(default_panels), count):
                prev_thickness = sum([
                    self._panels[i - 1].get("count0", 0),
                    self._panels[i - 1].get("count90", 0),
                    self._panels[i - 1].get("count45", 0),
                    self._panels[i - 1].get("countm45", 0),
                ])
                thickness = max(4, prev_thickness - 8)
                count90 = thickness // 2
                count0 = thickness // 6
                remaining = thickness - count90 - count0
                count45 = remaining // 2
                countm45 = remaining - count45
                self._panels.append({
                    "name": f"P{i + 1}",
                    "count0": count0,
                    "count90": count90,
                    "count45": count45,
                    "countm45": countm45,
                })

        self._sync_paint_geometry(show_message=False)
        self._update_summary()
        self._update_validation()
        self.panels_changed.emit()

    def _on_panel_count_changed(self, count: int) -> None:
        """Handle panel count change."""
        old_rows, old_panels = self._panel_dimensions()
        current_count = len(self._panels)

        if count > current_count:
            # Add panels
            for i in range(current_count, count):
                # Get thickness from previous panel if available
                if i > 0:
                    prev_thickness = sum([
                        self._panels[i - 1].get("count0", 0),
                        self._panels[i - 1].get("count90", 0),
                        self._panels[i - 1].get("count45", 0),
                        self._panels[i - 1].get("countm45", 0),
                    ])
                    # Slightly thinner than previous
                    new_thickness = max(4, prev_thickness - 8)
                else:
                    new_thickness = 40

                count90 = new_thickness // 2
                count0 = new_thickness // 6
                remaining = new_thickness - count90 - count0
                count45 = remaining // 2
                countm45 = remaining - count45

                self._panels.append({
                    "name": f"P{i + 1}",
                    "count0": count0,
                    "count90": count90,
                    "count45": count45,
                    "countm45": countm45,
                })
        elif count < current_count:
            # Remove panels
            self._panels = self._panels[:count]

        self._sync_paint_geometry(
            show_message=(self._paint_explicit_cells and (old_rows != self._panel_dimensions()[0] or old_panels != self._panel_dimensions()[1]))
        )
        self._update_summary()
        self._update_validation()
        self.panels_changed.emit()

    def _on_configure_clicked(self) -> None:
        """Handle configure button click."""
        old_rows, old_panels = self._panel_dimensions()
        dialog = ConfigurePanelsDialog(self._panels, self)
        dialog.set_compact_mode(self._compact_mode)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._panels = dialog.get_panels()
            self._panel_count_spin.blockSignals(True)
            self._panel_count_spin.setValue(len(self._panels))
            self._panel_count_spin.blockSignals(False)
            self._sync_paint_geometry(
                show_message=(
                    self._paint_explicit_cells
                    and (old_rows != self._panel_dimensions()[0] or old_panels != self._panel_dimensions()[1])
                )
            )
            self._update_summary()
            self._update_validation()
            self.panels_changed.emit()

    def _on_configure_paint_clicked(self) -> None:
        rows, panel_count = self._panel_dimensions()
        if rows <= 0 or panel_count <= 0:
            QMessageBox.warning(
                self,
                self.tr("Paint Grid"),
                self.tr("Configure valid panels before using the paint grid."),
            )
            return

        dialog = PaintGridDialog(
            rows=rows,
            panels=self._panels,
            rules_config=self._rules_config,
            explicit_cells=self._paint_explicit_cells,
            validate_candidate=self._validate_paint_candidate,
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        self._paint_explicit_cells = dialog.explicit_cells()
        self._recompute_paint_state(include_full=True)
        self._update_summary()
        self._update_validation()
        self.panels_changed.emit()

    def _on_configure_materials_clicked(self) -> None:
        dialog = MaterialSetupDialog(
            panels=self.get_panels(),
            materials=self.get_materials(),
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._materials = clone_materials_config(dialog.materials_config())
        self._update_summary()
        self._update_validation()
        self.panels_changed.emit()

    def _update_summary(self) -> None:
        """Update the summary display."""
        if not self._panels:
            self._summary_label.setText(self.tr("No panels configured"))
            self._paint_summary_label.setText(self.tr("No paint locks"))
            self._materials_summary_label.setText(self.tr("No material setup"))
            return

        lines = []
        for panel in self._panels:
            total = sum([
                panel.get("count0", 0),
                panel.get("count90", 0),
                panel.get("count45", 0),
                panel.get("countm45", 0),
            ])
            lines.append(
                self.tr(
                    "{name}: T={total} (0:{count0} 90:{count90} +45:{count45} -45:{countm45})"
                ).format(
                    name=panel["name"],
                    total=total,
                    count0=panel.get("count0", 0),
                    count90=panel.get("count90", 0),
                    count45=panel.get("count45", 0),
                    countm45=panel.get("countm45", 0),
                )
            )

        self._summary_label.setText("\n".join(lines))
        self._update_paint_summary()
        self._update_material_summary()

    def _panel_dimensions(self) -> tuple[int, int]:
        row_count = max((self._panel_thickness(panel) for panel in self._panels), default=0)
        panel_count = len(self._panels)
        return row_count, panel_count

    @staticmethod
    def _panel_thickness(panel: Dict[str, Any]) -> int:
        if "thickness" in panel:
            try:
                return max(0, int(panel.get("thickness", 0) or 0))
            except Exception:
                pass
        return max(
            0,
            int(panel.get("count0", 0) or 0)
            + int(panel.get("count90", 0) or 0)
            + int(panel.get("count45", 0) or 0)
            + int(panel.get("countm45", 0) or 0),
        )

    def _sync_paint_geometry(self, *, show_message: bool) -> None:
        rows, panel_count = self._panel_dimensions()
        geometry_changed = rows != self._paint_rows or panel_count != self._paint_panel_count
        self._paint_rows = rows
        self._paint_panel_count = panel_count
        if geometry_changed and self._paint_explicit_cells:
            self._paint_explicit_cells = []
            if show_message:
                QMessageBox.information(
                    self,
                    self.tr("Paint Grid Reset"),
                    self.tr(
                        "Panel count/thickness changed. Existing paint locks were cleared to keep dimensions valid."
                    ),
                )
        self._recompute_paint_state(include_full=True)

    def _recompute_paint_state(self, *, include_full: bool) -> PaintState:
        rows, panel_count = self._panel_dimensions()
        state = build_paint_state(
            self._paint_explicit_cells,
            rows=rows,
            panel_count=panel_count,
            panels=self._panels,
            rules_config=self._rules_config,
        )
        if include_full and not state.errors and self._panels:
            full_errors = self._full_validate_paint_state(state)
            if full_errors:
                state = PaintState(
                    explicit_cells=list(state.explicit_cells),
                    derived_grid=[list(row) for row in state.derived_grid],
                    lock_map=dict(state.lock_map),
                    lock_payload=list(state.lock_payload),
                    errors=list(full_errors),
                )
        self._paint_explicit_cells = list(state.explicit_cells)
        self._paint_state = state
        self._update_paint_summary()
        return state

    def _validate_paint_candidate(
        self,
        _candidate: List[Dict[str, Any]],
        state: PaintState,
    ) -> List[str]:
        if state.errors:
            return list(state.errors)
        return self._full_validate_paint_state(state)

    def _full_validate_paint_state(self, state: PaintState) -> List[str]:
        if not self._panels:
            return []
        if not state.lock_map:
            return []
        from sst.api.basic_mode_service import _panel_targets, _parse_rules

        parse_errors: List[Any] = []
        parse_warnings: List[Any] = []
        rules = _parse_rules(
            self._rules_config,
            parse_errors,
            parse_warnings,
            r_full=max((self._panel_thickness(panel) for panel in self._panels), default=0),
        )
        if parse_errors:
            return [str(getattr(issue, "message", issue)) for issue in parse_errors]

        T = [self._panel_thickness(panel) for panel in self._panels]
        targets = _panel_targets(self._panels)
        extra_errors = InputValidator.validate_feasibility(
            T=T,
            locks=dict(state.lock_map),
            targets=targets,
            rules=rules,
            counts_semantics=CountsSemantics.EXACT,
        )
        return [str(msg) for msg in extra_errors]

    def _update_paint_summary(self) -> None:
        if not hasattr(self, "_paint_summary_label"):
            return
        lock_count = len(self._paint_state.lock_payload)
        explicit_count = len(self._paint_state.explicit_cells)
        if self._paint_state.errors:
            self._paint_summary_label.setText(
                self.tr("Paint locks: {lock_count} (explicit {explicit_count}) - Invalid: {message}").format(
                    lock_count=lock_count,
                    explicit_count=explicit_count,
                    message=self._paint_state.errors[0],
                )
            )
            self._paint_summary_label.setProperty("validationState", "error")
            return
        self._paint_summary_label.setText(
            self.tr("Paint locks: {lock_count} (explicit {explicit_count})").format(
                lock_count=lock_count,
                explicit_count=explicit_count,
            )
        )
        self._paint_summary_label.setProperty("validationState", "ok")

    def _update_material_summary(self) -> None:
        if not hasattr(self, "_materials_summary_label"):
            return
        materials = self.get_materials()
        cards = materials.get("cards") if isinstance(materials.get("cards"), list) else []
        panel_overrides = (
            materials.get("panel_overrides")
            if isinstance(materials.get("panel_overrides"), list)
            else []
        )
        ply_overrides = (
            materials.get("ply_overrides")
            if isinstance(materials.get("ply_overrides"), list)
            else []
        )
        self._materials_summary_label.setText(
            self.tr(
                "Materials: {card_count} card(s), global={global_card}, panel overrides={panel_count}, ply overrides={ply_count}"
            ).format(
                card_count=len(cards),
                global_card=str(materials.get("global_card_id") or ""),
                panel_count=len(panel_overrides),
                ply_count=len(ply_overrides),
            )
        )

    def _update_validation(self) -> None:
        """Update validation indicators."""
        self._recompute_paint_state(include_full=True)

        # Panel order check
        order_ok = True
        for i in range(len(self._panels) - 1):
            t_left = sum([
                self._panels[i].get("count0", 0),
                self._panels[i].get("count90", 0),
                self._panels[i].get("count45", 0),
                self._panels[i].get("countm45", 0),
            ])
            t_right = sum([
                self._panels[i + 1].get("count0", 0),
                self._panels[i + 1].get("count90", 0),
                self._panels[i + 1].get("count45", 0),
                self._panels[i + 1].get("countm45", 0),
            ])
            if t_left < t_right:
                order_ok = False
                break

        self._set_indicator(self._order_indicator, order_ok)

        # Symmetry parity check
        symmetry_ok = True
        if self._panels:
            max_thickness = max(
                sum([p.get("count0", 0), p.get("count90", 0), p.get("count45", 0), p.get("countm45", 0)])
                for p in self._panels
            )
            for panel in self._panels:
                t = sum([
                    panel.get("count0", 0),
                    panel.get("count90", 0),
                    panel.get("count45", 0),
                    panel.get("countm45", 0),
                ])
                if max_thickness % 2 == 0:
                    # Even max: all must be even
                    if t % 2 != 0:
                        symmetry_ok = False
                        break
                    if (panel.get("count45", 0) % 2 != 0 or
                            panel.get("countm45", 0) % 2 != 0):
                        symmetry_ok = False
                        break
                else:
                    # Odd max: +45/-45 must be even
                    if (panel.get("count45", 0) % 2 != 0 or
                            panel.get("countm45", 0) % 2 != 0):
                        symmetry_ok = False
                        break

        self._set_indicator(self._symmetry_indicator, symmetry_ok)

        # Balance check
        balance_ok = all(
            panel.get("count45", 0) == panel.get("countm45", 0) for panel in self._panels
        )
        if balance_ok:
            self._set_indicator_status(self._balance_indicator, "OK")
        else:
            self._set_indicator_status(
                self._balance_indicator,
                "WARN",
                self.tr("Counts mismatch"),
            )
        self._update_orientation_validation()
        if self._paint_state.errors:
            self._set_indicator_status(
                self._paint_indicator,
                "ERROR",
                self._paint_state.errors[0],
            )
        elif self._paint_state.lock_payload:
            self._set_indicator_status(
                self._paint_indicator,
                "OK",
                self.tr("Active ({count} locks)").format(
                    count=len(self._paint_state.lock_payload)
                ),
            )
        else:
            self._set_indicator_status(
                self._paint_indicator,
                "OK",
                self.tr("No locks"),
            )
        self._update_material_validation()

    def _set_indicator(self, label: QLabel, ok: bool) -> None:
        """Set an indicator label."""
        if ok:
            label.setText("\u2713 OK")
            label.setProperty("validationState", "ok")
        else:
            label.setText("\u2717 Error")
            label.setProperty("validationState", "error")

    def _set_indicator_status(self, label: QLabel, status: str, message: Optional[str] = None) -> None:
        """Set an indicator label with status."""
        if status == "OK":
            label.setText("\u2713 OK")
            label.setProperty("validationState", "ok")
        elif status == "WARN":
            text = f"\u26a0 {message}" if message else self.tr("\u26a0 Warning")
            label.setText(text)
            label.setProperty("validationState", "warning")
        elif status == "ERROR":
            text = f"\u2717 {message}" if message else self.tr("\u2717 Error")
            label.setText(text)
            label.setProperty("validationState", "error")
        else:
            label.setText(self.tr("N/A"))
            label.setProperty("validationState", "neutral")

    def _update_orientation_validation(self) -> None:
        bounds, results = evaluate_orientation_percentage_panels(self._panels, None)
        violations = [result for result in results if not result.ok]
        if not violations:
            self._set_indicator_status(self._orientation_indicator, "OK")
            return

        message = format_orientation_percentage_message(violations[0], bounds)
        if len(violations) > 1:
            extra = ", ".join(
                f"P{res.panel_index + 1}" for res in violations[1:4]
            )
            suffix = self.tr("\nAdditional panels: {panels}").format(panels=extra)
            if len(violations) > 4:
                suffix += ", ..."
            message += suffix
        self._set_indicator_status(self._orientation_indicator, "WARN", message)

    def _update_material_validation(self) -> None:
        panel_names = [str(panel.get("name") or "") for panel in self._panels]
        panel_ply_counts = {
            str(panel.get("name") or ""): self._panel_thickness(panel)
            for panel in self._panels
            if isinstance(panel, dict)
        }
        validation = validate_materials_config(
            self._materials,
            panel_names=panel_names,
            panel_ply_counts=panel_ply_counts,
        )
        self._material_validation_errors = list(validation.errors)
        self._material_validation_warnings = list(validation.warnings)
        if validation.errors:
            self._set_indicator_status(
                self._materials_indicator,
                "ERROR",
                validation.errors[0],
            )
            return
        if validation.warnings:
            self._set_indicator_status(
                self._materials_indicator,
                "WARN",
                validation.warnings[0],
            )
            return
        self._set_indicator_status(self._materials_indicator, "OK")

    def get_panels(self) -> List[Dict[str, Any]]:
        """Get the panel configurations."""
        return [dict(panel) for panel in self._panels]

    def set_panels(self, panels: List[Dict[str, Any]], *, emit_changed: bool = True) -> bool:
        """Set panel configurations from an external profile payload."""
        if not isinstance(panels, list):
            return False

        sanitized: List[Dict[str, Any]] = []
        max_count = int(self._panel_count_spin.maximum())
        for idx, panel in enumerate(panels[:max_count]):
            if not isinstance(panel, dict):
                continue
            entry: Dict[str, Any] = {
                "name": str(panel.get("name") or f"P{idx + 1}"),
            }
            for field in ("count0", "count90", "count45", "countm45"):
                try:
                    value = int(panel.get(field, 0) or 0)
                except Exception:
                    value = 0
                entry[field] = max(0, value)
            entry["thickness"] = (
                entry["count0"] + entry["count90"] + entry["count45"] + entry["countm45"]
            )
            sanitized.append(entry)

        if not sanitized:
            return False

        self.blockSignals(True)
        self._panel_count_spin.blockSignals(True)
        try:
            self._panels = sanitized
            self._panel_count_spin.setValue(len(self._panels))
            self._sync_paint_geometry(show_message=False)
            self._update_summary()
            self._update_validation()
        finally:
            self._panel_count_spin.blockSignals(False)
            self.blockSignals(False)

        if emit_changed:
            self.panels_changed.emit()
        return True

    def set_rules_config(self, rules: Optional[List[Dict[str, Any]]]) -> None:
        """Update rules configuration for validation display."""
        self._rules_config = list(rules or [])
        self._update_validation()

    def get_materials(self) -> Dict[str, Any]:
        return clone_materials_config(self._materials)

    def set_materials(
        self,
        materials: Optional[Dict[str, Any]],
        *,
        emit_changed: bool = True,
    ) -> bool:
        self._materials = clone_materials_config(materials)
        self._update_summary()
        self._update_validation()
        if emit_changed:
            self.panels_changed.emit()
        return True

    def material_validation(self) -> Dict[str, List[str]]:
        self._update_material_validation()
        return {
            "errors": list(self._material_validation_errors),
            "warnings": list(self._material_validation_warnings),
        }

    def get_explicit_paint_cells(self) -> List[Dict[str, Any]]:
        return [dict(entry) for entry in self._paint_explicit_cells]

    def set_explicit_paint_cells(
        self,
        explicit_cells: List[Dict[str, Any]],
        *,
        emit_changed: bool = True,
    ) -> bool:
        state = build_paint_state(
            explicit_cells,
            rows=self._panel_dimensions()[0],
            panel_count=self._panel_dimensions()[1],
            panels=self._panels,
            rules_config=self._rules_config,
        )
        errors = list(state.errors)
        if not errors:
            errors.extend(self._full_validate_paint_state(state))
        if errors:
            return False

        self._paint_explicit_cells = list(state.explicit_cells)
        self._paint_state = PaintState(
            explicit_cells=list(state.explicit_cells),
            derived_grid=[list(row) for row in state.derived_grid],
            lock_map=dict(state.lock_map),
            lock_payload=list(state.lock_payload),
            errors=[],
        )
        self._update_paint_summary()
        self._update_validation()
        if emit_changed:
            self.panels_changed.emit()
        return True

    def get_derived_locks(self) -> List[Dict[str, Any]]:
        self._recompute_paint_state(include_full=True)
        return [dict(entry) for entry in self._paint_state.lock_payload]

    def validate(self) -> Dict[str, Any]:
        """Validate the panel configuration."""
        errors = []
        self._recompute_paint_state(include_full=True)

        if not self._panels:
            errors.append(self.tr("No panels configured"))

        # Check for zero thickness
        for i, panel in enumerate(self._panels):
            total = sum([
                panel.get("count0", 0),
                panel.get("count90", 0),
                panel.get("count45", 0),
                panel.get("countm45", 0),
            ])
            if total == 0:
                errors.append(
                    self.tr("Panel {index} has zero thickness").format(index=i + 1)
                )

        # Check panel order
        for i in range(len(self._panels) - 1):
            t_left = sum([
                self._panels[i].get("count0", 0),
                self._panels[i].get("count90", 0),
                self._panels[i].get("count45", 0),
                self._panels[i].get("countm45", 0),
            ])
            t_right = sum([
                self._panels[i + 1].get("count0", 0),
                self._panels[i + 1].get("count90", 0),
                self._panels[i + 1].get("count45", 0),
                self._panels[i + 1].get("countm45", 0),
            ])
            if t_left < t_right:
                errors.append(
                    self.tr(
                        "Panel order invalid: P{left} (T={left_t}) is thinner than P{right} (T={right_t})"
                    ).format(left=i + 1, left_t=t_left, right=i + 2, right_t=t_right)
                )

        if self._paint_state.errors:
            errors.extend(list(self._paint_state.errors))

        return {"valid": len(errors) == 0, "errors": errors}

    def set_compact_mode(self, compact: bool) -> None:
        self._compact_mode = bool(compact)
        self.setProperty("compactMode", self._compact_mode)
        self._main_layout.setSpacing(6 if self._compact_mode else 8)
        self._summary_label.setVisible(True)
        self._summary_label.setMaximumHeight(120 if self._compact_mode else 220)

    def set_viewport_class(self, viewport: ViewportClass) -> None:
        self._viewport_class = viewport

    def retranslate_ui(self) -> None:
        self.setTitle(self.tr("Basic Mode Inputs"))
        self._count_label.setText(self.tr("Number of Panels:"))
        self._configure_button.setText(self.tr("Configure Panels..."))
        self._paint_button.setText(self.tr("Configure Paint Grid..."))
        self._material_button.setText(self.tr("Material Setup..."))
        self._validation_frame.setTitle(self.tr("Validation"))

        order_label = self._validation_layout.labelForField(self._order_indicator)
        if isinstance(order_label, QLabel):
            order_label.setText(self.tr("Panel Order:"))

        symmetry_label = self._validation_layout.labelForField(self._symmetry_indicator)
        if isinstance(symmetry_label, QLabel):
            symmetry_label.setText(self.tr("Symmetry Parity:"))

        balance_label = self._validation_layout.labelForField(self._balance_indicator)
        if isinstance(balance_label, QLabel):
            balance_label.setText(self.tr("Balance:"))

        orientation_label = self._validation_layout.labelForField(self._orientation_indicator)
        if isinstance(orientation_label, QLabel):
            orientation_label.setText(self.tr("Orientation %:"))

        paint_label = self._validation_layout.labelForField(self._paint_indicator)
        if isinstance(paint_label, QLabel):
            paint_label.setText(self.tr("Paint Locks:"))

        materials_label = self._validation_layout.labelForField(self._materials_indicator)
        if isinstance(materials_label, QLabel):
            materials_label.setText(self.tr("Materials:"))

        self._update_summary()
        self._update_validation()
