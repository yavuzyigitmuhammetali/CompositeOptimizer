"""Centralized theme tokens and stylesheet helpers for the desktop UI."""

from __future__ import annotations

import sys
from pathlib import Path
from dataclasses import dataclass, field, replace

from sst.ui.theme_ids import DEFAULT_THEME as DEFAULT_THEME  # noqa: F401
from sst.ui.theme_ids import THEME_EMBER as THEME_EMBER
from sst.ui.theme_ids import THEME_GRAPHITE as THEME_GRAPHITE
from sst.ui.theme_ids import THEME_LIGHT as THEME_LIGHT  # noqa: F401
from sst.ui.theme_ids import THEME_NIGHT as THEME_NIGHT
from sst.ui.theme_ids import THEME_OBSIDIAN as THEME_OBSIDIAN
from sst.ui.theme_ids import available_theme_ids as available_theme_ids  # noqa: F401
from sst.ui.theme_ids import is_dark_theme as is_dark_theme
from sst.ui.theme_ids import normalize_theme_id as normalize_theme_id

_WINDOW_SURFACE_POLISHER_ATTR = "_sst_window_surface_polisher"


def _default_ui_family() -> str:
    if sys.platform == "darwin":
        return '"Helvetica Neue", Arial'
    if sys.platform.startswith("win"):
        return '"Segoe UI", Arial'
    return '"DejaVu Sans", "Helvetica Neue", Arial'


def _default_mono_family() -> str:
    if sys.platform == "darwin":
        return 'Menlo, Monaco, "Courier New"'
    if sys.platform.startswith("win"):
        return 'Consolas, "Courier New"'
    return '"DejaVu Sans Mono", "Liberation Mono", Consolas'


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
    ui_family: str = field(default_factory=_default_ui_family)
    mono_family: str = field(default_factory=_default_mono_family)
    body_px: int = 12
    small_px: int = 11
    title_px: int = 13


