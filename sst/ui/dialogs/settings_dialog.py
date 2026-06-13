"""Settings dialog for runtime UI preferences."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

from PySide6.QtCore import QEvent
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
        theme_label_resolver: Callable[[str], str] | None = None,
        language_label_resolver: Callable[[str], str] | None = None,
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
        self._theme_options = [
            (str(theme_id), str(label)) for theme_id, label in theme_options
        ]
        self._language_options = [
            (str(code), str(label)) for code, label in language_options
        ]
        self._theme_label_resolver = theme_label_resolver
        self._language_label_resolver = language_label_resolver
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        self._description_label = QLabel("")
        self._description_label.setProperty("variant", "muted")
        layout.addWidget(self._description_label)

        self._form = QFormLayout()
        self._form.setContentsMargins(0, 0, 0, 0)
        self._form.setHorizontalSpacing(10)
        self._form.setVerticalSpacing(8)
        layout.addLayout(self._form)

        self._developer_mode_checkbox = QCheckBox()
        self._developer_mode_checkbox.setChecked(bool(developer_mode))
        self._form.addRow(self._developer_mode_checkbox)

        self._console_visible_checkbox = QCheckBox()
        self._console_visible_checkbox.setChecked(bool(console_visible))
        self._form.addRow(self._console_visible_checkbox)

        self._theme_combo = QComboBox()
        for theme_id, label in self._theme_options:
            self._theme_combo.addItem(str(label), str(theme_id))
        self._set_combo_by_data(self._theme_combo, current_theme)
        self._form.addRow("", self._theme_combo)

        self._language_combo = QComboBox()
        for code, label in self._language_options:
            self._language_combo.addItem(str(label), str(code))
        self._set_combo_by_data(self._language_combo, current_language)
        self._form.addRow("", self._language_combo)

        self._rule_weight_spin = QSpinBox()
        self._rule_weight_spin.setRange(1, ABSOLUTE_RULE_WEIGHT_MAX)
        self._rule_weight_spin.setValue(normalize_rule_weight_max(rule_weight_max))
        self._form.addRow("", self._rule_weight_spin)

        self._top_n_spin = QSpinBox()
        self._top_n_spin.setRange(1, 100)
        self._top_n_spin.setValue(max(1, min(100, int(top_n))))
        self._form.addRow("", self._top_n_spin)

        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._buttons.accepted.connect(self.accept)
        self._buttons.rejected.connect(self.reject)
        layout.addWidget(self._buttons)
        self.retranslate_ui()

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

    def retranslate_ui(self) -> None:
        self.setWindowTitle(self.tr("Settings"))
        self._description_label.setText(
            self.tr("Configure UI preferences for this workspace.")
        )
        self._developer_mode_checkbox.setText(self.tr("Developer Mode"))
        self._console_visible_checkbox.setText(self.tr("Show Console"))
        self._set_form_label(self._theme_combo, self.tr("Theme:"))
        self._set_form_label(self._language_combo, self.tr("Language:"))
        self._set_form_label(self._rule_weight_spin, self.tr("Rule Weight Maximum:"))
        self._set_form_label(self._top_n_spin, self.tr("Top-N:"))
        self._refresh_combo_labels()

    def changeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate_ui()
        super().changeEvent(event)

    def _refresh_combo_labels(self) -> None:
        for idx in range(self._theme_combo.count()):
            theme_id = str(self._theme_combo.itemData(idx) or "")
            if callable(self._theme_label_resolver):
                self._theme_combo.setItemText(idx, self._theme_label_resolver(theme_id))
            elif idx < len(self._theme_options):
                self._theme_combo.setItemText(idx, self._theme_options[idx][1])
        for idx in range(self._language_combo.count()):
            code = str(self._language_combo.itemData(idx) or "")
            if callable(self._language_label_resolver):
                self._language_combo.setItemText(
                    idx, self._language_label_resolver(code)
                )
            elif idx < len(self._language_options):
                self._language_combo.setItemText(idx, self._language_options[idx][1])

    def _set_form_label(self, field: QWidget, text: str) -> None:
        label = self._form.labelForField(field)
        if isinstance(label, QLabel):
            label.setText(text)
