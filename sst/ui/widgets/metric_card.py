from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget


class MetricCard(QFrame):
    """Compact header metric card with a caption and a value."""

    def __init__(self, caption: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setProperty("metricCard", True)
        self.setSizePolicy(
            QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(2)

        self._caption_label = QLabel(caption)
        self._caption_label.setProperty("metricCaption", True)
        layout.addWidget(self._caption_label)

        self._value_label = QLabel("--")
        self._value_label.setProperty("metricValue", True)
        layout.addWidget(self._value_label)

    def set_caption(self, caption: str) -> None:
        self._caption_label.setText(str(caption or ""))

    def set_value(self, value: str) -> None:
        self._value_label.setText(str(value or ""))

    def set_value_tooltip(self, tooltip: str) -> None:
        tip = str(tooltip or "")
        self._value_label.setToolTip(tip)
        self.setToolTip(tip)


__all__ = ["MetricCard"]
