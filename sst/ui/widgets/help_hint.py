"""Reusable context-help widgets (hover hint + click-for-details)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable, Tuple

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from sst.ui.theme import polish_window_surface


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
    """Responsive explanation dialog shown when a context-help button is clicked."""

    _MIN_DIALOG_SIZE = QSize(460, 360)
    _MAX_DIALOG_WIDTH = 980
    _MAX_DIALOG_HEIGHT = 860

    def __init__(
        self,
        *,
        content: ContextHelpContent,
        content_factory: Callable[[], ContextHelpContent] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        polish_window_surface(self)
        self._content = content
        self._content_factory = content_factory
        self._fade_animation: QPropertyAnimation | None = None
        self._scroll_area: QScrollArea | None = None
        self.setModal(True)
        self.setObjectName("contextHelpDialog")
        self.setSizeGripEnabled(True)
        self.setMinimumSize(self._MIN_DIALOG_SIZE)

        self._root_layout = QVBoxLayout(self)
        self._root_layout.setContentsMargins(18, 16, 18, 16)
        self._root_layout.setSpacing(12)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        if callable(self._content_factory):
            try:
                self._content = self._content_factory()
            except Exception:
                pass
        self.setWindowTitle(str(self._content.title or ""))
        self._rebuild_layout()

    def changeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate_ui()
        super().changeEvent(event)

    def _rebuild_layout(self) -> None:
        self._clear_layout(self._root_layout)
        self._root_layout.addWidget(self._build_header_card())

        if self._content.visual_lines:
            self._root_layout.addWidget(self._build_visual_summary_card())

        scroll_area = QScrollArea(self)
        scroll_area.setObjectName("contextHelpScroll")
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll_area = scroll_area

        scroll_body = QWidget(scroll_area)
        scroll_body.setObjectName("contextHelpScrollBody")
        body_layout = QVBoxLayout(scroll_body)
        body_layout.setContentsMargins(0, 0, 2, 0)
        body_layout.setSpacing(10)

        for title, lines in self._sectioned_lines(self._content.detail_lines):
            body_layout.addWidget(self._build_section_card(title, lines))

        note_text = str(self._content.closing_note or "").strip()
        if note_text:
            note_label = QLabel(note_text)
            note_label.setWordWrap(True)
            note_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            note_label.setProperty("helpNote", True)
            body_layout.addWidget(note_label)

        body_layout.addStretch(1)
        scroll_area.setWidget(scroll_body)
        self._root_layout.addWidget(scroll_area, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        close_button = buttons.button(QDialogButtonBox.StandardButton.Close)
        if close_button is not None:
            close_button.setProperty("role", "primary")
        self._root_layout.addWidget(buttons)

    @staticmethod
    def _clear_layout(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            child_layout = item.layout()
            if widget is not None:
                widget.deleteLater()
            elif child_layout is not None:
                ContextHelpDialog._clear_layout(child_layout)

    def _build_header_card(self) -> QFrame:
        frame = QFrame(self)
        frame.setProperty("role", "rule-card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(10)

        badge = QLabel("?")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setFixedSize(28, 28)
        badge.setProperty("helpBadge", True)
        title_row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)

        title_label = QLabel(str(self._content.title or ""))
        title_label.setWordWrap(True)
        title_label.setProperty("helpTitle", True)
        title_row.addWidget(title_label, 1)

        layout.addLayout(title_row)

        intro_text = str(self._content.intro_text or "").strip()
        if intro_text:
            intro = QLabel(intro_text)
            intro.setWordWrap(True)
            intro.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            intro.setProperty("helpIntro", True)
            layout.addWidget(intro)

        return frame

    def _build_visual_summary_card(self) -> QFrame:
        frame = QFrame(self)
        frame.setProperty("helpHero", True)
        frame.setProperty("role", "rule-card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        title_text = str(self._content.visual_title or "").strip()
        if title_text:
            visual_title = QLabel(title_text)
            visual_title.setProperty("helpSectionTitle", True)
            layout.addWidget(visual_title)

        for line in self._clean_lines(self._content.visual_lines):
            visual_line = QLabel(line)
            visual_line.setWordWrap(True)
            visual_line.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            visual_line.setProperty("helpBodyStrong", True)
            layout.addWidget(visual_line)

        return frame

    def _build_section_card(self, title: str, lines: tuple[str, ...]) -> QFrame:
        frame = QFrame(self)
        frame.setProperty("helpSection", True)
        frame.setProperty("role", "rule-card")
        frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        title_label = QLabel(title)
        title_label.setWordWrap(True)
        title_label.setProperty("helpSectionTitle", True)
        layout.addWidget(title_label)

        for line in lines:
            line_label = QLabel(line)
            line_label.setWordWrap(True)
            line_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            line_label.setProperty("helpBody", True)
            layout.addWidget(line_label)

        return frame

    @staticmethod
    def _clean_lines(lines: Iterable[str]) -> tuple[str, ...]:
        cleaned: list[str] = []
        for line in lines:
            text = str(line or "").strip()
            if text:
                cleaned.append(text)
        return tuple(cleaned)

    def _sectioned_lines(
        self, lines: Iterable[str]
    ) -> tuple[tuple[str, tuple[str, ...]], ...]:
        sections: list[tuple[str, tuple[str, ...]]] = []
        current_title = self.tr("Details")
        current_lines: list[str] = []

        for line in self._clean_lines(lines):
            if line.endswith(":") and len(line) <= 72:
                if current_lines:
                    sections.append((current_title, tuple(current_lines)))
                    current_lines = []
                current_title = line[:-1].strip() or self.tr("Details")
                continue
            current_lines.append(line)

        if current_lines:
            sections.append((current_title, tuple(current_lines)))
        return tuple(sections)

    def _available_geometry(self) -> QRect:
        screen = None
        parent_widget = self.parentWidget()
        if parent_widget is not None:
            try:
                screen = parent_widget.screen()
            except Exception:
                screen = None
            if screen is None:
                try:
                    handle = parent_widget.windowHandle()
                    screen = handle.screen() if handle is not None else None
                except Exception:
                    screen = None
        if screen is None:
            try:
                screen = self.screen()
            except Exception:
                screen = None
        if screen is None:
            try:
                handle = self.windowHandle()
                screen = handle.screen() if handle is not None else None
            except Exception:
                screen = None
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        if screen is None:
            return QRect(0, 0, 1200, 900)
        return screen.availableGeometry()

    def _apply_responsive_geometry(self) -> None:
        available = self._available_geometry()
        if not available.isValid():
            self.resize(720, 560)
            return

        max_width = max(360, min(self._MAX_DIALOG_WIDTH, available.width() - 24))
        max_height = max(320, min(self._MAX_DIALOG_HEIGHT, available.height() - 24))
        min_width = min(self._MIN_DIALOG_SIZE.width(), max_width)
        min_height = min(self._MIN_DIALOG_SIZE.height(), max_height)
        self.setMinimumSize(min_width, min_height)

        target_width = min(max_width, max(min_width, int(available.width() * 0.62)))
        target_height = min(max_height, max(min_height, int(available.height() * 0.74)))
        frame = QRect(0, 0, target_width, target_height)

        anchor = available.center()
        parent_widget = self.parentWidget()
        if parent_widget is not None and parent_widget.isVisible():
            try:
                anchor = parent_widget.frameGeometry().center()
            except Exception:
                anchor = available.center()
        frame.moveCenter(anchor)

        if frame.left() < available.left():
            frame.moveLeft(available.left())
        if frame.top() < available.top():
            frame.moveTop(available.top())
        if frame.right() > available.right():
            frame.moveRight(available.right())
        if frame.bottom() > available.bottom():
            frame.moveBottom(available.bottom())
        self.setGeometry(frame)

    def showEvent(self, event) -> None:
        self._apply_responsive_geometry()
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
        content_factory: Callable[[], ContextHelpContent] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("?", parent)
        self._content: ContextHelpContent | None = None
        self._content_factory: Callable[[], ContextHelpContent] | None = None
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("helpBubble", True)
        self.setToolTip("")
        self.setFixedSize(20, 20)
        self.clicked.connect(self._on_clicked)
        if content_factory is not None:
            self.set_content_factory(content_factory)
        if content is not None:
            self.set_content(content)

    def set_content(self, content: ContextHelpContent) -> None:
        self._content = content
        self.setToolTip(str(content.short_hint or ""))

    def set_content_factory(self, factory: Callable[[], ContextHelpContent]) -> None:
        self._content_factory = factory
        try:
            self.set_content(factory())
        except Exception:
            pass

    def content(self) -> ContextHelpContent | None:
        return self._content

    def content_factory(self) -> Callable[[], ContextHelpContent] | None:
        return self._content_factory

    def _on_clicked(self) -> None:
        if callable(self._content_factory):
            try:
                self._content = self._content_factory()
            except Exception:
                pass
        if self._content is None:
            return
        dialog_parent = self.window() if isinstance(self.window(), QWidget) else self
        dialog = ContextHelpDialog(
            content=self._content,
            content_factory=self._content_factory,
            parent=dialog_parent,
        )
        dialog.exec()


__all__ = ["ContextHelpButton", "ContextHelpContent", "ContextHelpDialog"]