@dataclass(frozen=True)
class ThemeTokens:
    colors: ColorTokens = field(default_factory=ColorTokens)
    spacing: SpacingTokens = field(default_factory=SpacingTokens)
    typography: TypographyTokens = field(default_factory=TypographyTokens)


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


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    text = str(value or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return (0, 0, 0)
    try:
        return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
    except Exception:
        return (0, 0, 0)


def _rgba(value: str, alpha: int) -> str:
    red, green, blue = _hex_to_rgb(value)
    alpha_i = max(0, min(255, int(alpha)))
    return f"rgba({red}, {green}, {blue}, {alpha_i})"


def _asset_uri(filename: str) -> str:
    asset_path = Path(__file__).resolve().parent / "assets" / filename
    return asset_path.as_posix()


def _arrow_asset_uris(theme_id: str | None) -> dict[str, str]:
    variant = "light" if is_dark_theme(theme_id) else "dark"
    return {
        "spin_up": _asset_uri(f"spin_up_{variant}.svg"),
        "spin_down": _asset_uri(f"spin_down_{variant}.svg"),
        "combo_down": _asset_uri(f"spin_down_{variant}.svg"),
    }


def _font_candidates(fonts: str) -> list[str]:
    candidates: list[str] = []
    for part in str(fonts or "").split(","):
        candidate = part.strip().strip('"').strip("'")
        if candidate:
            candidates.append(candidate)
    return candidates


def _build_ui_font(tokens: ThemeTokens):
    from PySide6.QtGui import QFont, QFontDatabase

    families = {str(name).casefold(): str(name) for name in QFontDatabase.families()}
    for candidate in _font_candidates(tokens.typography.ui_family):
        resolved = families.get(candidate.casefold())
        if resolved:
            font = QFont(resolved)
            font.setPointSize(tokens.typography.body_px)
            return font
    font = QFont()
    font.setPointSize(tokens.typography.body_px)
    return font


def build_palette(theme_id: str | None = None, tokens: ThemeTokens | None = None):
    """Build a Qt palette so native controls match the selected theme."""
    from PySide6.QtGui import QColor, QPalette

    t = tokens or tokens_for_theme(theme_id)
    c = t.colors

    def _qcolor(value: str) -> QColor:
        return QColor(str(value))

    window = _qcolor(c.background)
    surface = _qcolor(c.surface)
    surface_alt = _qcolor(c.surface_alt)
    border = _qcolor(c.border)
    border_strong = _qcolor(c.border_strong)
    text_primary = _qcolor(c.text_primary)
    text_muted = _qcolor(c.text_muted)
    accent = _qcolor(c.accent)
    info = _qcolor(c.info)
    disabled = _qcolor(c.disabled)
    white = QColor("#ffffff")

    palette = QPalette()
    for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
        palette.setColor(group, QPalette.ColorRole.Window, window)
        palette.setColor(group, QPalette.ColorRole.WindowText, text_primary)
        palette.setColor(group, QPalette.ColorRole.Base, surface)
        palette.setColor(group, QPalette.ColorRole.AlternateBase, surface_alt)
        palette.setColor(group, QPalette.ColorRole.ToolTipBase, surface)
        palette.setColor(group, QPalette.ColorRole.ToolTipText, text_primary)
        palette.setColor(group, QPalette.ColorRole.Text, text_primary)
        palette.setColor(group, QPalette.ColorRole.Button, surface)
        palette.setColor(group, QPalette.ColorRole.ButtonText, text_primary)
        palette.setColor(group, QPalette.ColorRole.BrightText, white)
        palette.setColor(group, QPalette.ColorRole.Highlight, accent)
        palette.setColor(group, QPalette.ColorRole.HighlightedText, white)
        palette.setColor(group, QPalette.ColorRole.Light, surface_alt)
        palette.setColor(group, QPalette.ColorRole.Midlight, border)
        palette.setColor(group, QPalette.ColorRole.Mid, border)
        palette.setColor(group, QPalette.ColorRole.Dark, border_strong)
        palette.setColor(group, QPalette.ColorRole.Shadow, border_strong)
        palette.setColor(group, QPalette.ColorRole.Link, info)
        palette.setColor(group, QPalette.ColorRole.LinkVisited, accent)
        palette.setColor(group, QPalette.ColorRole.PlaceholderText, text_muted)

    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Window, window)
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, disabled
    )
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, surface_alt)
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.AlternateBase, surface_alt
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.ToolTipBase, surface_alt
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.ToolTipText, disabled
    )
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, disabled)
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, surface_alt
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, disabled
    )
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.BrightText, white)
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Highlight, border)
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.HighlightedText, white
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Light, surface_alt
    )
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Midlight, border)
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Mid, border)
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Dark, border_strong
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Shadow, border_strong
    )
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Link, info)
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.LinkVisited, accent
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.PlaceholderText, disabled
    )
    return palette


def apply_theme_to_app(app, theme_id: str | None) -> str:
    """Apply Fusion style, palette, and stylesheet for the selected theme."""
    normalized = normalize_theme_id(theme_id)
    if app is None:
        return normalized
    tokens = tokens_for_theme(normalized)
    try:
        style_name = str(app.style().objectName() or "").strip().lower()
    except Exception:
        style_name = ""
    if style_name != "fusion":
        app.setStyle("Fusion")
    app.setFont(_build_ui_font(tokens))
    app.setPalette(build_palette(normalized, tokens))
    app.setStyleSheet(build_stylesheet(normalized, tokens))
    polisher = getattr(app, _WINDOW_SURFACE_POLISHER_ATTR, None)
    if polisher is None:
        polisher = _WindowSurfacePolisher(app)
        app.installEventFilter(polisher.filter)
        setattr(app, _WINDOW_SURFACE_POLISHER_ATTR, polisher)
    try:
        for widget in app.topLevelWidgets():
            if widget is not None and widget.isWindow():
                if widget.inherits("QDialog") or widget.inherits("QMessageBox"):
                    polish_window_surface(widget)
    except Exception:
        pass
    return normalized


def polish_window_surface(widget) -> None:
    """Force top-level windows/dialogs to paint the active theme background."""
    if widget is None:
        return
    try:
        from PySide6.QtCore import Qt
    except Exception:
        return
    widget.setProperty("windowSurface", True)
    widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    widget.setAutoFillBackground(True)
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


