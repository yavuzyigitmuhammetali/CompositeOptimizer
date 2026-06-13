from __future__ import annotations

import html
from typing import Any, Dict, List, Optional, Sequence

from PySide6.QtCore import (
    QEvent,
    QLocale,
    QObject,
    QSettings,
    QThread,
    QTimer,
    Qt,
    Signal,
    Slot,
)
from PySide6.QtGui import QBrush, QColor, QFont, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QBoxLayout,
    QDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from sst.locale_utils import build_locale_resolution
from sst.reporting import EditAuditDelta, evaluate_sst_edit_delta
from sst.ui.adaptive import ViewportClass, measure_viewport, vertical_split_sizes
from sst.ui.theme import polish_window_surface


class _EditAuditWorker(QObject):
    completed = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        *,
        baseline_grid: Sequence[Sequence[Any]],
        current_grid: Sequence[Sequence[Any]],
        panel_names: Sequence[str],
        materials: Optional[Dict[str, Any]],
        language: str,
        generation: int,
        baseline_report: Optional[Any] = None,
    ) -> None:
        super().__init__()
        self._baseline_grid = [[str(cell) for cell in row] for row in baseline_grid]
        self._current_grid = [[str(cell) for cell in row] for row in current_grid]
        self._panel_names = [str(name) for name in panel_names]
        self._materials = dict(materials or {})
        self._language = str(language)
        self._generation = int(generation)
        self._baseline_report = baseline_report

    @Slot()
    def run(self) -> None:
        try:
            delta = evaluate_sst_edit_delta(
                baseline_grid=self._baseline_grid,
                current_grid=self._current_grid,
                panel_names=self._panel_names,
                materials=self._materials,
                language=self._language,
                baseline_report=self._baseline_report,
            )
            self.completed.emit({"generation": self._generation, "delta": delta})
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()


