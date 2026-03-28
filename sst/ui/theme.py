"""Centralized theme tokens and stylesheet helpers for the desktop UI."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

THEME_LIGHT = "light"
THEME_GRAPHITE = "graphite"
THEME_NIGHT = "night"
THEME_OBSIDIAN = "obsidian"
THEME_EMBER = "ember"
DEFAULT_THEME = THEME_LIGHT


@dataclass(frozen=True)
class ColorTokens:
    background: str = "#f3f5f9"
    surface: str = "#ffffff"
    surface_alt: str = "#eef2f7"
    border: str = "#d6deea"
    border_strong: str = "#b7c2d7"
    text_primary: str = "#1f2937"
    text_secondary: str = "#4b5563"
    text_muted: str = "#64748b"
    accent: str = "#0f766e"
    accent_hover: str = "#0d665f"
    danger: str = "#c93043"
    danger_hover: str = "#af2638"
    info: str = "#2563eb"
    info_hover: str = "#1d4ed8"
    success: str = "#1b8a49"
    warning: str = "#b86a00"
    disabled: str = "#9aa4b3"


@dataclass(frozen=True)
class SpacingTokens:
    xs: int = 4
    sm: int = 6
    md: int = 8
    lg: int = 12
    xl: int = 16


@dataclass(frozen=True)
class TypographyTokens:
    ui_family: str = '"Helvetica Neue", "Segoe UI", Arial, Sans-Serif'
    mono_family: str = '"JetBrains Mono", "SFMono-Regular", Menlo, Consolas, "Liberation Mono", monospace'
    body_px: int = 12
    small_px: int = 11
    title_px: int = 13


@dataclass(frozen=True)
class ThemeTokens:
    colors: ColorTokens = field(default_factory=ColorTokens)
    spacing: SpacingTokens = field(default_factory=SpacingTokens)
    typography: TypographyTokens = field(default_factory=TypographyTokens)


def available_theme_ids() -> tuple[str, ...]:
    return (
        THEME_LIGHT,
        THEME_GRAPHITE,
        THEME_NIGHT,
        THEME_OBSIDIAN,
        THEME_EMBER,
    )


def normalize_theme_id(theme_id: str | None) -> str:
    candidate = str(theme_id or "").strip().lower()
    if candidate in available_theme_ids():
        return candidate
    return DEFAULT_THEME


def tokens_for_theme(theme_id: str | None) -> ThemeTokens:
    normalized = normalize_theme_id(theme_id)
    base = ThemeTokens()
    if normalized == THEME_GRAPHITE:
        return replace(
            base,
            colors=replace(
                base.colors,
                background="#eceff4",
                surface="#f8fafc",
                surface_alt="#e3e8f0",
                border="#c6d0dd",
                border_strong="#94a3b8",
                text_primary="#1e293b",
                text_secondary="#334155",
                text_muted="#52627a",
                accent="#0b7285",
                accent_hover="#096274",
                danger="#b4233d",
                danger_hover="#9f1f36",
                info="#1d4ed8",
                info_hover="#1e40af",
                success="#1c7c54",
                warning="#b35c00",
            ),
        )
    if normalized == THEME_NIGHT:
        return replace(
            base,
            colors=replace(
                base.colors,
                background="#111827",
                surface="#1f2937",
                surface_alt="#182335",
                border="#334155",
                border_strong="#475569",
                text_primary="#e5e7eb",
                text_secondary="#cbd5e1",
                text_muted="#94a3b8",
                accent="#14b8a6",
                accent_hover="#0d9488",
                danger="#ef4444",
                danger_hover="#dc2626",
                info="#3b82f6",
                info_hover="#2563eb",
                success="#22c55e",
                warning="#f59e0b",
                disabled="#64748b",
            ),
        )
    if normalized == THEME_OBSIDIAN:
        return replace(
            base,
            colors=replace(
                base.colors,
                background="#0b1220",
                surface="#111a2e",
                surface_alt="#0f1728",
                border="#2b3a55",
                border_strong="#3f5275",
                text_primary="#e2e8f0",
                text_secondary="#c7d2fe",
                text_muted="#94a3b8",
                accent="#38bdf8",
                accent_hover="#0ea5e9",
                danger="#f87171",
                danger_hover="#ef4444",
                info="#60a5fa",
                info_hover="#3b82f6",
                success="#34d399",
                warning="#fbbf24",
                disabled="#64748b",
            ),
        )
    if normalized == THEME_EMBER:
        return replace(
            base,
            colors=replace(
                base.colors,
                background="#1b1511",
                surface="#261d17",
                surface_alt="#2d231c",
                border="#4a3a30",
                border_strong="#6a4f3e",
                text_primary="#f8efe6",
                text_secondary="#e8d5c4",
                text_muted="#c6aa92",
                accent="#d97706",
                accent_hover="#b45309",
                danger="#f87171",
                danger_hover="#ef4444",
                info="#60a5fa",
                info_hover="#3b82f6",
                success="#34d399",
                warning="#fbbf24",
                disabled="#7c6b5c",
            ),
        )
    return base


def build_stylesheet(theme_id: str | None = None, tokens: ThemeTokens | None = None) -> str:
    """Build application-wide QSS from semantic tokens."""
    t = tokens or tokens_for_theme(theme_id)
    c = t.colors
    s = t.spacing
    f = t.typography
    return f"""
