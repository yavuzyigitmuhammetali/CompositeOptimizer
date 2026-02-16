"""
Basic Mode panel for panel configuration.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from sst.ui.adaptive import ViewportClass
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
        self._table.cellChanged.connect(self._on_cell_changed)
        layout.addWidget(self._table)

        # Validation summary
        self._validation_label = QLabel()
        self._validation_label.setWordWrap(True)
        self._validation_label.setProperty("variant", "muted")
        layout.addWidget(self._validation_label)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_panels(self) -> None:
        """Load panels into the table."""
        self._table.blockSignals(True)
        self._table.setRowCount(len(self._panels))

        for row, panel in enumerate(self._panels):
            # Panel name (read-only)
            name_item = QTableWidgetItem(panel.get("name", f"P{row + 1}"))
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._table.setItem(row, 0, name_item)

            # Count columns
            for col, field in enumerate(["count0", "count90", "count45", "countm45"]):
                item = QTableWidgetItem(str(panel.get(field, 0)))
                self._table.setItem(row, col + 1, item)

            # Total (read-only)
            total = self._calculate_total(panel)
            total_item = QTableWidgetItem(str(total))
            total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            total_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, 5, total_item)

        self._table.blockSignals(False)
        self._validate()

    def _calculate_total(self, panel: Dict[str, Any]) -> int:
        """Calculate total thickness for a panel."""
        return (
            panel.get("count0", 0) +
            panel.get("count90", 0) +
            panel.get("count45", 0) +
            panel.get("countm45", 0)
        )

    def _on_cell_changed(self, row: int, col: int) -> None:
        """Handle cell value change."""
        if col < 1 or col > 4:
            return

        # Get the new value
        item = self._table.item(row, col)
        try:
            value = int(item.text())
            if value < 0:
                value = 0
                item.setText("0")
        except ValueError:
            value = 0
            item.setText("0")

        # Update the panel
        field = ["count0", "count90", "count45", "countm45"][col - 1]
        self._panels[row][field] = value

        # Update total
        total = self._calculate_total(self._panels[row])
        total_item = self._table.item(row, 5)
        if total_item:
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

        # Update validation label
        if errors:
            lines = [self.tr("\u2717 Errors:")] + [f"- {msg}" for msg in errors]
            if warnings:
                lines.append(self.tr("\u26a0 Warnings:"))
                lines.extend(f"- {msg}" for msg in warnings)
            self._validation_label.setText("\n".join(lines))
            self._validation_label.setProperty("validationState", "error")
        elif warnings:
            lines = [self.tr("\u26a0 Warnings:")] + [f"- {msg}" for msg in warnings]
            self._validation_label.setText("\n".join(lines))
            self._validation_label.setProperty("validationState", "warning")
        else:
            self._validation_label.setText(self.tr("\u2713 Panel configuration is valid"))
            self._validation_label.setProperty("validationState", "ok")

        return {"errors": errors, "warnings": warnings}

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

        # Summary label
        self._summary_label = QLabel()
        self._summary_label.setWordWrap(True)
        self._summary_label.setProperty("variant", "muted")
        layout.addWidget(self._summary_label)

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

        self._update_summary()
        self._update_validation()
        self.panels_changed.emit()

    def _on_panel_count_changed(self, count: int) -> None:
        """Handle panel count change."""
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

        self._update_summary()
        self._update_validation()
        self.panels_changed.emit()

    def _on_configure_clicked(self) -> None:
        """Handle configure button click."""
        dialog = ConfigurePanelsDialog(self._panels, self)
        dialog.set_compact_mode(self._compact_mode)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._panels = dialog.get_panels()
            self._panel_count_spin.blockSignals(True)
            self._panel_count_spin.setValue(len(self._panels))
            self._panel_count_spin.blockSignals(False)
            self._update_summary()
            self._update_validation()
            self.panels_changed.emit()

    def _update_summary(self) -> None:
        """Update the summary display."""
        if not self._panels:
            self._summary_label.setText(self.tr("No panels configured"))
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

    def _update_validation(self) -> None:
        """Update validation indicators."""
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
                "Counts mismatch",
            )
        self._update_orientation_validation()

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
            sanitized.append(entry)

        if not sanitized:
            return False

        self.blockSignals(True)
        self._panel_count_spin.blockSignals(True)
        try:
            self._panels = sanitized
            self._panel_count_spin.setValue(len(self._panels))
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

    def validate(self) -> Dict[str, Any]:
        """Validate the panel configuration."""
        errors = []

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

        self._update_summary()
        self._update_validation()