class SolutionEditDialog(QDialog):
    def __init__(
        self,
        *,
        grid: Sequence[Sequence[Any]],
        panel_names: Sequence[str],
        materials: Optional[Dict[str, Any]] = None,
        entry_label: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._applying_theme_styles = False
        self._selection_status_level = "neutral"
        self._refresh_state_busy = False
        self._baseline_grid = [[str(cell) for cell in row] for row in grid]
        self._current_grid = [[str(cell) for cell in row] for row in grid]
        self._panel_names = [str(name) for name in panel_names]
        self._materials = dict(materials or {})
        self._entry_label = str(entry_label or "")
        self._selection_mode = "row"
        self._pending_selection: Optional[Dict[str, int | str]] = None
        self._active_finding_focus: Optional[Dict[str, Any]] = None
        self._last_audit_delta: Optional[EditAuditDelta] = None
        self._audit_timer = QTimer(self)
        self._audit_timer.setSingleShot(True)
        self._audit_timer.timeout.connect(self._start_audit)
        self._audit_generation = 0
        self._active_generation = 0
        self._pending_audit_after_finish = False
        self._audit_thread: Optional[QThread] = None
        self._audit_worker: Optional[_EditAuditWorker] = None
        self._baseline_report_cache: Optional[Any] = None
        self._baseline_report_cache_language: Optional[str] = None
        self._save_mode: Optional[str] = None
        self._table_metrics_dirty = True

        self._top_row_layout: Optional[QBoxLayout] = None
        self._status_row_layout: Optional[QBoxLayout] = None
        self._footer_layout: Optional[QBoxLayout] = None
        self._main_splitter: Optional[QSplitter] = None
        self._audit_splitter: Optional[QSplitter] = None
        self._overview_scroll: Optional[QScrollArea] = None
        self._mode_toggle_container: Optional[QFrame] = None
        self._summary_group: Optional[QGroupBox] = None
        self._cards_group: Optional[QGroupBox] = None
        self._grid_container: Optional[QWidget] = None
        self._right_panel: Optional[QWidget] = None

        self._title_label: Optional[QLabel] = None
        self._instructions_label: Optional[QLabel] = None
        self._selection_status_label: Optional[QLabel] = None
        self._refresh_state_label: Optional[QLabel] = None
        self._mode_buttons: Dict[str, QToolButton] = {}
        self._table: Optional[QTableWidget] = None
        self._summary_label: Optional[QLabel] = None
        self._summary_badges_container: Optional[QWidget] = None
        self._summary_badges_layout: Optional[QHBoxLayout] = None
        self._cards_host: Optional[QWidget] = None
        self._cards_layout: Optional[QVBoxLayout] = None
        self._changes_browser: Optional[QTextBrowser] = None
        self._findings_splitter: Optional[QSplitter] = None
        self._findings_tree: Optional[QTreeWidget] = None
        self._finding_detail_browser: Optional[QTextBrowser] = None
        self._replace_button: Optional[QPushButton] = None
        self._save_variant_button: Optional[QPushButton] = None
        self._reset_button: Optional[QPushButton] = None
        self._cancel_button: Optional[QPushButton] = None
        self._tabs: Optional[QTabWidget] = None
        self._finding_pressed_was_selected = False
        self._finding_pressed_item_id: Optional[int] = None

        polish_window_surface(self)
        self._setup_ui()
        self._render_grid()
        self._schedule_audit(delay_ms=0)

    def _setup_ui(self) -> None:
        self.setObjectName("solutionEditDialog")
        self.setSizeGripEnabled(True)
        self.resize(1120, 760)
        self.setMinimumSize(720, 540)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        top_row = QHBoxLayout()
        self._top_row_layout = top_row
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)
        self._title_label = QLabel()
        self._title_label.setProperty("variant", "value")
        self._title_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        top_row.addWidget(self._title_label, 1)

        mode_toggle = QFrame()
        mode_toggle.setObjectName("modeToggleContainer")
        mode_toggle.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._mode_toggle_container = mode_toggle
        mode_layout = QHBoxLayout(mode_toggle)
        mode_layout.setContentsMargins(4, 4, 4, 4)
        mode_layout.setSpacing(4)
        for mode, _label in (("cell", "Cell"), ("row", "Row"), ("column", "Column")):
            button = QToolButton()
            button.setCheckable(True)
            button.setAutoRaise(False)
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            button.clicked.connect(
                lambda checked=False, value=mode: self._on_mode_selected(value)
            )
            self._mode_buttons[mode] = button
            mode_layout.addWidget(button)
        top_row.addWidget(
            mode_toggle, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight
        )
        root.addLayout(top_row)

        self._instructions_label = QLabel()
        self._instructions_label.setWordWrap(True)
        self._instructions_label.setProperty("variant", "muted")
        self._instructions_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        root.addWidget(self._instructions_label)

        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_splitter.setChildrenCollapsible(False)
        main_splitter.setHandleWidth(10)
        self._main_splitter = main_splitter
        root.addWidget(main_splitter, 1)

        grid_container = QWidget()
        self._grid_container = grid_container
        grid_layout = QVBoxLayout(grid_container)
        grid_layout.setContentsMargins(0, 0, 0, 0)
        grid_layout.setSpacing(0)

        table = QTableWidget(len(self._current_grid), len(self._panel_names))
        compact_font = QFont(table.font())
        if compact_font.pointSize() > 0:
            compact_font.setPointSize(max(9, compact_font.pointSize() - 1))
        table.setFont(compact_font)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSizePolicy(
            QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Expanding
        )
        table.setAlternatingRowColors(False)
        table.setWordWrap(False)
        table.setCornerButtonEnabled(False)
        table.setShowGrid(True)
        table.horizontalHeader().setSectionsClickable(True)
        table.verticalHeader().setSectionsClickable(True)
        table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        table.verticalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        table.horizontalHeader().setStretchLastSection(False)
        table.horizontalHeader().setMinimumSectionSize(40)
        table.verticalHeader().setMinimumSectionSize(20)
        table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        table.horizontalHeader().sectionClicked.connect(self._on_column_header_clicked)
        table.verticalHeader().sectionClicked.connect(self._on_row_header_clicked)
        table.cellClicked.connect(self._on_cell_clicked)
        self._table = table
        grid_layout.addWidget(table, 1)
        main_splitter.addWidget(grid_container)

        right_panel = QWidget()
        self._right_panel = right_panel
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)
        main_splitter.addWidget(right_panel)

        status_row = QHBoxLayout()
        self._status_row_layout = status_row
        status_row.setContentsMargins(0, 0, 0, 0)
        status_row.setSpacing(6)
        self._selection_status_label = QLabel("")
        self._selection_status_label.setWordWrap(True)
        self._selection_status_label.setProperty("variant", "muted")
        self._selection_status_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        status_row.addWidget(self._selection_status_label, 1)
        self._refresh_state_label = QLabel("")
        self._refresh_state_label.setProperty("variant", "muted")
        self._refresh_state_label.setWordWrap(True)
        self._refresh_state_label.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred
        )
        status_row.addWidget(
            self._refresh_state_label,
            0,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
        )
        right_layout.addLayout(status_row)

        audit_splitter = QSplitter(Qt.Orientation.Vertical)
        audit_splitter.setChildrenCollapsible(False)
        audit_splitter.setHandleWidth(10)
        self._audit_splitter = audit_splitter
        right_layout.addWidget(audit_splitter, 1)

        overview_scroll = QScrollArea()
        overview_scroll.setWidgetResizable(True)
        overview_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        overview_scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._overview_scroll = overview_scroll
        overview_body = QWidget()
        overview_layout = QVBoxLayout(overview_body)
        overview_layout.setContentsMargins(0, 0, 0, 0)
        overview_layout.setSpacing(8)

        summary_group = QGroupBox()
        self._summary_group = summary_group
        summary_layout = QVBoxLayout(summary_group)
        summary_layout.setContentsMargins(8, 8, 8, 8)
        summary_layout.setSpacing(6)
        self._summary_label = QLabel("")
        self._summary_label.setWordWrap(True)
        summary_layout.addWidget(self._summary_label)
        self._summary_badges_container = QWidget()
        self._summary_badges_layout = QBoxLayout(
            QBoxLayout.Direction.LeftToRight, self._summary_badges_container
        )
        self._summary_badges_layout.setContentsMargins(0, 0, 0, 0)
        self._summary_badges_layout.setSpacing(4)
        summary_layout.addWidget(self._summary_badges_container)
        overview_layout.addWidget(summary_group)

        cards_group = QGroupBox()
        self._cards_group = cards_group
        cards_layout = QVBoxLayout(cards_group)
        cards_layout.setContentsMargins(8, 8, 8, 8)
        cards_layout.setSpacing(6)
        cards_host = QWidget()
        cards_host_layout = QVBoxLayout(cards_host)
        cards_host_layout.setContentsMargins(0, 0, 0, 0)
        cards_host_layout.setSpacing(6)
        cards_layout.addWidget(cards_host)
        self._cards_host = cards_host
        self._cards_layout = cards_host_layout
        overview_layout.addWidget(cards_group, 1)
        overview_layout.addStretch(1)
        overview_scroll.setWidget(overview_body)
        audit_splitter.addWidget(overview_scroll)

        tabs = QTabWidget()
        self._tabs = tabs
        tabs.setDocumentMode(True)
        tabs.setUsesScrollButtons(True)
        changes_browser = QTextBrowser()
        changes_browser.setOpenExternalLinks(False)
        changes_browser.setReadOnly(True)
        changes_browser.document().setDefaultFont(self.font())
        self._changes_browser = changes_browser
        tabs.addTab(changes_browser, "")

        findings_panel = QWidget()
        findings_layout = QHBoxLayout(findings_panel)
        findings_layout.setContentsMargins(0, 0, 0, 0)
        findings_layout.setSpacing(8)

        findings_splitter = QSplitter(Qt.Orientation.Horizontal)
        findings_splitter.setChildrenCollapsible(False)
        findings_splitter.setHandleWidth(8)
        self._findings_splitter = findings_splitter
        findings_layout.addWidget(findings_splitter, 1)

        findings_tree = QTreeWidget()
        findings_tree.setRootIsDecorated(False)
        findings_tree.setAlternatingRowColors(True)
        findings_tree.setUniformRowHeights(True)
        findings_tree.setWordWrap(False)
        findings_tree.setTextElideMode(Qt.TextElideMode.ElideRight)
        findings_tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        findings_tree.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        findings_tree.header().setStretchLastSection(False)
        findings_tree.header().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        findings_tree.header().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        findings_tree.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        findings_tree.header().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        findings_tree.viewport().installEventFilter(self)
        findings_tree.itemSelectionChanged.connect(self._on_findings_selection_changed)
        findings_splitter.addWidget(findings_tree)
        self._findings_tree = findings_tree

        finding_detail_browser = QTextBrowser()
        finding_detail_browser.setReadOnly(True)
        finding_detail_browser.setOpenExternalLinks(False)
        finding_detail_browser.document().setDefaultFont(self.font())
        self._finding_detail_browser = finding_detail_browser
        findings_splitter.addWidget(finding_detail_browser)
        findings_splitter.setStretchFactor(0, 3)
        findings_splitter.setStretchFactor(1, 2)
        tabs.addTab(findings_panel, "")
        audit_splitter.addWidget(tabs)

        footer = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._footer_layout = footer
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(6)
        self._replace_button = QPushButton()
        self._replace_button.clicked.connect(self._on_replace_clicked)
        footer.addWidget(self._replace_button)
        self._save_variant_button = QPushButton()
        self._save_variant_button.clicked.connect(self._on_save_variant_clicked)
        footer.addWidget(self._save_variant_button)
        self._reset_button = QPushButton()
        self._reset_button.clicked.connect(self._on_reset_clicked)
        footer.addWidget(self._reset_button)
        self._cancel_button = QPushButton()
        self._cancel_button.clicked.connect(self.reject)
        footer.addWidget(self._cancel_button)
        root.addLayout(footer)

        main_splitter.setStretchFactor(0, 0)
        main_splitter.setStretchFactor(1, 1)
        audit_splitter.setStretchFactor(0, 3)
        audit_splitter.setStretchFactor(1, 2)

        self._on_mode_selected("row")
        self.retranslate_ui()
        self._apply_theme_styles()
        self._apply_workspace_layout(force=True)

    @staticmethod
    def _relative_luminance(color: QColor) -> float:
        def _channel(value: int) -> float:
            normalized = max(0.0, min(1.0, float(value) / 255.0))
            if normalized <= 0.03928:
                return normalized / 12.92
            return ((normalized + 0.055) / 1.055) ** 2.4

        red = _channel(color.red())
        green = _channel(color.green())
        blue = _channel(color.blue())
        return (0.2126 * red) + (0.7152 * green) + (0.0722 * blue)

    @classmethod
    def _contrast_ratio(cls, left: QColor, right: QColor) -> float:
        first = cls._relative_luminance(left)
        second = cls._relative_luminance(right)
        lighter = max(first, second)
        darker = min(first, second)
        return (lighter + 0.05) / (darker + 0.05)

    @staticmethod
    def _mix_colors(first: QColor, second: QColor, ratio: float) -> QColor:
        weight = max(0.0, min(1.0, float(ratio)))
        inv = 1.0 - weight
        return QColor(
            int((first.red() * inv) + (second.red() * weight)),
            int((first.green() * inv) + (second.green() * weight)),
            int((first.blue() * inv) + (second.blue() * weight)),
        )

    @classmethod
    def _best_contrast_color(
        cls, background: QColor, candidates: Sequence[QColor]
    ) -> QColor:
        return max(
            candidates, key=lambda candidate: cls._contrast_ratio(background, candidate)
        )

    def _angle_cell_palette(self, value: str) -> Dict[str, QColor]:
        if self._table is None:
            palette = self.palette()
        else:
            palette = self._table.palette()
        text = palette.color(QPalette.ColorRole.Text)
        seeds = {
            "0": QColor("#ef4444"),
            "90": QColor("#2563eb"),
            "+45": QColor("#f97316"),
            "-45": QColor("#16a34a"),
            "DROP": QColor("#64748b"),
        }
        seed = seeds.get(str(value).upper(), QColor("#94a3b8"))
        background = QColor(seed)
        foreground = self._best_contrast_color(
            background,
            [text, QColor("#0f172a"), QColor("#f8fafc")],
        )
        line_seed = self._best_contrast_color(
            background, [QColor("#0f172a"), QColor("#f8fafc")]
        )
        line = self._mix_colors(seed, line_seed, 0.22)
        return {"bg": background, "fg": foreground, "border": line}

    def _severity_palette(self, severity: str) -> Dict[str, QColor]:
        if self._table is None:
            palette = self.palette()
        else:
            palette = self._table.palette()
        window = palette.color(QPalette.ColorRole.Window)
        text = palette.color(QPalette.ColorRole.WindowText)
        seeds = {
            "critical": QColor("#ef4444"),
            "warning": QColor("#f59e0b"),
            "info": QColor("#38bdf8"),
        }
        seed = seeds.get(str(severity).lower(), QColor("#94a3b8"))
        bg = self._mix_colors(
            window, seed, 0.22 if self._relative_luminance(window) >= 0.35 else 0.34
        )
        fg = self._best_contrast_color(bg, [text, QColor("#0f172a"), QColor("#f8fafc")])
        border = self._mix_colors(seed, fg, 0.24)
        return {"bg": bg, "fg": fg, "border": border}

    def _apply_theme_styles(self) -> None:
        if self._applying_theme_styles:
            return
        self._applying_theme_styles = True
        palette = self.palette()
        window = palette.color(QPalette.ColorRole.Window)
        base = palette.color(QPalette.ColorRole.Base)
        alt = palette.color(QPalette.ColorRole.AlternateBase)
        text = palette.color(QPalette.ColorRole.WindowText)
        button = palette.color(QPalette.ColorRole.Button)
        button_text = palette.color(QPalette.ColorRole.ButtonText)
        border = palette.color(QPalette.ColorRole.Mid)
        highlight = palette.color(QPalette.ColorRole.Highlight)
        highlighted_text = palette.color(QPalette.ColorRole.HighlightedText)
        panel = self._mix_colors(
            window, base, 0.52 if self._relative_luminance(window) >= 0.35 else 0.28
        )
        panel_alt = self._mix_colors(panel, alt, 0.58)
        strong_border = self._mix_colors(border, text, 0.18)
        muted_text = self._mix_colors(text, window, 0.40)
        hover = self._mix_colors(button, highlight, 0.18)
        active = self._mix_colors(button, highlight, 0.34)

        try:
            self.setStyleSheet(
                f"""
                QDialog#solutionEditDialog {{
                    background: {window.name()};
                    color: {text.name()};
                }}
                QFrame#modeToggleContainer {{
                    border: 1px solid {border.name()};
                    border-radius: 12px;
                    background: {panel.name()};
                }}
                QGroupBox {{
                    margin-top: 10px;
                    padding-top: 6px;
                    border: 1px solid {border.name()};
                    border-radius: 12px;
                    background: {panel.name()};
                    color: {text.name()};
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: 10px;
                    padding: 0 6px;
                    color: {muted_text.name()};
                    background: {window.name()};
                }}
                QTabWidget::pane, QTableWidget, QTreeWidget, QTextBrowser {{
                    border: 1px solid {strong_border.name()};
                    border-radius: 12px;
                    background: {base.name()};
                    color: {text.name()};
                    selection-background-color: {highlight.name()};
                    selection-color: {highlighted_text.name()};
                }}
                QHeaderView::section {{
                    background: {panel_alt.name()};
                    color: {text.name()};
                    border: 0;
                    border-right: 1px solid {border.name()};
                    border-bottom: 1px solid {border.name()};
                    padding: 4px 6px;
                }}
                QTabBar::tab {{
                    background: {panel_alt.name()};
                    color: {muted_text.name()};
                    border: 1px solid {border.name()};
                    border-bottom: 0;
                    border-top-left-radius: 10px;
                    border-top-right-radius: 10px;
                    padding: 5px 10px;
                    margin-right: 4px;
                }}
                QTabBar::tab:selected {{
                    background: {base.name()};
                    color: {text.name()};
                    border-color: {strong_border.name()};
                }}
                QScrollArea {{
                    border: 0;
                    background: transparent;
                }}
                QToolButton, QPushButton {{
                    min-height: 28px;
                    padding: 4px 10px;
                    border-radius: 10px;
                    border: 1px solid {border.name()};
                    background: {button.name()};
                    color: {button_text.name()};
                }}
                QToolButton:hover, QPushButton:hover {{
                    background: {hover.name()};
                    border-color: {strong_border.name()};
                }}
                QToolButton:checked {{
                    background: {active.name()};
                    color: {highlighted_text.name()};
                    border-color: {highlight.name()};
                    font-weight: 600;
                }}
                QPushButton:disabled, QToolButton:disabled {{
                    color: {muted_text.name()};
                    background: {panel_alt.name()};
                    border-color: {border.name()};
                }}
                """
            )
        finally:
            self._applying_theme_styles = False

    def _table_width_hint(self) -> int:
        if self._table is None:
            return 360
        width = self._table.verticalHeader().width() + self._table.frameWidth() * 2 + 24
        for column in range(self._table.columnCount()):
            width += self._table.columnWidth(column)
        if self._table.verticalScrollBar().isVisible():
            width += self._table.verticalScrollBar().sizeHint().width()
        return max(220, width)

    def _apply_workspace_layout(self, *, force: bool = False) -> None:
        del force
        if (
            self._main_splitter is None
            or self._audit_splitter is None
            or self._top_row_layout is None
            or self._status_row_layout is None
            or self._footer_layout is None
        ):
            return

        metrics = measure_viewport(self)
        is_small = metrics.viewport == ViewportClass.SMALL
        is_medium = metrics.viewport == ViewportClass.MEDIUM
        width_px = int(metrics.width_px)
        height_px = int(metrics.height_px)

        self._top_row_layout.setDirection(
            QBoxLayout.Direction.TopToBottom
            if is_small
            else QBoxLayout.Direction.LeftToRight
        )
        self._status_row_layout.setDirection(
            QBoxLayout.Direction.TopToBottom
            if is_small
            else QBoxLayout.Direction.LeftToRight
        )
        self._footer_layout.setDirection(QBoxLayout.Direction.LeftToRight)
        self._footer_layout.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom
        )

        for button in (
            self._replace_button,
            self._save_variant_button,
            self._reset_button,
            self._cancel_button,
        ):
            if button is None:
                continue
            button.setMaximumWidth(130)
            button.setSizePolicy(
                QSizePolicy.Policy.Fixed,
                QSizePolicy.Policy.Fixed,
            )

        if self._summary_badges_layout is not None:
            self._summary_badges_layout.setDirection(
                QBoxLayout.Direction.TopToBottom
                if is_small
                else QBoxLayout.Direction.LeftToRight
            )

        if self._mode_toggle_container is not None:
            self._mode_toggle_container.setMaximumWidth(260)

        if self._findings_splitter is not None:
            if is_small:
                self._findings_splitter.setOrientation(Qt.Orientation.Vertical)
                top = max(180, int(height_px * 0.48))
                bottom = max(150, height_px - top)
                self._findings_splitter.setSizes([top, bottom])
            else:
                self._findings_splitter.setOrientation(Qt.Orientation.Horizontal)
                left = max(320, int(width_px * 0.36))
                right = max(220, int(width_px * 0.22))
                self._findings_splitter.setSizes([left, right])

        self._main_splitter.setOrientation(Qt.Orientation.Horizontal)
        if is_small:
            left = min(
                max(self._table_width_hint(), 220), max(260, int(width_px * 0.42))
            )
            right = max(300, width_px - left)
            self._main_splitter.setSizes([left, right])
            self._audit_splitter.setSizes(vertical_split_sizes(metrics))
        else:
            left_ratio = 0.34 if is_medium else 0.30
            left = min(
                max(self._table_width_hint(), 240), max(320, int(width_px * left_ratio))
            )
            right = max(320, width_px - left)
            self._main_splitter.setSizes([left, right])
            top = max(380, int(height_px * 0.62))
            bottom = max(220, height_px - top)
            self._audit_splitter.setSizes([top, bottom])

    def _set_selection_status(self, message: str, *, level: str = "neutral") -> None:
        if self._selection_status_label is None:
            return
        self._selection_status_level = str(level)
        palette = self._severity_palette("info" if level == "neutral" else level)
        self._selection_status_label.setText(str(message))
        self._selection_status_label.setStyleSheet(
            "padding: 6px 8px; border-radius: 8px; "
            f"background: {palette['bg'].name()}; color: {palette['fg'].name()}; "
            f"border: 1px solid {palette['border'].name()};"
        )

    def _set_refresh_state(self, message: str, *, busy: bool) -> None:
        if self._refresh_state_label is None:
            return
        self._refresh_state_busy = bool(busy)
        self._refresh_state_label.setText(str(message))
        self._refresh_state_label.setVisible(bool(message))
        if busy:
            palette = self._severity_palette("info")
            self._refresh_state_label.setStyleSheet(
                f"color: {palette['fg'].name()}; padding:4px 8px; border-radius:8px; "
                f"background:{palette['bg'].name()}; border:1px solid {palette['border'].name()};"
            )
        else:
            self._refresh_state_label.setStyleSheet("")

    def _resolve_language(self) -> str:
        configured = str(QSettings().value("ui/language", "system") or "system")
        locale_name = str(QLocale.system().name() or "")
        return build_locale_resolution(configured, system_locale=locale_name).ui_locale

    def _header_labels(self) -> List[str]:
        return [str(name) for name in self._panel_names]

    def _normalize_finding_focus_payload(
        self, payload: Optional[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        if not isinstance(payload, dict):
            return None
        cells: List[tuple[int, int]] = []
        for cell in payload.get("cells") or []:
            if not isinstance(cell, dict):
                continue
            try:
                row = int(cell.get("row", -1))
                panel = int(cell.get("panel", -1))
            except Exception:
                continue
            if row < 0 or panel < 0:
                continue
            cells.append((row, panel))
        panels: List[int] = []
        for panel in payload.get("panels") or []:
            try:
                panel_idx = int(panel)
            except Exception:
                continue
            if panel_idx >= 0:
                panels.append(panel_idx)
        return {
            "rule_id": str(payload.get("rule_id", "")),
            "title": str(payload.get("title", "")),
            "message": str(payload.get("message", "")),
            "severity": str(payload.get("severity", "info")).lower(),
            "cells": sorted(set(cells)),
            "panels": sorted(set(panels)),
        }

    def _finding_focus_targets(self) -> Optional[Dict[str, Any]]:
        focus = self._active_finding_focus
        if not isinstance(focus, dict):
            return None
        rows_total = len(self._current_grid)
        cols_total = len(self._panel_names)
        cells = {
            (int(row), int(panel))
            for row, panel in focus.get("cells") or []
            if 0 <= int(row) < rows_total and 0 <= int(panel) < cols_total
        }
        columns = {
            int(panel)
            for panel in focus.get("panels") or []
            if 0 <= int(panel) < cols_total
        }
        row_targets: set[int] = set()
        column_targets: set[int] = set()
        unique_rows = {row for row, _ in cells}
        if len(unique_rows) == 1 and len(cells) >= 3:
            row_targets = set(unique_rows)
            cells = set()
        elif not cells and columns:
            column_targets = set(columns)
        return {
            "severity": str(focus.get("severity", "info")).lower(),
            "cells": cells,
            "rows": row_targets,
            "columns": column_targets,
        }

    def _is_focus_target(
        self, *, row: int, column: int, focus_targets: Dict[str, Any]
    ) -> bool:
        if (row, column) in set(focus_targets.get("cells") or set()):
            return True
        if row in set(focus_targets.get("rows") or set()):
            return True
        if column in set(focus_targets.get("columns") or set()):
            return True
        return False

    def _dim_cell_palette(self, palette_map: Dict[str, QColor]) -> Dict[str, QColor]:
        if self._table is None:
            palette = self.palette()
        else:
            palette = self._table.palette()
        base = palette.color(QPalette.ColorRole.Base)
        alt = palette.color(QPalette.ColorRole.AlternateBase)
        text = palette.color(QPalette.ColorRole.Text)
        dim_seed = self._mix_colors(base, alt, 0.42)
        background = self._mix_colors(
            palette_map["bg"],
            dim_seed,
            0.74 if self._relative_luminance(base) >= 0.35 else 0.62,
        )
        foreground = self._best_contrast_color(
            background,
            [text, QColor("#0f172a"), QColor("#f8fafc")],
        )
        border = self._mix_colors(palette_map["border"], dim_seed, 0.66)
        return {"bg": background, "fg": foreground, "border": border}

    def _set_finding_detail_payload(self, payload: Optional[Dict[str, Any]]) -> None:
        if self._finding_detail_browser is None:
            return
        if not isinstance(payload, dict):
            self._finding_detail_browser.setHtml(
                "<p><strong>{title}</strong></p><p>{message}</p>".format(
                    title=html.escape(self.tr("Finding Details")),
                    message=html.escape(
                        self.tr(
                            "Select a finding to inspect its full message and scope."
                        )
                    ),
                )
            )
            return
        rule_label = str(
            payload.get("display_name")
            or payload.get("rule_label")
            or payload.get("rule_id")
            or "-"
        )
        severity = str(payload.get("severity", "")).upper() or "-"
        title = str(payload.get("title", "")).strip()
        message = str(payload.get("message", "")).strip()
        cells_text = str(payload.get("cells_text", "")).strip() or "-"
        parts = [
            f"<p><strong>{html.escape(self.tr('Finding Details'))}</strong></p>",
            f"<p><strong>{html.escape(self.tr('Rule'))}:</strong> {html.escape(rule_label)}</p>",
            f"<p><strong>{html.escape(self.tr('Severity'))}:</strong> {html.escape(severity)}</p>",
        ]
        if title:
            parts.append(
                f"<p><strong>{html.escape(self.tr('Title'))}:</strong> {html.escape(title)}</p>"
            )
        parts.append(
            f"<p><strong>{html.escape(self.tr('Cells'))}:</strong> {html.escape(cells_text)}</p>"
        )
        parts.append(
            f"<p><strong>{html.escape(self.tr('Message'))}:</strong><br>{html.escape(message or '-')}</p>"
        )
        self._finding_detail_browser.setHtml("".join(parts))

    def _update_table_metrics(self, *, force: bool = False) -> None:
        if self._table is None or (not force and not self._table_metrics_dirty):
            return
        table = self._table
        text_metrics = table.fontMetrics()
        header_metrics = table.horizontalHeader().fontMetrics()
        cell_candidates = ("DROP", "+45", "-45", "90", "0")
        base_cell_width = (
            max(text_metrics.horizontalAdvance(value) for value in cell_candidates) + 18
        )
        base_cell_width = min(max(base_cell_width, 48), 76)
        row_height = max(22, min(30, text_metrics.height() + 8))
        table.horizontalHeader().setMinimumSectionSize(base_cell_width)
        table.verticalHeader().setDefaultSectionSize(row_height)
        for column, label in enumerate(self._header_labels()):
            header_width = header_metrics.horizontalAdvance(str(label)) + 22
            table.setColumnWidth(column, min(max(base_cell_width, header_width), 96))
        for row in range(table.rowCount()):
            table.setRowHeight(row, row_height)
        self._table_metrics_dirty = False

    def _update_findings_columns(self) -> None:
        if self._findings_tree is None:
            return
        tree = self._findings_tree
        metrics = tree.fontMetrics()
        header_metrics = tree.header().fontMetrics()
        rule_width = max(
            header_metrics.horizontalAdvance(self.tr("Rule")) + 18,
            metrics.horizontalAdvance(self.tr("Validation")) + 26,
            150,
        )
        severity_width = max(
            header_metrics.horizontalAdvance(self.tr("Severity")) + 18,
            metrics.horizontalAdvance("CRITICAL") + 24,
            100,
        )
        cells_width = max(
            header_metrics.horizontalAdvance(self.tr("Cells")) + 18,
            metrics.horizontalAdvance("R88/P88, R88/P88") + 24,
            150,
        )
        tree.setColumnWidth(0, min(rule_width, 240))
        tree.setColumnWidth(1, min(severity_width, 120))
        tree.setColumnWidth(3, min(cells_width, 180))

    def _render_grid(self) -> None:
        if self._table is None:
            return
        rows = len(self._current_grid)
        cols = len(self._panel_names)
        self._table.blockSignals(True)
        self._table.setUpdatesEnabled(False)
        try:
            self._table.setRowCount(rows)
            self._table.setColumnCount(cols)
            self._table.setHorizontalHeaderLabels(self._header_labels())
            self._table.setVerticalHeaderLabels(
                [str(index + 1) for index in range(rows)]
            )
            pending = dict(self._pending_selection or {})
            focus_targets = self._finding_focus_targets()
            for row in range(rows):
                for col in range(cols):
                    value = str(self._current_grid[row][col])
                    item = self._table.item(row, col)
                    if item is None:
                        item = QTableWidgetItem()
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                        self._table.setItem(row, col, item)
                    item.setText(value)
                    item_font = item.font()
                    item_font.setBold(False)
                    item.setFont(item_font)

                    angle_palette = self._angle_cell_palette(value)
                    background = angle_palette["bg"]
                    foreground = angle_palette["fg"]
                    border_color = angle_palette["border"]

                    if focus_targets is not None and not self._is_focus_target(
                        row=row, column=col, focus_targets=focus_targets
                    ):
                        dimmed = self._dim_cell_palette(angle_palette)
                        background = dimmed["bg"]
                        foreground = dimmed["fg"]
                        border_color = dimmed["border"]

                    if pending:
                        pending_kind = str(pending.get("kind"))
                        is_pending = False
                        if pending_kind == "cell":
                            is_pending = row == int(
                                pending.get("row", -1)
                            ) and col == int(pending.get("col", -1))
                        elif pending_kind == "row":
                            is_pending = row == int(pending.get("index", -1))
                        elif pending_kind == "column":
                            is_pending = col == int(pending.get("index", -1))
                        if is_pending:
                            accent = self.palette().color(QPalette.ColorRole.Highlight)
                            background = self._mix_colors(background, accent, 0.42)
                            foreground = self._best_contrast_color(
                                background,
                                [
                                    foreground,
                                    self.palette().color(
                                        QPalette.ColorRole.HighlightedText
                                    ),
                                ],
                            )
                            border_color = accent
                            item_font.setBold(True)
                            item.setFont(item_font)

                    item.setBackground(background)
                    item.setForeground(QBrush(foreground))
                    item.setData(Qt.ItemDataRole.UserRole, border_color.name())
            self._update_table_metrics()
        finally:
            self._table.setUpdatesEnabled(True)
            self._table.blockSignals(False)

    def _on_mode_selected(self, mode: str) -> None:
        self._selection_mode = str(mode)
        self._pending_selection = None
        for key, button in self._mode_buttons.items():
            button.blockSignals(True)
            button.setChecked(key == self._selection_mode)
            button.blockSignals(False)
        self._render_grid()
        if self._selection_mode == "cell":
            self._set_selection_status(
                self.tr("Select two cells to swap them."), level="neutral"
            )
        elif self._selection_mode == "row":
            self._set_selection_status(
                self.tr("Select two row headers to swap full rows."), level="neutral"
            )
        else:
            self._set_selection_status(
                self.tr("Select two column headers to swap full columns."),
                level="neutral",
            )

    def _on_cell_clicked(self, row: int, column: int) -> None:
        if self._selection_mode != "cell":
            self._set_selection_status(
                self.tr("Cell clicks are only active in Cell mode."), level="warning"
            )
            return
        self._handle_selection({"kind": "cell", "row": int(row), "col": int(column)})

    def _on_row_header_clicked(self, row: int) -> None:
        if self._selection_mode != "row":
            self._set_selection_status(
                self.tr("Row selection is only active in Row mode."), level="warning"
            )
            return
        self._handle_selection({"kind": "row", "index": int(row)})

    def _on_column_header_clicked(self, column: int) -> None:
        if self._selection_mode != "column":
            self._set_selection_status(
                self.tr("Column selection is only active in Column mode."),
                level="warning",
            )
            return
        self._handle_selection({"kind": "column", "index": int(column)})

    def _handle_selection(self, selection: Dict[str, int | str]) -> None:
        pending = self._pending_selection
        if pending is None:
            self._pending_selection = dict(selection)
            if str(selection.get("kind")) == "cell":
                self._set_selection_status(
                    self.tr("First cell selected. Choose the second cell to swap."),
                    level="neutral",
                )
            elif str(selection.get("kind")) == "row":
                self._set_selection_status(
                    self.tr("First row selected. Choose the second row to swap."),
                    level="neutral",
                )
            else:
                self._set_selection_status(
                    self.tr("First column selected. Choose the second column to swap."),
                    level="neutral",
                )
            self._render_grid()
            return

        if str(pending.get("kind")) != str(selection.get("kind")):
            self._set_selection_status(
                self.tr("The second selection must match the first selection type."),
                level="warning",
            )
            return

        if pending == selection:
            self._set_selection_status(
                self.tr("Choose a different target for the swap."),
                level="warning",
            )
            return

        kind = str(selection.get("kind"))
        if kind == "cell":
            first_row = int(pending.get("row", -1))
            first_col = int(pending.get("col", -1))
            second_row = int(selection.get("row", -1))
            second_col = int(selection.get("col", -1))
            (
                self._current_grid[first_row][first_col],
                self._current_grid[second_row][second_col],
            ) = (
                self._current_grid[second_row][second_col],
                self._current_grid[first_row][first_col],
            )
            self._set_selection_status(
                self.tr("Cells swapped. Audit is refreshing."),
                level="neutral",
            )
        elif kind == "row":
            first_index = int(pending.get("index", -1))
            second_index = int(selection.get("index", -1))
            self._current_grid[first_index], self._current_grid[second_index] = (
                list(self._current_grid[second_index]),
                list(self._current_grid[first_index]),
            )
            self._set_selection_status(
                self.tr("Rows swapped. Audit is refreshing."),
                level="neutral",
            )
        else:
            first_index = int(pending.get("index", -1))
            second_index = int(selection.get("index", -1))
            for row in self._current_grid:
                row[first_index], row[second_index] = (
                    row[second_index],
                    row[first_index],
                )
            self._set_selection_status(
                self.tr("Columns swapped. Audit is refreshing."),
                level="neutral",
            )

        self._pending_selection = None
        self._active_finding_focus = None
        self._render_grid()
        self._schedule_audit(delay_ms=80)

    def _schedule_audit(self, *, delay_ms: int) -> None:
        self._audit_generation += 1
        if self._audit_thread is not None and self._audit_thread.isRunning():
            self._pending_audit_after_finish = True
            self._set_refresh_state(self.tr("Refresh queued…"), busy=True)
            return
        self._set_refresh_state(self.tr("Refreshing audit…"), busy=True)
        self._audit_timer.start(max(0, int(delay_ms)))

    def _start_audit(self) -> None:
        if self._audit_thread is not None and self._audit_thread.isRunning():
            self._pending_audit_after_finish = True
            return
        generation = int(self._audit_generation)
        self._active_generation = generation
        language = self._resolve_language()
        baseline_report = None
        if (
            self._baseline_report_cache is not None
            and self._baseline_report_cache_language == language
        ):
            baseline_report = self._baseline_report_cache
        worker = _EditAuditWorker(
            baseline_grid=self._baseline_grid,
            current_grid=self._current_grid,
            panel_names=self._panel_names,
            materials=self._materials,
            language=language,
            generation=generation,
            baseline_report=baseline_report,
        )
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.completed.connect(self._on_audit_completed)
        worker.failed.connect(self._on_audit_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._on_audit_finished)
        self._audit_thread = thread
        self._audit_worker = worker
        thread.start()

    @Slot(object)
    def _on_audit_completed(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        generation = int(payload.get("generation", -1) or -1)
        delta = payload.get("delta")
        if generation != self._active_generation or not isinstance(
            delta, EditAuditDelta
        ):
            return
        self._last_audit_delta = delta
        self._baseline_report_cache = delta.baseline_report
        self._baseline_report_cache_language = self._resolve_language()
        self._active_finding_focus = None
        self._render_grid()
        self._render_summary()
        self._render_rule_cards()
        self._render_changes()
        self._render_findings()
        self._set_refresh_state(self.tr("Audit updated"), busy=False)

    @Slot(str)
    def _on_audit_failed(self, message: str) -> None:
        self._set_refresh_state(self.tr("Audit failed"), busy=False)
        self._set_selection_status(
            self.tr("Failed to refresh the audit: {error}").format(error=message),
            level="critical",
        )

    @Slot()
    def _on_audit_finished(self) -> None:
        self._audit_thread = None
        self._audit_worker = None
        if self._pending_audit_after_finish:
            self._pending_audit_after_finish = False
            self._schedule_audit(delay_ms=80)

    def _render_summary(self) -> None:
        if (
            self._summary_label is None
            or self._summary_badges_layout is None
            or self._last_audit_delta is None
        ):
            return
        current = dict(self._last_audit_delta.summary_counts.get("current") or {})
        before = dict(self._last_audit_delta.summary_counts.get("baseline") or {})
        self._summary_label.setText(
            self.tr(
                "Current audit: {pass_count} PASS, {warn_count} WARN, {fail_count} FAIL. "
                "Critical findings: {critical_count}."
            ).format(
                pass_count=int(current.get("PASS", 0) or 0),
                warn_count=int(current.get("WARN", 0) or 0),
                fail_count=int(current.get("FAIL", 0) or 0),
                critical_count=int(current.get("critical_findings", 0) or 0),
            )
        )

        while self._summary_badges_layout.count():
            item = self._summary_badges_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        badges = [
            (
                self.tr("Improved"),
                int(
                    self._last_audit_delta.summary_counts.get("improved_rules", 0) or 0
                ),
                "info",
            ),
            (
                self.tr("Worsened"),
                int(
                    self._last_audit_delta.summary_counts.get("worsened_rules", 0) or 0
                ),
                "warning",
            ),
            (
                self.tr("Changed"),
                int(self._last_audit_delta.summary_counts.get("changed_rules", 0) or 0),
                "critical"
                if int(current.get("critical_findings", 0) or 0)
                > int(before.get("critical_findings", 0) or 0)
                else "info",
            ),
        ]
        for label, value, severity in badges:
            palette = self._severity_palette(severity)
            badge = QLabel(f"{label}: {value}")
            badge.setStyleSheet(
                f"padding:4px 8px; border-radius:8px; background:{palette['bg'].name()}; "
                f"color:{palette['fg'].name()}; border:1px solid {palette['border'].name()};"
            )
            self._summary_badges_layout.addWidget(badge)
        self._summary_badges_layout.addStretch(1)

    def _render_rule_cards(self) -> None:
        if self._cards_layout is None or self._last_audit_delta is None:
            return
        while self._cards_layout.count():
            item = self._cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        by_rule = {
            str(entry.rule_id): entry
            for entry in self._last_audit_delta.current_report.rule_evaluations
        }
        for delta in self._last_audit_delta.rule_deltas:
            evaluation = by_rule.get(str(delta.rule_id))
            if evaluation is None:
                continue
            frame = QFrame()
            frame.setFrameShape(QFrame.Shape.StyledPanel)
            palette = self._severity_palette(
                "critical"
                if str(delta.trend) == "worsened"
                else ("info" if str(delta.trend) == "improved" else "warning")
            )
            frame.setStyleSheet(
                f"QFrame {{ border:1px solid {palette['border'].name()}; border-radius:10px; "
                f"background:{self._mix_colors(self.palette().color(QPalette.ColorRole.Base), palette['bg'], 0.42).name()}; }}"
            )
            layout = QVBoxLayout(frame)
            layout.setContentsMargins(10, 10, 10, 10)
            layout.setSpacing(4)
            title = QLabel(str(delta.display_name))
            title_font = QFont(title.font())
            title_font.setBold(True)
            title.setFont(title_font)
            title.setWordWrap(True)
            layout.addWidget(title)
            score_row = QLabel(
                self.tr("Score: {score:.2f} ({status})").format(
                    score=float(delta.after_score_0_100),
                    status=str(delta.after_status),
                )
            )
            layout.addWidget(score_row)
            delta_label = QLabel(
                self.tr("Delta: {delta:+.2f} | Findings: {count}").format(
                    delta=float(delta.delta_score_0_100),
                    count=len(evaluation.findings),
                )
            )
            delta_label.setProperty("variant", "muted")
            layout.addWidget(delta_label)
            summary = QLabel(str(delta.summary))
            summary.setWordWrap(True)
            summary.setProperty("variant", "muted")
            layout.addWidget(summary)
            self._cards_layout.addWidget(frame)
        self._cards_layout.addStretch(1)

    def _render_changes(self) -> None:
        if self._changes_browser is None:
            return
        if self._last_audit_delta is None:
            self._changes_browser.setHtml("")
            return
        chunks = []
        for note in self._last_audit_delta.change_notes:
            chunks.append(f"<p>{html.escape(str(note))}</p>")
        self._changes_browser.setHtml("".join(chunks))

    def _render_findings(self) -> None:
        if self._findings_tree is None:
            return
        self._findings_tree.blockSignals(True)
        self._findings_tree.setUpdatesEnabled(False)
        try:
            self._findings_tree.clear()
            self._findings_tree.setCurrentItem(None)
            self._set_finding_detail_payload(None)
            self._findings_tree.setColumnCount(4)
            self._findings_tree.setHeaderLabels(
                [
                    self.tr("Rule"),
                    self.tr("Severity"),
                    self.tr("Message"),
                    self.tr("Cells"),
                ]
            )
            if self._last_audit_delta is None:
                return
            for evaluation in self._last_audit_delta.current_report.rule_evaluations:
                for finding in evaluation.findings:
                    cells = (
                        ", ".join(
                            f"R{cell.row + 1}/P{cell.panel + 1}"
                            for cell in finding.cells
                        )
                        or "-"
                    )
                    item = QTreeWidgetItem(
                        [
                            str(evaluation.display_name),
                            str(finding.severity).upper(),
                            str(finding.message),
                            cells,
                        ]
                    )
                    item.setData(
                        0,
                        Qt.ItemDataRole.UserRole,
                        {
                            "rule_id": str(evaluation.rule_id),
                            "display_name": str(evaluation.display_name),
                            "title": str(finding.title),
                            "message": str(finding.message),
                            "severity": str(finding.severity),
                            "cells": [
                                {"row": int(cell.row), "panel": int(cell.panel)}
                                for cell in finding.cells
                            ],
                            "panels": [int(panel) for panel in finding.panels],
                            "cells_text": cells,
                        },
                    )
                    palette = self._severity_palette(str(finding.severity))
                    for column in range(4):
                        item.setBackground(column, palette["bg"])
                        item.setForeground(column, palette["fg"])
                    self._findings_tree.addTopLevelItem(item)
            for finding in self._last_audit_delta.current_report.validations:
                cells = (
                    ", ".join(
                        f"R{cell.row + 1}/P{cell.panel + 1}" for cell in finding.cells
                    )
                    or "-"
                )
                item = QTreeWidgetItem(
                    [
                        self.tr("Validation"),
                        str(finding.severity).upper(),
                        str(finding.message),
                        cells,
                    ]
                )
                item.setData(
                    0,
                    Qt.ItemDataRole.UserRole,
                    {
                        "rule_id": "Validation",
                        "display_name": self.tr("Validation"),
                        "title": str(finding.title),
                        "message": str(finding.message),
                        "severity": str(finding.severity),
                        "cells": [
                            {"row": int(cell.row), "panel": int(cell.panel)}
                            for cell in finding.cells
                        ],
                        "panels": [int(panel) for panel in finding.panels],
                        "cells_text": cells,
                    },
                )
                palette = self._severity_palette(str(finding.severity))
                for column in range(4):
                    item.setBackground(column, palette["bg"])
                    item.setForeground(column, palette["fg"])
                self._findings_tree.addTopLevelItem(item)
            self._update_findings_columns()
        finally:
            self._findings_tree.setUpdatesEnabled(True)
            self._findings_tree.blockSignals(False)

    def _on_findings_selection_changed(self) -> None:
        if self._findings_tree is None:
            return
        items = self._findings_tree.selectedItems()
        payload = items[0].data(0, Qt.ItemDataRole.UserRole) if items else None
        normalized = self._normalize_finding_focus_payload(payload)
        if normalized == self._active_finding_focus:
            self._set_finding_detail_payload(
                payload if isinstance(payload, dict) else None
            )
            return
        self._active_finding_focus = normalized
        self._set_finding_detail_payload(payload if isinstance(payload, dict) else None)
        self._render_grid()

    def _on_replace_clicked(self) -> None:
        self._save_mode = "replace"
        self.accept()

    def _on_save_variant_clicked(self) -> None:
        self._save_mode = "variant"
        self.accept()

    def _on_reset_clicked(self) -> None:
        self._current_grid = [
            [str(cell) for cell in row] for row in self._baseline_grid
        ]
        self._pending_selection = None
        self._active_finding_focus = None
        self._render_grid()
        self._set_selection_status(
            self.tr("Baseline layout restored. Audit is refreshing."), level="neutral"
        )
        self._schedule_audit(delay_ms=0)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._apply_workspace_layout()

    def changeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        super().changeEvent(event)
        if event.type() == QEvent.Type.LanguageChange:
            self._baseline_report_cache = None
            self._baseline_report_cache_language = None
            self._table_metrics_dirty = True
            self.retranslate_ui()
            self._schedule_audit(delay_ms=0)
        elif event.type() in {
            QEvent.Type.PaletteChange,
            QEvent.Type.ApplicationPaletteChange,
            QEvent.Type.StyleChange,
        }:
            if getattr(self, "_applying_theme_styles", False):
                return
            self._table_metrics_dirty = True
            self._apply_theme_styles()
            if (
                self._selection_status_label is not None
                and self._selection_status_label.text()
            ):
                self._set_selection_status(
                    self._selection_status_label.text(),
                    level=self._selection_status_level,
                )
            if self._refresh_state_label is not None:
                self._set_refresh_state(
                    self._refresh_state_label.text(),
                    busy=self._refresh_state_busy,
                )
            self._render_grid()
            self._render_summary()
            self._render_rule_cards()
            self._render_findings()
            self._apply_workspace_layout()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # type: ignore[override]
        if (
            self._findings_tree is not None
            and watched is self._findings_tree.viewport()
        ):
            if event.type() == QEvent.Type.MouseButtonPress:
                try:
                    button = event.button()  # type: ignore[attr-defined]
                    position = event.position().toPoint()  # type: ignore[attr-defined]
                except Exception:
                    button = None
                    position = None
                if button == Qt.MouseButton.RightButton:
                    return True
                if button == Qt.MouseButton.LeftButton and position is not None:
                    item = self._findings_tree.itemAt(position)
                    self._finding_pressed_item_id = (
                        id(item) if item is not None else None
                    )
                    self._finding_pressed_was_selected = bool(
                        item is not None and item.isSelected()
                    )
                    return True
            elif event.type() == QEvent.Type.MouseButtonRelease:
                try:
                    button = event.button()  # type: ignore[attr-defined]
                    position = event.position().toPoint()  # type: ignore[attr-defined]
                except Exception:
                    button = None
                    position = None
                if button == Qt.MouseButton.RightButton:
                    return True
                if button == Qt.MouseButton.LeftButton and position is not None:
                    item = self._findings_tree.itemAt(position)
                    if item is None:
                        self._finding_pressed_was_selected = False
                        self._finding_pressed_item_id = None
                        return True
                    if (
                        self._finding_pressed_was_selected
                        and self._finding_pressed_item_id == id(item)
                    ):
                        self._findings_tree.blockSignals(True)
                        self._findings_tree.clearSelection()
                        self._findings_tree.setCurrentItem(None)
                        self._findings_tree.blockSignals(False)
                        self._active_finding_focus = None
                        self._set_finding_detail_payload(None)
                        self._render_grid()
                    else:
                        self._findings_tree.setCurrentItem(item)
                    self._finding_pressed_was_selected = False
                    self._finding_pressed_item_id = None
                    return True
            elif event.type() == QEvent.Type.ContextMenu:
                return True
        return super().eventFilter(watched, event)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        thread = self._audit_thread
        if thread is not None and thread.isRunning():
            thread.quit()
            thread.wait(1500)
        super().closeEvent(event)

    def retranslate_ui(self) -> None:
        self.setWindowTitle(self.tr("Edit Solution"))
        if self._title_label is not None:
            if self._entry_label:
                self._title_label.setText(
                    self.tr("Manual Solution Editor — {label}").format(
                        label=self._entry_label
                    )
                )
            else:
                self._title_label.setText(self.tr("Manual Solution Editor"))
        if self._instructions_label is not None:
            self._instructions_label.setText(
                self.tr(
                    "Choose Cell, Row, or Column mode. The first and second selections must match, and the selected items will be swapped."
                )
            )
        labels = {
            "cell": self.tr("Cell"),
            "row": self.tr("Row"),
            "column": self.tr("Column"),
        }
        for key, button in self._mode_buttons.items():
            button.setText(labels.get(key, key))
        mode_group = next(
            (button.parentWidget() for button in self._mode_buttons.values()), None
        )
        if isinstance(mode_group, QGroupBox):
            mode_group.setTitle(self.tr("Swap Mode"))
        if self._summary_label is not None and self._summary_label.text() == "":
            self._summary_label.setText(self.tr("Audit summary will appear here."))
        cards_group = (
            self._cards_host.parentWidget() if self._cards_host is not None else None
        )
        if isinstance(cards_group, QGroupBox):
            cards_group.setTitle(self.tr("Per-Rule Audit"))
        if self._tabs is not None:
            self._tabs.setTabText(0, self.tr("Why Score Changed"))
            self._tabs.setTabText(1, self.tr("Findings"))
        if self._findings_tree is not None and self._findings_tree.selectedItems():
            payload = self._findings_tree.selectedItems()[0].data(
                0, Qt.ItemDataRole.UserRole
            )
            self._set_finding_detail_payload(
                payload if isinstance(payload, dict) else None
            )
        else:
            self._set_finding_detail_payload(None)
        if self._replace_button is not None:
            self._replace_button.setText(self.tr("Replace Selected"))
        if self._save_variant_button is not None:
            self._save_variant_button.setText(self.tr("Save As Variant"))
        if self._reset_button is not None:
            self._reset_button.setText(self.tr("Reset"))
        if self._cancel_button is not None:
            self._cancel_button.setText(self.tr("Cancel"))
        if self._selection_mode == "cell":
            self._set_selection_status(
                self.tr("Select two cells to swap them."), level="neutral"
            )
        elif self._selection_mode == "row":
            self._set_selection_status(
                self.tr("Select two row headers to swap full rows."), level="neutral"
            )
        else:
            self._set_selection_status(
                self.tr("Select two column headers to swap full columns."),
                level="neutral",
            )
        self._apply_workspace_layout(force=True)

    def edit_result(self) -> Dict[str, Any]:
        return {
            "save_mode": self._save_mode,
            "grid": [[str(cell) for cell in row] for row in self._current_grid],
            "panel_names": list(self._panel_names),
            "materials": dict(self._materials),
            "audit_delta": self._last_audit_delta,
        }


__all__ = ["SolutionEditDialog"]