QMainWindow {{
    color: {c.text_primary};
    background-color: {c.background};
    font-family: {f.ui_family};
    font-size: {f.body_px}px;
}}

QWidget {{
    color: {c.text_primary};
    background-color: transparent;
    font-family: {f.ui_family};
    font-size: {f.body_px}px;
}}

QWidget#centralRoot {{
    background-color: {c.background};
}}

QMenuBar {{
    background-color: {c.surface_alt};
    color: {c.text_primary};
    border-bottom: 1px solid {c.border};
}}

QMenuBar::item {{
    background: transparent;
    padding: 4px 8px;
}}

QMenuBar::item:selected {{
    background-color: {c.surface};
}}

QMenu {{
    background-color: {c.surface};
    color: {c.text_primary};
    border: 1px solid {c.border};
}}

QMenu::item:selected {{
    background-color: {c.accent};
    color: #ffffff;
}}

QMenu::separator {{
    height: 1px;
    background: {c.border};
    margin: 4px 8px;
}}

QFrame#headerBar {{
    background-color: {c.surface_alt};
    border-bottom: 1px solid {c.border};
}}

QStatusBar {{
    background-color: {c.surface_alt};
    border-top: 1px solid {c.border};
}}

QGroupBox {{
    background-color: {c.surface};
    border: 1px solid {c.border};
    border-radius: 8px;
    margin-top: 10px;
    padding: {s.md}px;
}}

QGroupBox::title {{
    color: {c.text_secondary};
    subcontrol-origin: margin;
    left: {s.md}px;
    padding: 0 {s.sm}px;
    font-size: {f.title_px}px;
    font-weight: 600;
}}

QGroupBox::indicator {{
    width: 14px;
    height: 14px;
    border-radius: 7px;
    background-color: transparent;
    border: 1px solid {c.border_strong};
}}

QGroupBox::indicator:hover {{
    border-color: {c.text_muted};
}}

QGroupBox::indicator:checked {{
    background-color: {c.accent};
    border-color: {c.accent};
    image: none;
}}

QGroupBox::indicator:disabled {{
    border-color: {c.border};
}}

QLabel[variant="muted"] {{
    color: {c.text_muted};
    font-size: {f.small_px}px;
}}

QLabel[variant="metric"] {{
    color: {c.text_secondary};
    font-size: {f.body_px}px;
    font-weight: 500;
}}

QLabel[variant="value"] {{
    color: {c.text_primary};
    font-size: {f.body_px}px;
    font-weight: 600;
}}

QLabel[validationState="ok"] {{
    color: {c.success};
    font-weight: 600;
}}

QLabel[validationState="warning"] {{
    color: {c.warning};
    font-weight: 600;
}}

QLabel[validationState="error"] {{
    color: {c.danger};
    font-weight: 600;
}}

QLabel[validationState="neutral"] {{
    color: {c.text_muted};
    font-weight: 600;
}}

QCheckBox[variant="muted"] {{
    color: {c.text_secondary};
    font-size: {f.small_px}px;
}}

QCheckBox, QRadioButton {{
    color: {c.text_primary};
    spacing: {s.sm}px;
}}

QCheckBox::indicator, QRadioButton::indicator {{
    width: 14px;
    height: 14px;
    background-color: transparent;
    border: 1px solid {c.border_strong};
    image: none;
}}

QCheckBox::indicator {{
    border-radius: 7px;
}}

QRadioButton::indicator {{
    border-radius: 7px;
}}

QCheckBox::indicator:hover, QRadioButton::indicator:hover {{
    border-color: {c.text_muted};
}}

QCheckBox::indicator:checked, QCheckBox::indicator:indeterminate, QRadioButton::indicator:checked {{
    background-color: {c.accent};
    border-color: {c.accent};
    image: none;
}}

QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
    border-color: {c.border};
}}

QPushButton {{
    border: 1px solid {c.border_strong};
    border-radius: 6px;
    background-color: {c.surface};
    color: {c.text_primary};
    padding: {s.sm}px {s.lg}px;
    min-height: 20px;
}}

QPushButton[compactAction="true"] {{
    padding: 0px {s.sm}px;
    min-height: 14px;
}}

QPushButton:hover {{
    border-color: {c.text_muted};
}}

QPushButton[helpBubble="true"] {{
    min-width: 20px;
    max-width: 20px;
    min-height: 20px;
    max-height: 20px;
    padding: 0px;
    border-radius: 10px;
    font-weight: 700;
    background-color: transparent;
}}

QPushButton[helpBubble="true"]:hover {{
    background-color: {c.info};
    border-color: {c.info};
    color: #ffffff;
}}

QPushButton:disabled {{
    color: {c.disabled};
    border-color: {c.border};
}}

