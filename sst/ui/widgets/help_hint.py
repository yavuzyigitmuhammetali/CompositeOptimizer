"""Reusable context-help widgets (hover hint + click-for-details)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Tuple

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class ContextHelpContent:
    """Small help payload for a context-aware help button."""

    short_hint: str
    title: str
    intro_text: str
    detail_lines: Tuple[str, ...] = field(default_factory=tuple)
    visual_title: str = ""
    visual_lines: Tuple[str, ...] = field(default_factory=tuple)
    closing_note: str = ""


class ContextHelpDialog(QDialog):
    """Simple explanation dialog shown when a context-help button is clicked."""

    def __init__(self, *, content: ContextHelpContent, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._content = content
        self._fade_animation: QPropertyAnimation | None = None
        self.setWindowTitle(str(content.title or ""))
        self.setModal(True)
        self.resize(620, 420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        intro = QLabel(str(content.intro_text or ""))
        intro.setWordWrap(True)
        intro.setProperty("variant", "value")
        layout.addWidget(intro)

        for line in content.detail_lines:
            line_label = QLabel(str(line or ""))
            line_label.setWordWrap(True)
            line_label.setProperty("variant", "metric")
            layout.addWidget(line_label)

        if content.visual_lines:
            visual_frame = QFrame(self)
            visual_frame.setProperty("role", "rule-card")
            visual_layout = QVBoxLayout(visual_frame)
            visual_layout.setContentsMargins(10, 8, 10, 8)
            visual_layout.setSpacing(6)

            title_text = str(content.visual_title or "").strip()
            if title_text:
                visual_title = QLabel(title_text)
                visual_title.setProperty("variant", "muted")
                visual_layout.addWidget(visual_title)

            for line in content.visual_lines:
                visual_line = QLabel(str(line or ""))
                visual_line.setWordWrap(True)
                visual_line.setProperty("variant", "metric")
                visual_layout.addWidget(visual_line)

            layout.addWidget(visual_frame)

        note_text = str(content.closing_note or "").strip()
        if note_text:
            note_label = QLabel(note_text)
            note_label.setWordWrap(True)
            note_label.setProperty("variant", "muted")
            layout.addWidget(note_label)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # A short fade-in makes the help popup feel less abrupt.
        try:
            self.setWindowOpacity(0.0)
            animation = QPropertyAnimation(self, b"windowOpacity", self)
            animation.setDuration(180)
            animation.setStartValue(0.0)
            animation.setEndValue(1.0)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            animation.start()
            self._fade_animation = animation
        except Exception:
            self._fade_animation = None


class ContextHelpButton(QPushButton):
    """Circular question-mark button with hover hint and detailed click dialog."""

    def __init__(
        self,
        *,
        content: ContextHelpContent | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("?", parent)
        self._content: ContextHelpContent | None = None
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("helpBubble", True)
        self.setToolTip("")
        self.setFixedSize(20, 20)
        self.clicked.connect(self._on_clicked)
        if content is not None:
            self.set_content(content)

    def set_content(self, content: ContextHelpContent) -> None:
        self._content = content
        self.setToolTip(str(content.short_hint or ""))

    def content(self) -> ContextHelpContent | None:
        return self._content

    def _on_clicked(self) -> None:
        if self._content is None:
            return
        dialog_parent = self.window() if isinstance(self.window(), QWidget) else self
        dialog = ContextHelpDialog(content=self._content, parent=dialog_parent)
        dialog.exec()


__all__ = ["ContextHelpButton", "ContextHelpContent", "ContextHelpDialog"]
