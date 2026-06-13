from __future__ import annotations

from typing import Any, Dict, List, Optional

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QDoubleValidator, QIntValidator
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from sst.abd import clone_materials_config, validate_materials_config
from sst.abd.materials import SUPPORTED_LENGTH_UNITS, SUPPORTED_MODULUS_UNITS
from sst.ui.theme import polish_window_surface


class MaterialSetupDialog(QDialog):
    """Edit the laminate material cards and override assignments."""

    def __init__(
        self,
        *,
        panels: List[Dict[str, Any]],
        materials: Dict[str, Any],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        polish_window_surface(self)
        self._panels = [dict(panel) for panel in panels]
        self._materials = clone_materials_config(materials)
        self._updating = False
        self._setup_ui()
        self._load_materials()
        self._refresh_validation()

    def _setup_ui(self) -> None:
        self.setWindowTitle(self.tr("Material Setup"))
        self.setMinimumSize(980, 760)
        self.resize(1080, 820)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(10)

        self._description_label = QLabel(
            self.tr(
                "Define the global lamina card and optional panel/ply overrides used for post-process ABD calculation."
            )
        )
        self._description_label.setWordWrap(True)
        self._description_label.setProperty("variant", "muted")
        root.addWidget(self._description_label)

        self._units_group = QGroupBox(self.tr("Units"))
        units_layout = QHBoxLayout(self._units_group)
        self._modulus_combo = QComboBox()
        for unit in SUPPORTED_MODULUS_UNITS:
            self._modulus_combo.addItem(unit, unit)
        self._modulus_label = QLabel(self.tr("Modulus:"))
        units_layout.addWidget(self._modulus_label)
        units_layout.addWidget(self._modulus_combo)
        self._length_combo = QComboBox()
        for unit in SUPPORTED_LENGTH_UNITS:
            self._length_combo.addItem(unit, unit)
        self._length_label = QLabel(self.tr("Length:"))
        units_layout.addWidget(self._length_label)
        units_layout.addWidget(self._length_combo)
        units_layout.addStretch()
        self._global_card_label = QLabel(self.tr("Global Card:"))
        units_layout.addWidget(self._global_card_label)
        self._global_card_combo = QComboBox()
        units_layout.addWidget(self._global_card_combo)
        root.addWidget(self._units_group)

        self._cards_group = QGroupBox(self.tr("Material Cards"))
        cards_layout = QVBoxLayout(self._cards_group)
        cards_actions = QHBoxLayout()
        self._add_card_button = QPushButton(self.tr("Add Card"))
        self._remove_card_button = QPushButton(self.tr("Remove Card"))
        cards_actions.addWidget(self._add_card_button)
        cards_actions.addWidget(self._remove_card_button)
        cards_actions.addStretch()
        cards_layout.addLayout(cards_actions)

        self._cards_table = QTableWidget(0, 7)
        self._apply_cards_table_headers()
        self._cards_table.setAlternatingRowColors(True)
        self._cards_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._cards_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._cards_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._cards_table.verticalHeader().setDefaultSectionSize(34)
        self._cards_table.horizontalHeader().setStretchLastSection(True)
        cards_layout.addWidget(self._cards_table)
        root.addWidget(self._cards_group, 2)

        self._panel_group = QGroupBox(self.tr("Panel Overrides"))
        panel_layout = QVBoxLayout(self._panel_group)
        panel_actions = QHBoxLayout()
        self._add_panel_override_button = QPushButton(self.tr("Add Panel Override"))
        self._remove_panel_override_button = QPushButton(
            self.tr("Remove Panel Override")
        )
        panel_actions.addWidget(self._add_panel_override_button)
        panel_actions.addWidget(self._remove_panel_override_button)
        panel_actions.addStretch()
        panel_layout.addLayout(panel_actions)

        self._panel_overrides_table = QTableWidget(0, 2)
        self._apply_panel_override_headers()
        self._panel_overrides_table.setAlternatingRowColors(True)
        self._panel_overrides_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self._panel_overrides_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._panel_overrides_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self._panel_overrides_table.verticalHeader().setDefaultSectionSize(34)
        self._panel_overrides_table.horizontalHeader().setStretchLastSection(True)
        panel_layout.addWidget(self._panel_overrides_table)
        root.addWidget(self._panel_group, 1)

        self._ply_group = QGroupBox(self.tr("Ply Overrides"))
        ply_layout = QVBoxLayout(self._ply_group)
        ply_actions = QHBoxLayout()
        self._add_ply_override_button = QPushButton(self.tr("Add Ply Override"))
        self._remove_ply_override_button = QPushButton(self.tr("Remove Ply Override"))
        ply_actions.addWidget(self._add_ply_override_button)
        ply_actions.addWidget(self._remove_ply_override_button)
        ply_actions.addStretch()
        ply_layout.addLayout(ply_actions)

        self._ply_overrides_table = QTableWidget(0, 3)
        self._apply_ply_override_headers()
        self._ply_overrides_table.setAlternatingRowColors(True)
        self._ply_overrides_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self._ply_overrides_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._ply_overrides_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self._ply_overrides_table.verticalHeader().setDefaultSectionSize(34)
        self._ply_overrides_table.horizontalHeader().setStretchLastSection(True)
        ply_layout.addWidget(self._ply_overrides_table)
        root.addWidget(self._ply_group, 1)

        self._validation_label = QLabel("")
        self._validation_label.setWordWrap(True)
        self._validation_label.setProperty("variant", "muted")
        root.addWidget(self._validation_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._modulus_combo.currentIndexChanged.connect(self._refresh_validation)
        self._length_combo.currentIndexChanged.connect(self._refresh_validation)
        self._global_card_combo.currentIndexChanged.connect(self._refresh_validation)

        self._add_card_button.clicked.connect(self._add_card_row)
        self._remove_card_button.clicked.connect(
            lambda: self._remove_selected_row(self._cards_table)
        )
        self._add_panel_override_button.clicked.connect(self._add_panel_override_row)
        self._remove_panel_override_button.clicked.connect(
            lambda: self._remove_selected_row(self._panel_overrides_table)
        )
        self._add_ply_override_button.clicked.connect(self._add_ply_override_row)
        self._remove_ply_override_button.clicked.connect(
            lambda: self._remove_selected_row(self._ply_overrides_table)
        )
        self.retranslate_ui()

    def materials_config(self) -> Dict[str, Any]:
        return self._collect_materials()

    def _load_materials(self) -> None:
        self._updating = True
        try:
            materials = clone_materials_config(self._materials)
            units = (
                materials.get("units")
                if isinstance(materials.get("units"), dict)
                else {}
            )
            self._set_combo_data(
                self._modulus_combo, str(units.get("modulus") or "GPa")
            )
            self._set_combo_data(self._length_combo, str(units.get("length") or "mm"))

            self._cards_table.setRowCount(0)
            for card in materials.get("cards") or []:
                if isinstance(card, dict):
                    self._append_card_row(card)

            self._panel_overrides_table.setRowCount(0)
            for entry in materials.get("panel_overrides") or []:
                if isinstance(entry, dict):
                    self._append_panel_override_row(entry)

            self._ply_overrides_table.setRowCount(0)
            for entry in materials.get("ply_overrides") or []:
                if isinstance(entry, dict):
                    self._append_ply_override_row(entry)

            self._sync_card_references(
                selected=str(materials.get("global_card_id") or "")
            )
        finally:
            self._updating = False

    def _collect_materials(self) -> Dict[str, Any]:
        materials = {
            "units": {
                "modulus": str(self._modulus_combo.currentData() or "GPa"),
                "length": str(self._length_combo.currentData() or "mm"),
            },
            "cards": [],
            "global_card_id": str(self._global_card_combo.currentData() or ""),
            "panel_overrides": [],
            "ply_overrides": [],
        }

        for row in range(self._cards_table.rowCount()):
            card = {
                "id": self._line_edit_text(self._cards_table, row, 0),
                "name": self._line_edit_text(self._cards_table, row, 1),
                "E1": self._line_edit_text(self._cards_table, row, 2),
                "E2": self._line_edit_text(self._cards_table, row, 3),
                "G12": self._line_edit_text(self._cards_table, row, 4),
                "nu12": self._line_edit_text(self._cards_table, row, 5),
                "ply_thickness": self._line_edit_text(self._cards_table, row, 6),
            }
            if any(str(value).strip() for value in card.values()):
                materials["cards"].append(card)

        for row in range(self._panel_overrides_table.rowCount()):
            entry = {
                "panel_name": self._combo_text(self._panel_overrides_table, row, 0),
                "card_id": self._combo_text(self._panel_overrides_table, row, 1),
            }
            if entry["panel_name"] or entry["card_id"]:
                materials["panel_overrides"].append(entry)

        for row in range(self._ply_overrides_table.rowCount()):
            entry = {
                "panel_name": self._combo_text(self._ply_overrides_table, row, 0),
                "ply_number": self._line_edit_text(self._ply_overrides_table, row, 1),
                "card_id": self._combo_text(self._ply_overrides_table, row, 2),
            }
            if entry["panel_name"] or entry["ply_number"] or entry["card_id"]:
                materials["ply_overrides"].append(entry)

        return materials

    def _panel_ply_counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for panel in self._panels:
            if not isinstance(panel, dict):
                continue
            panel_name = str(panel.get("name") or "")
            if not panel_name:
                continue
            counts[panel_name] = max(0, int(panel.get("thickness", 0) or 0))
        return counts

    def _refresh_validation(self) -> None:
        if self._updating:
            return
        materials = self._collect_materials()
        validation = validate_materials_config(
            materials,
            panel_names=self._panel_names(),
            panel_ply_counts=self._panel_ply_counts(),
        )
        self._materials = clone_materials_config(materials)

        if validation.errors:
            self._validation_label.setProperty("validationState", "error")
            self._validation_label.setText(
                self.tr("ABD calculation disabled until materials are valid:\n- ")
                + "\n- ".join(validation.errors[:6])
            )
            return
        if validation.warnings:
            self._validation_label.setProperty("validationState", "warning")
            self._validation_label.setText(
                self.tr("Warnings:\n- ") + "\n- ".join(validation.warnings[:6])
            )
            return
        self._validation_label.setProperty("validationState", "ok")
        self._validation_label.setText(
            self.tr("Materials are valid for ABD calculation.")
        )

    def _add_card_row(self) -> None:
        self._append_card_row(
            {
                "id": f"MAT_{self._cards_table.rowCount() + 1}",
                "name": f"Material {self._cards_table.rowCount() + 1}",
                "E1": "135",
                "E2": "10",
                "G12": "5",
                "nu12": "0.3",
                "ply_thickness": "0.125",
            }
        )
        self._sync_card_references()
        self._refresh_validation()

    def _add_panel_override_row(self) -> None:
        self._append_panel_override_row(
            {
                "panel_name": self._panel_names()[0] if self._panel_names() else "",
                "card_id": self._current_global_card_id(),
            }
        )
        self._refresh_validation()

    def _add_ply_override_row(self) -> None:
        self._append_ply_override_row(
            {
                "panel_name": self._panel_names()[0] if self._panel_names() else "",
                "ply_number": "1",
                "card_id": self._current_global_card_id(),
            }
        )
        self._refresh_validation()

    def _remove_selected_row(self, table: QTableWidget) -> None:
        row = table.currentRow()
        if row < 0:
            row = self._focused_row(table)
        if row < 0 and table.rowCount() > 0:
            row = table.rowCount() - 1
        if row < 0:
            return
        table.removeRow(row)
        if table is self._cards_table:
            self._sync_card_references()
        self._refresh_validation()

    def _append_card_row(self, card: Dict[str, Any]) -> None:
        row = self._cards_table.rowCount()
        self._cards_table.insertRow(row)
        self._cards_table.setCellWidget(
            row,
            0,
            self._create_text_input(
                str(card.get("id", "")),
                centered=True,
                on_change=self._on_card_ids_changed,
            ),
        )
        self._cards_table.setCellWidget(
            row,
            1,
            self._create_text_input(
                str(card.get("name", "")), on_change=self._refresh_validation
            ),
        )
        for col_idx, key in enumerate(
            ("E1", "E2", "G12", "nu12", "ply_thickness"), start=2
        ):
            self._cards_table.setCellWidget(
                row,
                col_idx,
                self._create_numeric_input(
                    str(card.get(key, "")), on_change=self._refresh_validation
                ),
            )

    def _append_panel_override_row(self, entry: Dict[str, Any]) -> None:
        row = self._panel_overrides_table.rowCount()
        self._panel_overrides_table.insertRow(row)
        self._panel_overrides_table.setCellWidget(
            row,
            0,
            self._create_choice_combo(
                self._panel_names(),
                str(entry.get("panel_name", "")),
                on_change=self._refresh_validation,
            ),
        )
        self._panel_overrides_table.setCellWidget(
            row,
            1,
            self._create_choice_combo(
                self._card_ids(),
                str(entry.get("card_id", "")),
                on_change=self._refresh_validation,
            ),
        )

    def _append_ply_override_row(self, entry: Dict[str, Any]) -> None:
        row = self._ply_overrides_table.rowCount()
        self._ply_overrides_table.insertRow(row)
        self._ply_overrides_table.setCellWidget(
            row,
            0,
            self._create_choice_combo(
                self._panel_names(),
                str(entry.get("panel_name", "")),
                on_change=self._refresh_validation,
            ),
        )
        self._ply_overrides_table.setCellWidget(
            row,
            1,
            self._create_integer_input(
                str(entry.get("ply_number", "")),
                minimum=1,
                on_change=self._refresh_validation,
            ),
        )
        self._ply_overrides_table.setCellWidget(
            row,
            2,
            self._create_choice_combo(
                self._card_ids(),
                str(entry.get("card_id", "")),
                on_change=self._refresh_validation,
            ),
        )

    def _on_card_ids_changed(self) -> None:
        if self._updating:
            return
        self._sync_card_references()
        self._refresh_validation()

    def _sync_card_references(self, *, selected: str = "") -> None:
        current_global = str(selected or self._global_card_combo.currentData() or "")
        card_ids = self._card_ids()

        self._updating = True
        try:
            self._reset_combo(self._global_card_combo, card_ids, current_global)
            for row in range(self._panel_overrides_table.rowCount()):
                combo = self._panel_overrides_table.cellWidget(row, 1)
                if isinstance(combo, QComboBox):
                    self._reset_combo(
                        combo, card_ids, str(combo.currentData() or combo.currentText())
                    )
            for row in range(self._ply_overrides_table.rowCount()):
                combo = self._ply_overrides_table.cellWidget(row, 2)
                if isinstance(combo, QComboBox):
                    self._reset_combo(
                        combo, card_ids, str(combo.currentData() or combo.currentText())
                    )
        finally:
            self._updating = False

    def _panel_names(self) -> List[str]:
        names: List[str] = []
        for panel in self._panels:
            if not isinstance(panel, dict):
                continue
            name = str(panel.get("name") or "").strip()
            if name and name not in names:
                names.append(name)
        return names

    def _card_ids(self) -> List[str]:
        ids: List[str] = []
        for row in range(self._cards_table.rowCount()):
            card_id = self._line_edit_text(self._cards_table, row, 0)
            if card_id and card_id not in ids:
                ids.append(card_id)
        return ids

    def _current_global_card_id(self) -> str:
        return str(
            self._global_card_combo.currentData()
            or self._global_card_combo.currentText()
            or ""
        )

    def _focused_row(self, table: QTableWidget) -> int:
        focused = self.focusWidget()
        if focused is None:
            return -1
        for row in range(table.rowCount()):
            for col in range(table.columnCount()):
                widget = table.cellWidget(row, col)
                if widget is focused or (
                    widget is not None and widget.isAncestorOf(focused)
                ):
                    return row
        return -1

    def _create_text_input(
        self,
        value: str,
        *,
        centered: bool = False,
        on_change=None,
    ) -> QLineEdit:
        line_edit = QLineEdit(str(value or ""))
        line_edit.setAlignment(
            Qt.AlignmentFlag.AlignCenter
            if centered
            else Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        if on_change is not None:
            line_edit.textChanged.connect(lambda _text: on_change())
        return line_edit

    def _create_numeric_input(self, value: str, *, on_change=None) -> QLineEdit:
        line_edit = QLineEdit(str(value or ""))
        line_edit.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        validator = QDoubleValidator(0.0, 1_000_000_000.0, 6, line_edit)
        validator.setNotation(QDoubleValidator.Notation.StandardNotation)
        line_edit.setValidator(validator)
        if on_change is not None:
            line_edit.textChanged.connect(lambda _text: on_change())
        return line_edit

    def _create_integer_input(
        self,
        value: str,
        *,
        minimum: int = 0,
        on_change=None,
    ) -> QLineEdit:
        line_edit = QLineEdit(str(value or ""))
        line_edit.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        line_edit.setValidator(QIntValidator(int(minimum), 1_000_000_000, line_edit))
        if on_change is not None:
            line_edit.textChanged.connect(lambda _text: on_change())
        return line_edit

    def _create_choice_combo(
        self,
        values: List[str],
        selected: str,
        *,
        on_change=None,
    ) -> QComboBox:
        combo = QComboBox()
        self._reset_combo(combo, list(values), selected)
        if on_change is not None:
            combo.currentIndexChanged.connect(lambda _idx: on_change())
        return combo

    @staticmethod
    def _reset_combo(combo: QComboBox, values: List[str], current: str) -> None:
        combo.blockSignals(True)
        try:
            combo.clear()
            for value in values:
                combo.addItem(value, value)
            idx = combo.findData(str(current or ""))
            if idx < 0 and combo.count() > 0:
                idx = 0
            combo.setCurrentIndex(idx)
        finally:
            combo.blockSignals(False)

    @staticmethod
    def _line_edit_text(table: QTableWidget, row: int, col: int) -> str:
        widget = table.cellWidget(row, col)
        if isinstance(widget, QLineEdit):
            return widget.text().strip()
        return ""

    @staticmethod
    def _combo_text(table: QTableWidget, row: int, col: int) -> str:
        widget = table.cellWidget(row, col)
        if isinstance(widget, QComboBox):
            return str(widget.currentData() or widget.currentText() or "").strip()
        return ""

    @staticmethod
    def _set_combo_data(combo: QComboBox, value: str) -> None:
        target = str(value or "")
        for idx in range(combo.count()):
            if str(combo.itemData(idx) or "") == target:
                combo.setCurrentIndex(idx)
                return

    def retranslate_ui(self) -> None:
        self.setWindowTitle(self.tr("Material Setup"))
        self._description_label.setText(
            self.tr(
                "Define the global lamina card and optional panel/ply overrides used for post-process ABD calculation."
            )
        )
        self._units_group.setTitle(self.tr("Units"))
        self._modulus_label.setText(self.tr("Modulus:"))
        self._length_label.setText(self.tr("Length:"))
        self._global_card_label.setText(self.tr("Global Card:"))
        self._cards_group.setTitle(self.tr("Material Cards"))
        self._add_card_button.setText(self.tr("Add Card"))
        self._remove_card_button.setText(self.tr("Remove Card"))
        self._panel_group.setTitle(self.tr("Panel Overrides"))
        self._add_panel_override_button.setText(self.tr("Add Panel Override"))
        self._remove_panel_override_button.setText(self.tr("Remove Panel Override"))
        self._ply_group.setTitle(self.tr("Ply Overrides"))
        self._add_ply_override_button.setText(self.tr("Add Ply Override"))
        self._remove_ply_override_button.setText(self.tr("Remove Ply Override"))
        self._apply_cards_table_headers()
        self._apply_panel_override_headers()
        self._apply_ply_override_headers()
        self._refresh_validation()

    def changeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate_ui()
        super().changeEvent(event)

    def _apply_cards_table_headers(self) -> None:
        self._cards_table.setHorizontalHeaderLabels(
            [
                self.tr("ID"),
                self.tr("Name"),
                self.tr("E1"),
                self.tr("E2"),
                self.tr("G12"),
                self.tr("nu12"),
                self.tr("Ply Thickness"),
            ]
        )

    def _apply_panel_override_headers(self) -> None:
        self._panel_overrides_table.setHorizontalHeaderLabels(
            [self.tr("Panel"), self.tr("Card ID")]
        )

    def _apply_ply_override_headers(self) -> None:
        self._ply_overrides_table.setHorizontalHeaderLabels(
            [self.tr("Panel"), self.tr("Ply #"), self.tr("Card ID")]
        )
