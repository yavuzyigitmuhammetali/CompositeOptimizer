"""Top-level clickable workflow stepper for staged UI navigation."""

from __future__ import annotations

from typing import Dict

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QPushButton


class WorkflowStepper(QFrame):
    """Simple 4-step navigation bar with active/read-only state support."""

    step_requested = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("workflowStepper")
        self.setProperty("role", "rule-card")
        self._current_step = 1
        self._read_only_steps: Dict[int, bool] = {
            1: False,
            2: False,
            3: False,
            4: False,
        }
        self._buttons: Dict[int, QPushButton] = {}
        self._button_group = QButtonGroup(self)
        self._button_group.setExclusive(True)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        for step in (1, 2, 3, 4):
            button = QPushButton()
            button.setCheckable(True)
            button.setProperty("compactAction", True)
            button.clicked.connect(
                lambda _checked=False, value=step: self.step_requested.emit(value)
            )
            self._button_group.addButton(button, step)
            self._buttons[step] = button
            layout.addWidget(button)

        self.retranslate_ui()
        self.set_current_step(1)

    @staticmethod
    def _normalize_step(step: int) -> int:
        try:
            candidate = int(step)
        except Exception:
            return 1
        return max(1, min(4, candidate))

    def set_current_step(self, step: int) -> None:
        self._current_step = self._normalize_step(step)
        button = self._buttons.get(self._current_step)
        if button is not None:
            button.setChecked(True)
        self._refresh_button_state()

    def set_step_read_only(self, step: int, read_only: bool) -> None:
        normalized = self._normalize_step(step)
        self._read_only_steps[normalized] = bool(read_only)
        self._update_button_texts()
        self._refresh_button_state()

    def _refresh_button_state(self) -> None:
        for step, button in self._buttons.items():
            is_active = step == self._current_step
            is_read_only = bool(self._read_only_steps.get(step, False))
            button.setProperty("role", "primary" if is_active else "info")
            button.setProperty("stepReadOnly", is_read_only)
            if is_read_only:
                button.setToolTip(self.tr("Read-only while a solve is active."))
            else:
                button.setToolTip("")
            style = button.style()
            if style is not None:
                style.unpolish(button)
                style.polish(button)
            button.update()

    def _update_button_texts(self) -> None:
        labels = {
            1: self.tr("1 Inputs"),
            2: self.tr("2 Rules"),
            3: self.tr("3 Solve"),
            4: self.tr("4 Results"),
        }
        for step, button in self._buttons.items():
            text = labels.get(step, str(step))
            if bool(self._read_only_steps.get(step, False)):
                text = f"{text} {self.tr('(Read-only)')}"
            button.setText(text)

    def retranslate_ui(self) -> None:
        self._update_button_texts()
        self._refresh_button_state()


__all__ = ["WorkflowStepper"]
