"""Settings dialog for runtime UI preferences."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from sst.ui.panels.rule_panel import ABSOLUTE_RULE_WEIGHT_MAX, normalize_rule_weight_max
from sst.ui.theme import polish_window_surface


@dataclass(frozen=True)
class SettingsDialogValues:
    developer_mode: bool
    console_visible: bool
    theme_id: str
    language_code: str
    rule_weight_max: int
    top_n: int


class SettingsDialog(QDialog):
    """Editable settings surfaced from the Settings menu."""

    def __init__(
        self,
        *,
        theme_options: List[Tuple[str, str]],
        language_options: List[Tuple[str, str]],
        current_theme: str,
        current_language: str,
        developer_mode: bool,
        console_visible: bool,
        rule_weight_max: int,
        top_n: int,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        polish_window_surface(self)
        self.setWindowTitle(self.tr("Settings"))
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        desc = QLabel(self.tr("Configure UI preferences for this workspace."))
        desc.setProperty("variant", "muted")
        layout.addWidget(desc)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        layout.addLayout(form)

        self._developer_mode_checkbox = QCheckBox(self.tr("Developer Mode"))
        self._developer_mode_checkbox.setChecked(bool(developer_mode))
        form.addRow(self._developer_mode_checkbox)

        self._console_visible_checkbox = QCheckBox(self.tr("Show Console"))
        self._console_visible_checkbox.setChecked(bool(console_visible))
        form.addRow(self._console_visible_checkbox)

        self._theme_combo = QComboBox()
        for theme_id, label in theme_options:
            self._theme_combo.addItem(str(label), str(theme_id))
        self._set_combo_by_data(self._theme_combo, current_theme)
        form.addRow(self.tr("Theme:"), self._theme_combo)

        self._language_combo = QComboBox()
        for code, label in language_options:
            self._language_combo.addItem(str(label), str(code))
        self._set_combo_by_data(self._language_combo, current_language)
        form.addRow(self.tr("Language:"), self._language_combo)

        self._rule_weight_spin = QSpinBox()
        self._rule_weight_spin.setRange(1, ABSOLUTE_RULE_WEIGHT_MAX)
        self._rule_weight_spin.setValue(normalize_rule_weight_max(rule_weight_max))
        form.addRow(self.tr("Rule Weight Maximum:"), self._rule_weight_spin)

        self._top_n_spin = QSpinBox()
        self._top_n_spin.setRange(1, 100)
        self._top_n_spin.setValue(max(1, min(100, int(top_n))))
        form.addRow(self.tr("Top-N:"), self._top_n_spin)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def settings_values(self) -> SettingsDialogValues:
        return SettingsDialogValues(
            developer_mode=bool(self._developer_mode_checkbox.isChecked()),
            console_visible=bool(self._console_visible_checkbox.isChecked()),
            theme_id=str(self._theme_combo.currentData() or ""),
            language_code=str(self._language_combo.currentData() or ""),
            rule_weight_max=normalize_rule_weight_max(self._rule_weight_spin.value()),
            top_n=max(1, min(100, int(self._top_n_spin.value()))),
        )

    @staticmethod
    def _set_combo_by_data(combo: QComboBox, value: str) -> None:
        target = str(value or "")
        for idx in range(combo.count()):
            if str(combo.itemData(idx) or "") == target:
                combo.setCurrentIndex(idx)
                return