QPushButton[role="primary"] {{
    background-color: {c.accent};
    border-color: {c.accent};
    color: #ffffff;
    font-weight: 700;
}}

QPushButton[role="primary"]:hover {{
    background-color: {c.accent_hover};
    border-color: {c.accent_hover};
}}

QPushButton[role="danger"] {{
    background-color: {c.danger};
    border-color: {c.danger};
    color: #ffffff;
    font-weight: 700;
}}

QPushButton[role="danger"]:hover {{
    background-color: {c.danger_hover};
    border-color: {c.danger_hover};
}}

QPushButton[role="info"] {{
    background-color: {c.info};
    border-color: {c.info};
    color: #ffffff;
    font-weight: 700;
}}

QPushButton[role="info"]:hover {{
    background-color: {c.info_hover};
    border-color: {c.info_hover};
}}

QAbstractSpinBox, QComboBox, QLineEdit, QTextEdit, QPlainTextEdit {{
    color: {c.text_primary};
    background-color: {c.surface};
    border: 1px solid {c.border_strong};
    border-radius: 6px;
    padding: 2px 4px;
    selection-background-color: {c.accent_hover};
    selection-color: #ffffff;
}}

QAbstractSpinBox:hover, QComboBox:hover, QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover {{
    background-color: {c.surface_alt};
    border-color: {c.text_muted};
}}

QAbstractSpinBox:focus, QComboBox:focus, QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    background-color: {c.surface};
    border: 1px solid {c.accent};
}}

QAbstractSpinBox:disabled, QComboBox:disabled, QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled {{
    background-color: {c.surface_alt};
    color: {c.disabled};
    border-color: {c.border};
}}

QTableWidget, QListWidget {{
    color: {c.text_primary};
    background-color: {c.surface_alt};
    border: 1px solid {c.border_strong};
    border-radius: 6px;
    padding: 2px 4px;
}}

QComboBox::drop-down {{
    background-color: transparent;
    border-left: 1px solid {c.border_strong};
    width: 18px;
}}

QComboBox::drop-down:hover {{
    border-left-color: {c.text_muted};
}}

QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    background-color: transparent;
    border-left: 1px solid {c.border_strong};
    width: 16px;
}}

QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{
    border-left-color: {c.text_muted};
}}

QComboBox QAbstractItemView {{
    background-color: {c.surface};
    color: {c.text_primary};
    border: 1px solid {c.border_strong};
    selection-background-color: {c.accent};
    selection-color: #ffffff;
}}

QPlainTextEdit#logPanel, QTextEdit#detailsText {{
    font-family: {f.mono_family};
    font-size: {f.small_px}px;
}}

QScrollArea#previewScroll {{
    border: 1px solid {c.border};
    border-radius: 8px;
    background-color: {c.surface_alt};
}}

QScrollBar:vertical {{
    background: {c.surface_alt};
    width: 12px;
    margin: 2px 0 2px 0;
    border: 1px solid {c.border};
    border-radius: 6px;
}}

QScrollBar::handle:vertical {{
    background: {c.border_strong};
    min-height: 28px;
    border-radius: 5px;
    margin: 1px;
}}

QScrollBar::handle:vertical:hover {{
    background: {c.text_muted};
}}

QScrollBar::handle:vertical:pressed {{
    background: {c.accent};
}}

QScrollBar:horizontal {{
    background: {c.surface_alt};
    height: 12px;
    margin: 0 2px 0 2px;
    border: 1px solid {c.border};
    border-radius: 6px;
}}

QScrollBar::handle:horizontal {{
    background: {c.border_strong};
    min-width: 28px;
    border-radius: 5px;
    margin: 1px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {c.text_muted};
}}

QScrollBar::handle:horizontal:pressed {{
    background: {c.accent};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    border: none;
    background: transparent;
    width: 0;
    height: 0;
}}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

QHeaderView::section {{
    background-color: {c.surface_alt};
    border: 0;
    border-bottom: 1px solid {c.border};
    border-right: 1px solid {c.border};
    padding: 4px 6px;
    font-weight: 600;
    color: {c.text_secondary};
}}

QTableWidget {{
    gridline-color: {c.border};
}}

QTableWidget::item:selected, QListWidget::item:selected {{
    background-color: {c.accent};
    color: #ffffff;
}}

QDockWidget::title {{
    background-color: {c.surface_alt};
    border-bottom: 1px solid {c.border};
    text-align: left;
    padding: 4px 8px;
    color: {c.text_secondary};
    font-weight: 600;
}}

QFrame[role="rule-card"] {{
    border: 1px solid {c.border};
    border-radius: 6px;
    background-color: {c.surface};
}}

QFrame[role="rule-card"][selectedRuleCard="true"] {{
    border: 2px solid {c.accent};
    background-color: {c.surface_alt};
}}

QWidget[compactMode="true"] QGroupBox {{
    margin-top: 8px;
    padding: {s.sm}px;
}}

QWidget[compactMode="true"] QPushButton {{
    padding: {s.xs}px {s.md}px;
}}
"""