class _WindowSurfacePolisher:
    """Event filter that repaints top-level Qt dialogs with the active theme."""

    def __init__(self, app) -> None:
        from PySide6.QtCore import QObject

        class _Filter(QObject):
            def eventFilter(self, watched, event):  # type: ignore[override]
                try:
                    from PySide6.QtCore import QEvent
                    from PySide6.QtWidgets import QWidget
                except Exception:
                    return False
                if event.type() not in {
                    QEvent.Type.Show,
                    QEvent.Type.Polish,
                    QEvent.Type.PolishRequest,
                }:
                    return False
                if not isinstance(watched, QWidget) or not watched.isWindow():
                    return False
                if watched.inherits("QDialog") or watched.inherits("QMessageBox"):
                    polish_window_surface(watched)
                return False

        self.filter = _Filter(app)


def build_stylesheet(
    theme_id: str | None = None, tokens: ThemeTokens | None = None
) -> str:
    """Build application-wide QSS from semantic tokens."""
    normalized = normalize_theme_id(theme_id)
    t = tokens or tokens_for_theme(normalized)
    c = t.colors
    s = t.spacing
    f = t.typography
    icons = _arrow_asset_uris(normalized)
    running_tint = _rgba(c.accent, 44)
    waiting_tint = _rgba(c.info, 40)
    stopping_tint = _rgba(c.warning, 42)
    success_tint = _rgba(c.success, 42)
    warning_tint = _rgba(c.warning, 46)
    error_tint = _rgba(c.danger, 46)
    neutral_tint = _rgba(c.border_strong, 28)
    accent_border = _rgba(c.accent, 112)
    info_border = _rgba(c.info, 112)
    success_border = _rgba(c.success, 112)
    warning_border = _rgba(c.warning, 112)
    danger_border = _rgba(c.danger, 112)
    soft_surface = _rgba(c.surface, 232)
    return f"""
QMainWindow {{
    color: {c.text_primary};
    background-color: {c.background};
    font-family: {f.ui_family};
    font-size: {f.body_px}px;
}}

QDialog, QMessageBox {{
    color: {c.text_primary};
    background-color: {c.background};
    font-family: {f.ui_family};
    font-size: {f.body_px}px;
}}

QDialog[windowSurface="true"],
QMessageBox[windowSurface="true"],
QWidget[windowSurface="true"] {{
    background-color: {c.background};
}}

QDialogButtonBox {{
    background: transparent;
    border: none;
}}

QMessageBox {{
    border: 1px solid {c.border};
    border-radius: 12px;
}}

QMessageBox QWidget {{
    color: {c.text_primary};
    background-color: transparent;
}}

QMessageBox QLabel {{
    color: {c.text_primary};
    background-color: transparent;
}}

QMessageBox QLabel#qt_msgbox_label {{
    font-size: {f.body_px + 1}px;
    font-weight: 600;
}}

QMessageBox QLabel#qt_msgbox_informativelabel {{
    color: {c.text_secondary};
    font-size: {f.body_px}px;
    font-weight: 500;
}}

QMessageBox QLabel#qt_msgboxex_icon_label {{
    background-color: transparent;
}}

QMessageBox QFrame {{
    background-color: transparent;
    border: none;
}}

QMessageBox QTextEdit,
QMessageBox QPlainTextEdit {{
    color: {c.text_primary};
    background-color: {c.surface};
    border: 1px solid {c.border};
    border-radius: 8px;
    selection-background-color: {c.accent};
    selection-color: #ffffff;
}}

QMessageBox QPushButton {{
    min-width: 96px;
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
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 {neutral_tint},
        stop: 0.42 {c.surface_alt},
        stop: 1 {c.surface}
    );
    border-bottom: 1px solid {c.border};
}}

QFrame#headerBar[surfaceState="running"] {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 {running_tint},
        stop: 0.45 {c.surface_alt},
        stop: 1 {c.surface}
    );
    border-bottom: 1px solid {accent_border};
}}

QFrame#headerBar[surfaceState="waiting"] {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 {waiting_tint},
        stop: 0.45 {c.surface_alt},
        stop: 1 {c.surface}
    );
    border-bottom: 1px solid {info_border};
}}

QFrame#headerBar[surfaceState="stopping"] {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 {stopping_tint},
        stop: 0.45 {c.surface_alt},
        stop: 1 {c.surface}
    );
    border-bottom: 1px solid {warning_border};
}}

QFrame#headerBar[surfaceState="success"] {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 {success_tint},
        stop: 0.45 {c.surface_alt},
        stop: 1 {c.surface}
    );
    border-bottom: 1px solid {success_border};
}}

QFrame#headerBar[surfaceState="warning"],
QFrame#headerBar[surfaceState="infeasible"] {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 {warning_tint},
        stop: 0.45 {c.surface_alt},
        stop: 1 {c.surface}
    );
    border-bottom: 1px solid {warning_border};
}}

QFrame#headerBar[surfaceState="error"] {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 {error_tint},
        stop: 0.45 {c.surface_alt},
        stop: 1 {c.surface}
    );
    border-bottom: 1px solid {danger_border};
}}

QStatusBar {{
    background-color: {c.surface_alt};
    border-top: 1px solid {c.border};
    padding: 0px;
}}

QStatusBar::item {{
    border: none;
}}

QFrame#headerTitleBlock,
QFrame#headerSummaryStrip,
QFrame#headerUtilityGroup,
QFrame#statusSurface {{
    background: transparent;
    border: none;
}}

QFrame#statusSurface[surfaceState="running"] {{
    background-color: {running_tint};
}}

QFrame#statusSurface[surfaceState="waiting"] {{
    background-color: {waiting_tint};
}}

QFrame#statusSurface[surfaceState="stopping"] {{
    background-color: {stopping_tint};
}}

QFrame#statusSurface[surfaceState="success"] {{
    background-color: {success_tint};
}}

QFrame#statusSurface[surfaceState="warning"],
QFrame#statusSurface[surfaceState="infeasible"] {{
    background-color: {warning_tint};
}}

QFrame#statusSurface[surfaceState="error"] {{
    background-color: {error_tint};
}}

QFrame#testLabHeader {{
    background-color: {soft_surface};
    border: 1px solid {c.border};
    border-radius: 12px;
}}

QFrame#testLabHeader[runState="running"] {{
    background-color: {running_tint};
    border-color: {accent_border};
}}

QFrame#testLabHeader[runState="success"] {{
    background-color: {success_tint};
    border-color: {success_border};
}}

QFrame#testLabHeader[runState="warning"],
QFrame#testLabHeader[runState="stopped"] {{
    background-color: {warning_tint};
    border-color: {warning_border};
}}

QFrame#testLabHeader[runState="error"] {{
    background-color: {error_tint};
    border-color: {danger_border};
}}

QLabel#headerTitleLabel {{
    color: {c.text_primary};
    font-size: {f.title_px + 3}px;
    font-weight: 700;
}}

QLabel#headerSubtitleLabel {{
    color: {c.text_secondary};
    font-size: {f.small_px}px;
}}

QLabel[summaryPill="true"] {{
    color: {c.text_secondary};
    background-color: {soft_surface};
    border: 1px solid {c.border};
    border-radius: 10px;
    padding: 3px 8px;
    font-size: {f.small_px}px;
    font-weight: 500;
}}

QFrame#headerActionGroup {{
    background-color: {soft_surface};
    border: 1px solid {c.border};
    border-radius: 12px;
}}

QDialog#appInfoDialog {{
    background-color: {c.background};
}}

QFrame#appInfoHero {{
    background-color: {soft_surface};
    border: 1px solid {c.border};
    border-radius: 10px;
}}

QFrame#appInfoPanel {{
    background-color: {c.surface};
    border: 1px solid {c.border};
    border-radius: 10px;
}}

QFrame#appInfoRow {{
    background: transparent;
    border: none;
}}

QLabel#appInfoTitle {{
    color: {c.text_primary};
    font-size: {f.title_px + 3}px;
    font-weight: 700;
}}

QLabel#appInfoSectionTitle {{
    color: {c.text_primary};
    font-size: {f.body_px + 1}px;
    font-weight: 700;
}}

QLabel#appInfoSubtitle,
QLabel#appInfoNote {{
    color: {c.text_secondary};
    font-size: {f.body_px}px;
}}

QLabel#appInfoRowLabel {{
    color: {c.text_muted};
    font-size: {f.small_px}px;
    font-weight: 700;
}}

QLabel#appInfoRowValue {{
    color: {c.text_primary};
    font-size: {f.small_px}px;
}}

QFrame[metricCard="true"] {{
    background-color: {soft_surface};
    border: 1px solid {c.border};
    border-radius: 10px;
}}

QLabel[metricCaption="true"] {{
    color: {c.text_muted};
    font-size: {f.small_px}px;
    font-weight: 500;
}}

QLabel[metricValue="true"] {{
    color: {c.text_primary};
    font-size: {f.title_px + 1}px;
    font-weight: 600;
}}

QLabel[stateChip="true"] {{
    color: {c.text_secondary};
    background-color: {neutral_tint};
    border: 1px solid {c.border};
    border-radius: 12px;
    padding: 4px 10px;
    font-size: {f.small_px}px;
    font-weight: 700;
}}

QLabel[stateChip="true"][surfaceState="running"] {{
    color: {c.accent};
    background-color: {running_tint};
    border-color: {accent_border};
}}

QLabel[stateChip="true"][surfaceState="waiting"] {{
    color: {c.info};
    background-color: {waiting_tint};
    border-color: {info_border};
}}

QLabel[stateChip="true"][surfaceState="stopping"] {{
    color: {c.warning};
    background-color: {stopping_tint};
    border-color: {warning_border};
}}

QLabel[stateChip="true"][surfaceState="success"] {{
    color: {c.success};
    background-color: {success_tint};
    border-color: {success_border};
}}

QLabel[stateChip="true"][surfaceState="warning"],
QLabel[stateChip="true"][surfaceState="infeasible"] {{
    color: {c.warning};
    background-color: {warning_tint};
    border-color: {warning_border};
}}

QLabel[stateChip="true"][surfaceState="error"] {{
    color: {c.danger};
    background-color: {error_tint};
    border-color: {danger_border};
}}

QLabel#statusMessageLabel {{
    color: {c.text_primary};
    font-weight: 600;
}}

QLabel#statusDetailLabel {{
    color: {c.text_secondary};
    font-size: {f.small_px}px;
}}

QLabel#testLabStatusLabel {{
    color: {c.text_primary};
    font-size: {f.small_px}px;
    font-weight: 700;
}}

QProgressBar#statusProgress {{
    background-color: {c.surface};
    border: 1px solid {c.border};
    border-radius: 6px;
    min-height: 10px;
    max-height: 10px;
}}

QProgressBar#statusProgress::chunk {{
    background-color: {c.accent};
    border-radius: 6px;
}}

QProgressBar#statusProgress[surfaceState="waiting"]::chunk {{
    background-color: {c.info};
}}

QProgressBar#statusProgress[surfaceState="stopping"]::chunk {{
    background-color: {c.warning};
}}

QProgressBar#statusProgress[surfaceState="success"]::chunk {{
    background-color: {c.success};
}}

QProgressBar#statusProgress[surfaceState="warning"]::chunk,
QProgressBar#statusProgress[surfaceState="infeasible"]::chunk {{
    background-color: {c.warning};
}}

QProgressBar#statusProgress[surfaceState="error"]::chunk {{
    background-color: {c.danger};
}}

QProgressBar#testLabRunProgress {{
    background-color: {neutral_tint};
    border: none;
    border-radius: 2px;
    min-height: 4px;
    max-height: 4px;
}}

QProgressBar#testLabRunProgress::chunk {{
    background-color: {c.accent};
    border-radius: 2px;
}}

QProgressBar#testLabRunProgress[runState="success"]::chunk {{
    background-color: {c.success};
}}

QProgressBar#testLabRunProgress[runState="warning"]::chunk,
QProgressBar#testLabRunProgress[runState="stopped"]::chunk {{
    background-color: {c.warning};
}}

QProgressBar#testLabRunProgress[runState="error"]::chunk {{
    background-color: {c.danger};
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

QPushButton#headerInfoButton {{
    min-width: 54px;
    min-height: 30px;
    padding: 0px 12px;
    border-radius: 15px;
    border: 1px solid {c.border_strong};
    background-color: {c.surface_alt};
    color: {c.text_secondary};
    font-size: {f.small_px}px;
    font-weight: 700;
}}

QPushButton#headerInfoButton:hover {{
    background-color: {c.surface};
    border-color: {c.text_muted};
    color: {c.text_primary};
}}

QPushButton#headerInfoButton:pressed {{
    background-color: {soft_surface};
    border-color: {c.border_strong};
    color: {c.text_primary};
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

QPushButton[role="secondary"] {{
    background-color: {c.surface_alt};
    border-color: {c.border};
    color: {c.text_secondary};
    font-weight: 600;
}}

QPushButton[role="secondary"]:hover {{
    background-color: {c.surface};
    border-color: {c.text_muted};
    color: {c.text_primary};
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
    background-color: {c.surface};
    alternate-background-color: {c.surface_alt};
    border: 1px solid {c.border_strong};
    border-radius: 6px;
    padding: 2px 4px;
    selection-background-color: {c.accent};
    selection-color: #ffffff;
}}

QComboBox::drop-down {{
    background-color: transparent;
    border-left: 1px solid {c.border_strong};
    width: 18px;
}}

QComboBox::drop-down:hover {{
    border-left-color: {c.text_muted};
}}

QComboBox::down-arrow {{
    image: url("{icons["combo_down"]}");
    width: 10px;
    height: 10px;
}}

QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    background-color: transparent;
    border-left: 1px solid {c.border_strong};
    width: 16px;
}}

QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{
    border-left-color: {c.text_muted};
}}

QAbstractSpinBox::up-arrow {{
    image: url("{icons["spin_up"]}");
    width: 10px;
    height: 10px;
}}

QAbstractSpinBox::down-arrow {{
    image: url("{icons["spin_down"]}");
    width: 10px;
    height: 10px;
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

QTableWidget::item {{
    color: {c.text_primary};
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

QDialog#contextHelpDialog {{
    background-color: {c.background};
}}

QScrollArea#contextHelpScroll {{
    background-color: transparent;
    border: none;
}}

QWidget#contextHelpScrollBody {{
    background-color: transparent;
}}

QFrame[helpHero="true"] {{
    background-color: {c.surface_alt};
    border: 1px solid {c.border_strong};
}}

QFrame[helpSection="true"] {{
    background-color: {c.surface};
    border: 1px solid {c.border};
}}

QLabel[helpBadge="true"] {{
    background-color: {c.info};
    color: #ffffff;
    border-radius: 14px;
    font-size: {f.title_px}px;
    font-weight: 700;
}}

QLabel[helpTitle="true"] {{
    color: {c.text_primary};
    font-size: {f.title_px + 3}px;
    font-weight: 700;
}}

QLabel[helpIntro="true"] {{
    color: {c.text_secondary};
    font-size: {f.body_px}px;
    font-weight: 500;
}}

QLabel[helpSectionTitle="true"] {{
    color: {c.text_primary};
    font-size: {f.title_px}px;
    font-weight: 700;
}}

QLabel[helpBody="true"] {{
    color: {c.text_secondary};
    font-size: {f.body_px}px;
    font-weight: 500;
}}

QLabel[helpBodyStrong="true"] {{
    color: {c.text_primary};
    font-size: {f.body_px}px;
    font-weight: 600;
}}

QLabel[helpNote="true"] {{
    color: {c.text_muted};
    font-size: {f.small_px}px;
}}

QWidget[compactMode="true"] QGroupBox {{
    margin-top: 8px;
    padding: {s.sm}px;
}}

QWidget[compactMode="true"] QPushButton {{
    padding: {s.xs}px {s.md}px;
}}
"""
