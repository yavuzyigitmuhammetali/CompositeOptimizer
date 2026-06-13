from __future__ import annotations

import html
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QColor, QFontDatabase, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from sst.abd import write_abd_csvs, write_abd_json
from sst.ui.theme import polish_window_surface


_REDUCED_ROW_HEADERS = ["x", "y", "xy"]
_REDUCED_COL_HEADERS = ["x", "y", "xy"]
_QBAR_ROW_HEADERS = ["σₓ", "σᵧ", "τₓᵧ"]
_QBAR_COL_HEADERS = ["εₓ", "εᵧ", "γₓᵧ"]
_ABD_ROW_HEADERS = ["Nₓ", "Nᵧ", "Nₓᵧ", "Mₓ", "Mᵧ", "Mₓᵧ"]
_ABD_COL_HEADERS = ["εₓ⁰", "εᵧ⁰", "γₓᵧ⁰", "κₓ", "κᵧ", "κₓᵧ"]


class _MetricCard(QFrame):
    def __init__(
        self,
        *,
        title: str,
        value: str = "",
        note: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("abdMetricCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        self._title_label = QLabel(title)
        self._title_label.setProperty("variant", "metric")
        self._title_label.setWordWrap(True)
        layout.addWidget(self._title_label)

        self._value_label = QLabel("")
        self._value_label.setProperty("variant", "abdMetricValue")
        self._value_label.setTextFormat(Qt.TextFormat.RichText)
        self._value_label.setWordWrap(True)
        layout.addWidget(self._value_label)

        self._note_label = QLabel("")
        self._note_label.setProperty("variant", "muted")
        self._note_label.setWordWrap(True)
        layout.addWidget(self._note_label)
        layout.addStretch(1)

        self.set_value(value)
        self.set_note(note)

    def set_value(self, value: str) -> None:
        self._value_label.setText(value or "—")

    def set_note(self, note: str) -> None:
        self._note_label.setText(note or "")
        self._note_label.setVisible(bool(note))


class _InfoCard(QFrame):
    def __init__(
        self,
        *,
        title: str,
        subtitle: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("abdSectionCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        self._title_label = QLabel(title)
        self._title_label.setProperty("variant", "abdSectionTitle")
        self._title_label.setWordWrap(True)
        layout.addWidget(self._title_label)

        self._subtitle_label = QLabel("")
        self._subtitle_label.setProperty("variant", "muted")
        self._subtitle_label.setWordWrap(True)
        layout.addWidget(self._subtitle_label)

        self._body_label = QLabel("")
        self._body_label.setTextFormat(Qt.TextFormat.RichText)
        self._body_label.setWordWrap(True)
        self._body_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(self._body_label)

        self.set_subtitle(subtitle)

    def set_title(self, title: str) -> None:
        self._title_label.setText(title or "")

    def set_subtitle(self, subtitle: str) -> None:
        self._subtitle_label.setText(subtitle or "")
        self._subtitle_label.setVisible(bool(subtitle))

    def set_html(self, body: str) -> None:
        self._body_label.setText(body or "")


class _MatrixCard(QFrame):
    def __init__(
        self,
        *,
        title: str,
        notation: str,
        note: str = "",
        row_headers: Optional[Sequence[str]] = None,
        col_headers: Optional[Sequence[str]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("abdSectionCard")
        self._default_row_headers = list(row_headers or [])
        self._default_col_headers = list(col_headers or [])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        header_row = QHBoxLayout()
        header_row.setSpacing(10)

        title_label = QLabel(title)
        title_label.setProperty("variant", "abdSectionTitle")
        title_label.setWordWrap(True)
        header_row.addWidget(title_label, 0)

        self._notation_label = QLabel(notation)
        self._notation_label.setProperty("variant", "abdSymbol")
        self._notation_label.setTextFormat(Qt.TextFormat.RichText)
        self._notation_label.setWordWrap(True)
        header_row.addWidget(self._notation_label, 1)

        self._unit_chip = QLabel("")
        self._unit_chip.setProperty("variant", "abdChip")
        self._unit_chip.setTextFormat(Qt.TextFormat.RichText)
        self._unit_chip.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        header_row.addWidget(self._unit_chip, 0)
        layout.addLayout(header_row)

        self._note_label = QLabel("")
        self._note_label.setProperty("variant", "muted")
        self._note_label.setWordWrap(True)
        layout.addWidget(self._note_label)

        self._table = QTableWidget(0, 0)
        self._table.setObjectName("abdMatrixTable")
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self._table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._table.setAlternatingRowColors(True)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._table.verticalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._table.horizontalHeader().setHighlightSections(False)
        self._table.verticalHeader().setHighlightSections(False)
        self._table.setCornerButtonEnabled(False)
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        mono.setPointSize(max(9, mono.pointSize()))
        self._table.setFont(mono)
        layout.addWidget(self._table)

        self.set_note(note)

    def set_note(self, note: str) -> None:
        self._note_label.setText(note or "")
        self._note_label.setVisible(bool(note))

    def set_unit(self, unit_text: str) -> None:
        if unit_text:
            self._unit_chip.setText(html.escape(unit_text))
            self._unit_chip.setVisible(True)
        else:
            self._unit_chip.setVisible(False)

    def set_matrix(
        self,
        matrix: Any,
        *,
        row_headers: Optional[Sequence[str]] = None,
        col_headers: Optional[Sequence[str]] = None,
    ) -> None:
        rows = matrix if isinstance(matrix, list) else []
        row_count = len(rows)
        col_count = max((len(row) for row in rows if isinstance(row, list)), default=0)

        self._table.clearContents()
        self._table.setRowCount(row_count)
        self._table.setColumnCount(col_count)

        if row_count <= 0 or col_count <= 0:
            self._table.setHorizontalHeaderLabels([])
            self._table.setVerticalHeaderLabels([])
            self._table.setMinimumHeight(120)
            self._table.setMaximumHeight(120)
            return

        resolved_row_headers = list(row_headers or self._default_row_headers)
        resolved_col_headers = list(col_headers or self._default_col_headers)
        if len(resolved_row_headers) < row_count:
            resolved_row_headers.extend(
                str(idx + 1) for idx in range(len(resolved_row_headers), row_count)
            )
        if len(resolved_col_headers) < col_count:
            resolved_col_headers.extend(
                str(idx + 1) for idx in range(len(resolved_col_headers), col_count)
            )
        self._table.setVerticalHeaderLabels(resolved_row_headers[:row_count])
        self._table.setHorizontalHeaderLabels(resolved_col_headers[:col_count])

        for row_idx, row in enumerate(rows):
            if not isinstance(row, list):
                continue
            for col_idx in range(col_count):
                value = row[col_idx] if col_idx < len(row) else ""
                self._table.setItem(row_idx, col_idx, _make_item(value))

        preferred_height = 76 + (row_count * 34)
        self._table.setMinimumHeight(preferred_height)
        self._table.setMaximumHeight(preferred_height)


class AbdReportDialog(QDialog):
    """Interactive viewer for a post-processed ABD report."""

    def __init__(
        self,
        *,
        report: Dict[str, Any],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        polish_window_surface(self)
        self._report = dict(report or {})
        self._setup_ui()
        self._populate_overview()
        self._populate_panel_summary()
        self._populate_ply_contributions()
        self._populate_materials_tab()

    def _setup_ui(self) -> None:
        self.setWindowTitle(self.tr("ABD Report"))
        self.setMinimumSize(820, 620)
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            geometry = screen.availableGeometry()
            target_width = max(820, min(1440, int(geometry.width() * 0.94)))
            target_height = max(620, min(980, int(geometry.height() * 0.94)))
            self.resize(target_width, target_height)
        else:
            self.resize(1240, 860)
        self.setStyleSheet(self._build_local_stylesheet())

        root = self.layout()
        if isinstance(root, QVBoxLayout):
            self._clear_layout(root)
        else:
            root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)
        self._root_layout = root

        hero = QFrame()
        hero.setObjectName("abdHeroCard")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(18, 16, 18, 16)
        hero_layout.setSpacing(16)

        hero_text = QVBoxLayout()
        hero_text.setSpacing(4)
        hero_title = QLabel(self.tr("Laminate Stiffness Dashboard"))
        hero_title.setProperty("variant", "abdHeroTitle")
        hero_text.addWidget(hero_title)

        hero_subtitle = QLabel(
            self.tr(
                "Panel-level final [A], [B], [D], [ABD] and ply-level "
                "Q̄, ΔA^(k), ΔB^(k), ΔD^(k), and cumulative [ABD] are shown together for the selected solution."
            )
        )
        hero_subtitle.setProperty("variant", "abdHeroSub")
        hero_subtitle.setWordWrap(True)
        hero_text.addWidget(hero_subtitle)
        hero_layout.addLayout(hero_text, 1)

        hero_badges = QVBoxLayout()
        hero_badges.setSpacing(8)
        self._signature_chip = QLabel("")
        self._signature_chip.setProperty("variant", "abdChip")
        self._signature_chip.setAlignment(
            Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
        )
        hero_badges.addWidget(self._signature_chip, 0, Qt.AlignmentFlag.AlignRight)

        self._units_chip = QLabel("")
        self._units_chip.setProperty("variant", "abdChip")
        self._units_chip.setAlignment(
            Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
        )
        hero_badges.addWidget(self._units_chip, 0, Qt.AlignmentFlag.AlignRight)
        hero_badges.addStretch(1)
        hero_layout.addLayout(hero_badges, 0)
        root.addWidget(hero)

        summary_row = QGridLayout()
        summary_row.setHorizontalSpacing(10)
        summary_row.setVerticalSpacing(10)
        self._panel_count_card = _MetricCard(title=self.tr("Panels"))
        self._ply_count_card = _MetricCard(title=self.tr("Ply Contributions"))
        self._card_count_card = _MetricCard(title=self.tr("Material Cards"))
        self._warning_count_card = _MetricCard(title=self.tr("Warnings"))
        summary_row.addWidget(self._panel_count_card, 0, 0)
        summary_row.addWidget(self._ply_count_card, 0, 1)
        summary_row.addWidget(self._card_count_card, 1, 0)
        summary_row.addWidget(self._warning_count_card, 1, 1)
        root.addLayout(summary_row)

        self._tabs = QTabWidget()
        root.addWidget(self._tabs, 1)

        self._setup_panel_tab()
        self._setup_ply_tab()
        self._setup_materials_tab()

        actions = QHBoxLayout()
        actions.addStretch()
        self._export_json_button = QPushButton(self.tr("Export JSON"))
        self._export_json_button.clicked.connect(self._on_export_json)
        actions.addWidget(self._export_json_button)
        self._export_csv_button = QPushButton(self.tr("Export CSV"))
        self._export_csv_button.clicked.connect(self._on_export_csv)
        actions.addWidget(self._export_csv_button)
        root.addLayout(actions)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)
        buttons.accepted.connect(self.close)
        root.addWidget(buttons)

        self._panel_table.itemSelectionChanged.connect(self._on_panel_selection_changed)
        self._ply_table.itemSelectionChanged.connect(self._on_ply_selection_changed)

    def retranslate_ui(self) -> None:
        current_tab = self._tabs.currentIndex() if hasattr(self, "_tabs") else 0
        panel_row = (
            self._panel_table.currentRow() if hasattr(self, "_panel_table") else 0
        )
        ply_row = self._ply_table.currentRow() if hasattr(self, "_ply_table") else 0

        self._setup_ui()
        self._populate_overview()
        self._populate_panel_summary()
        self._populate_ply_contributions()
        self._populate_materials_tab()

        if hasattr(self, "_tabs") and self._tabs.count() > 0:
            self._tabs.setCurrentIndex(max(0, min(current_tab, self._tabs.count() - 1)))
        if (
            hasattr(self, "_panel_table")
            and 0 <= panel_row < self._panel_table.rowCount()
        ):
            self._panel_table.selectRow(panel_row)
        if hasattr(self, "_ply_table") and 0 <= ply_row < self._ply_table.rowCount():
            self._ply_table.selectRow(ply_row)

    def changeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate_ui()
        super().changeEvent(event)

    def _setup_panel_tab(self) -> None:
        self._panel_tab = QWidget()
        panel_layout = QVBoxLayout(self._panel_tab)
        panel_layout.setContentsMargins(10, 10, 10, 10)
        panel_layout.setSpacing(10)

        intro = QLabel(
            self.tr(
                "Select a panel. The right side shows the final laminate relation "
                "[N M]<sup>T</sup> = [ABD][ε<sup>0</sup> κ]<sup>T</sup>, split into "
                "[A], [B], [D], and the combined [ABD] matrix."
            )
        )
        intro.setProperty("variant", "muted")
        intro.setTextFormat(Qt.TextFormat.RichText)
        intro.setWordWrap(True)
        panel_layout.addWidget(intro)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        left_card, left_layout = self._create_section_card(
            title=self.tr("Panels"),
            subtitle=self.tr(
                "Select the panel-level stiffness summary and resolved material scope."
            ),
        )
        self._panel_table = self._create_readonly_table(
            [
                self.tr("Panel"),
                self.tr("n"),
                self.tr("h"),
                self.tr("Cards"),
            ]
        )
        left_layout.addWidget(self._panel_table)
        split.addWidget(left_card)

        detail_scroll = QScrollArea()
        detail_scroll.setWidgetResizable(True)
        detail_scroll.setFrameShape(QFrame.Shape.NoFrame)
        detail_host = QWidget()
        detail_layout = QVBoxLayout(detail_host)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        detail_layout.setSpacing(10)

        panel_metrics = QGridLayout()
        panel_metrics.setHorizontalSpacing(10)
        panel_metrics.setVerticalSpacing(10)
        self._panel_name_card = _MetricCard(title=self.tr("Selected Panel"))
        self._panel_plies_card = _MetricCard(title=self.tr("Active Plies"))
        self._panel_thickness_card = _MetricCard(title=self.tr("Thickness h"))
        self._panel_cards_card = _MetricCard(title=self.tr("Resolved Cards"))
        panel_metrics.addWidget(self._panel_name_card, 0, 0)
        panel_metrics.addWidget(self._panel_plies_card, 0, 1)
        panel_metrics.addWidget(self._panel_thickness_card, 1, 0)
        panel_metrics.addWidget(self._panel_cards_card, 1, 1)
        detail_layout.addLayout(panel_metrics)

        self._panel_overview_card = _InfoCard(
            title=self.tr("Laminate Interpretation"),
            subtitle=self.tr("Mathematical meaning and resolved material precedence."),
        )
        detail_layout.addWidget(self._panel_overview_card)

        panel_matrix_grid = QGridLayout()
        panel_matrix_grid.setHorizontalSpacing(10)
        panel_matrix_grid.setVerticalSpacing(10)
        self._panel_a_card = _MatrixCard(
            title=self.tr("Extensional Stiffness"),
            notation="A = [A<sub>ij</sub>]",
            note=self.tr("[N] = [A] ε<sup>0</sup> + [B] κ"),
            row_headers=_REDUCED_ROW_HEADERS,
            col_headers=_REDUCED_COL_HEADERS,
        )
        self._panel_b_card = _MatrixCard(
            title=self.tr("Coupling Stiffness"),
            notation="B = [B<sub>ij</sub>]",
            note=self.tr(
                "Extension-bending coupling; generally non-zero for unsymmetric stacks."
            ),
            row_headers=_REDUCED_ROW_HEADERS,
            col_headers=_REDUCED_COL_HEADERS,
        )
        self._panel_d_card = _MatrixCard(
            title=self.tr("Bending Stiffness"),
            notation="D = [D<sub>ij</sub>]",
            note=self.tr("[M] = [B] ε<sup>0</sup> + [D] κ"),
            row_headers=_REDUCED_ROW_HEADERS,
            col_headers=_REDUCED_COL_HEADERS,
        )
        panel_matrix_grid.addWidget(self._panel_a_card, 0, 0)
        panel_matrix_grid.addWidget(self._panel_b_card, 0, 1)
        panel_matrix_grid.addWidget(self._panel_d_card, 1, 0, 1, 2)
        detail_layout.addLayout(panel_matrix_grid)

        self._panel_abd_card = _MatrixCard(
            title=self.tr("Combined Laminate Matrix"),
            notation="[ABD] = [[A, B], [B, D]]",
            note=self.tr(
                "Rows follow generalized force resultants; columns follow mid-plane strains and curvatures."
            ),
            row_headers=_ABD_ROW_HEADERS,
            col_headers=_ABD_COL_HEADERS,
        )
        detail_layout.addWidget(self._panel_abd_card)
        detail_layout.addStretch(1)

        detail_scroll.setWidget(detail_host)
        split.addWidget(detail_scroll)
        split.setSizes([410, 900])
        panel_layout.addWidget(split, 1)
        self._tabs.addTab(self._panel_tab, self.tr("Panel Summary"))

    def _setup_ply_tab(self) -> None:
        self._ply_tab = QWidget()
        ply_layout = QVBoxLayout(self._ply_tab)
        ply_layout.setContentsMargins(10, 10, 10, 10)
        ply_layout.setSpacing(10)

        intro = QLabel(
            self.tr(
                "Select a ply. The right side shows transformed reduced stiffness "
                "Q̄<sup>(k)</sup>, ply contributions ΔA<sup>(k)</sup>, ΔB<sup>(k)</sup>, "
                "ΔD<sup>(k)</sup>, and cumulative [ABD]<sup>(1..k)</sup> after that ply."
            )
        )
        intro.setProperty("variant", "muted")
        intro.setTextFormat(Qt.TextFormat.RichText)
        intro.setWordWrap(True)
        ply_layout.addWidget(intro)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        left_card, left_layout = self._create_section_card(
            title=self.tr("Ply Contributions"),
            subtitle=self.tr("Contribution list in active top-to-bottom ply order."),
        )
        self._ply_table = self._create_readonly_table(
            [
                self.tr("Panel"),
                self.tr("k"),
                self.tr("θ"),
                self.tr("Card"),
                self.tr("t(k)"),
                self.tr("zmid"),
            ]
        )
        left_layout.addWidget(self._ply_table)
        split.addWidget(left_card)

        detail_scroll = QScrollArea()
        detail_scroll.setWidgetResizable(True)
        detail_scroll.setFrameShape(QFrame.Shape.NoFrame)
        detail_host = QWidget()
        detail_layout = QVBoxLayout(detail_host)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        detail_layout.setSpacing(10)

        ply_metrics = QGridLayout()
        ply_metrics.setHorizontalSpacing(10)
        ply_metrics.setVerticalSpacing(10)
        self._ply_panel_card = _MetricCard(title=self.tr("Panel"))
        self._ply_index_card = _MetricCard(title=self.tr("Ply k"))
        self._ply_angle_card = _MetricCard(title=self.tr("Angle θ(k)"))
        self._ply_material_card = _MetricCard(title=self.tr("Resolved Material"))
        ply_metrics.addWidget(self._ply_panel_card, 0, 0)
        ply_metrics.addWidget(self._ply_index_card, 0, 1)
        ply_metrics.addWidget(self._ply_angle_card, 1, 0)
        ply_metrics.addWidget(self._ply_material_card, 1, 1)
        detail_layout.addLayout(ply_metrics)

        self._ply_coordinates_card = _InfoCard(
            title=self.tr("Coordinate System And Ply Mapping"),
            subtitle=self.tr(
                "z = 0 at the panel mid-plane; k follows active ply order top → bottom."
            ),
        )
        detail_layout.addWidget(self._ply_coordinates_card)

        ply_matrix_grid = QGridLayout()
        ply_matrix_grid.setHorizontalSpacing(10)
        ply_matrix_grid.setVerticalSpacing(10)
        self._ply_qbar_card = _MatrixCard(
            title=self.tr("Transformed Lamina Stiffness"),
            notation="Q̄<sup>(k)</sup> = [Q̄<sub>ij</sub>]<sup>(k)</sup>",
            note=self.tr("σ<sup>(k)</sup> = Q̄<sup>(k)</sup> ε<sup>(k)</sup>"),
            row_headers=_QBAR_ROW_HEADERS,
            col_headers=_QBAR_COL_HEADERS,
        )
        self._ply_delta_a_card = _MatrixCard(
            title=self.tr("Ply Extensional Contribution"),
            notation="ΔA<sup>(k)</sup>",
            note=self.tr("A = Σ ΔA<sup>(k)</sup>"),
            row_headers=_REDUCED_ROW_HEADERS,
            col_headers=_REDUCED_COL_HEADERS,
        )
        self._ply_delta_b_card = _MatrixCard(
            title=self.tr("Ply Coupling Contribution"),
            notation="ΔB<sup>(k)</sup>",
            note=self.tr("B = Σ ΔB<sup>(k)</sup>"),
            row_headers=_REDUCED_ROW_HEADERS,
            col_headers=_REDUCED_COL_HEADERS,
        )
        self._ply_delta_d_card = _MatrixCard(
            title=self.tr("Ply Bending Contribution"),
            notation="ΔD<sup>(k)</sup>",
            note=self.tr("D = Σ ΔD<sup>(k)</sup>"),
            row_headers=_REDUCED_ROW_HEADERS,
            col_headers=_REDUCED_COL_HEADERS,
        )
        ply_matrix_grid.addWidget(self._ply_qbar_card, 0, 0)
        ply_matrix_grid.addWidget(self._ply_delta_a_card, 0, 1)
        ply_matrix_grid.addWidget(self._ply_delta_b_card, 1, 0)
        ply_matrix_grid.addWidget(self._ply_delta_d_card, 1, 1)
        detail_layout.addLayout(ply_matrix_grid)

        self._ply_cumulative_abd_card = _MatrixCard(
            title=self.tr("Cumulative Laminate Matrix After Ply k"),
            notation="[ABD]<sup>(1..k)</sup>",
            note=self.tr(
                "This is the cumulative laminate stiffness state after the selected ply is added."
            ),
            row_headers=_ABD_ROW_HEADERS,
            col_headers=_ABD_COL_HEADERS,
        )
        detail_layout.addWidget(self._ply_cumulative_abd_card)
        detail_layout.addStretch(1)

        detail_scroll.setWidget(detail_host)
        split.addWidget(detail_scroll)
        split.setSizes([500, 840])
        ply_layout.addWidget(split, 1)
        self._tabs.addTab(self._ply_tab, self.tr("Ply Contributions"))

    def _setup_materials_tab(self) -> None:
        self._materials_tab = QWidget()
        materials_layout = QVBoxLayout(self._materials_tab)
        materials_layout.setContentsMargins(10, 10, 10, 10)
        materials_layout.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        materials_layout.addWidget(scroll, 1)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)
        scroll.setWidget(content)

        intro = QLabel(
            self.tr(
                "This tab shows material cards, resolved overrides, display units, and the exact mapping "
                "between mathematical notation and UI/export field names."
            )
        )
        intro.setProperty("variant", "muted")
        intro.setWordWrap(True)
        content_layout.addWidget(intro)

        top_cards = QGridLayout()
        top_cards.setHorizontalSpacing(10)
        top_cards.setVerticalSpacing(10)
        self._materials_units_card = _MetricCard(title=self.tr("Display Units"))
        self._materials_default_card = _MetricCard(title=self.tr("Global Default"))
        self._materials_panel_override_card = _MetricCard(
            title=self.tr("Panel Overrides")
        )
        self._materials_ply_override_card = _MetricCard(title=self.tr("Ply Overrides"))
        top_cards.addWidget(self._materials_units_card, 0, 0)
        top_cards.addWidget(self._materials_default_card, 0, 1)
        top_cards.addWidget(self._materials_panel_override_card, 1, 0)
        top_cards.addWidget(self._materials_ply_override_card, 1, 1)
        content_layout.addLayout(top_cards)

        info_grid = QGridLayout()
        info_grid.setHorizontalSpacing(10)
        info_grid.setVerticalSpacing(10)

        self._units_card = _InfoCard(
            title=self.tr("Units And Matrix Order"),
            subtitle=self.tr("Display units and exact row/column conventions."),
        )
        info_grid.addWidget(self._units_card, 0, 0)

        self._warnings_card = _InfoCard(
            title=self.tr("Warnings"),
            subtitle=self.tr("Physical thickness order and other ABD diagnostics."),
        )
        info_grid.addWidget(self._warnings_card, 0, 1)
        content_layout.addLayout(info_grid)

        symbols_card, symbols_layout = self._create_section_card(
            title=self.tr("Symbol Map"),
            subtitle=self.tr(
                "Exact mapping between mathematical notation and UI/export keys."
            ),
        )
        self._symbol_table = self._create_readonly_table(
            [self.tr("Notation"), self.tr("Export Key"), self.tr("Meaning")],
            selectable=False,
        )
        self._symbol_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self._symbol_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self._symbol_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        symbols_layout.addWidget(self._symbol_table)
        content_layout.addWidget(symbols_card)

        cards_card, cards_layout = self._create_section_card(
            title=self.tr("Material Cards"),
            subtitle=self.tr("UD lamina properties and ply thickness values."),
        )
        self._cards_table = self._create_readonly_table(
            [
                self.tr("ID"),
                self.tr("Name"),
                self.tr("E1"),
                self.tr("E2"),
                self.tr("G12"),
                self.tr("ν12"),
                self.tr("tply"),
            ],
            selectable=False,
        )
        self._cards_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self._cards_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        for col in (2, 3, 4, 5, 6):
            self._cards_table.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.Stretch
            )
        cards_layout.addWidget(self._cards_table)
        content_layout.addWidget(cards_card)

        assignment_card, assignment_layout = self._create_section_card(
            title=self.tr("Resolved Panel Material Scope"),
            subtitle=self.tr(
                "Precedence: ply override > panel override > global default."
            ),
        )
        self._assignment_table = self._create_readonly_table(
            [
                self.tr("Panel"),
                self.tr("Base"),
                self.tr("Panel Override"),
                self.tr("Ply Overrides"),
                self.tr("Cards Used"),
            ],
            selectable=False,
        )
        self._assignment_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self._assignment_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self._assignment_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self._assignment_table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self._assignment_table.horizontalHeader().setSectionResizeMode(
            4, QHeaderView.ResizeMode.Stretch
        )
        assignment_layout.addWidget(self._assignment_table)
        content_layout.addWidget(assignment_card)
        content_layout.addStretch(1)
        self._tabs.addTab(self._materials_tab, self.tr("Materials & Units"))

    def _populate_overview(self) -> None:
        panels = self._report.get("panel_results") or []
        plies = self._report.get("ply_results") or []
        cards = self._report.get("cards") or []
        warnings = self._report.get("warnings") or []
        units = self._report.get("units") or {}
        signature = str(self._report.get("solution_signature") or "")

        self._signature_chip.setText(
            self.tr("Signature: {sig}").format(sig=html.escape(signature[:18] or "—"))
        )
        self._signature_chip.setToolTip(signature or "")
        self._units_chip.setText(
            self.tr("Units: Q̄ {qbar}  |  h {thickness}").format(
                qbar=html.escape(str(units.get("Qbar", "—"))),
                thickness=html.escape(str(units.get("thickness", "—"))),
            )
        )

        self._panel_count_card.set_value(str(len(panels)))
        self._panel_count_card.set_note(self.tr("Active panel reports"))
        self._ply_count_card.set_value(str(len(plies)))
        self._ply_count_card.set_note(self.tr("Per-ply contribution entries"))
        self._card_count_card.set_value(str(len(cards)))
        self._card_count_card.set_note(self.tr("Material cards in this solve context"))
        self._warning_count_card.set_value(str(len(warnings)))
        self._warning_count_card.set_note(
            self.tr("0 means the ABD post-process is clean")
        )

    def _populate_panel_summary(self) -> None:
        panels = self._report.get("panel_results") or []
        self._panel_table.setRowCount(len(panels))
        for row_idx, entry in enumerate(panels):
            if not isinstance(entry, dict):
                continue
            self._panel_table.setItem(
                row_idx, 0, _make_item(entry.get("panel_name", ""), align_left=True)
            )
            self._panel_table.setItem(
                row_idx, 1, _make_item(entry.get("ply_count", ""))
            )
            self._panel_table.setItem(
                row_idx, 2, _make_item(entry.get("total_thickness", ""))
            )
            self._panel_table.setItem(
                row_idx,
                3,
                _make_item(
                    ", ".join(entry.get("cards_used", []) or []), align_left=True
                ),
            )
        self._panel_table.resizeColumnsToContents()
        if panels:
            self._panel_table.selectRow(0)
        else:
            self._on_panel_selection_changed()

    def _populate_ply_contributions(self) -> None:
        plies = self._report.get("ply_results") or []
        self._ply_table.setRowCount(len(plies))
        for row_idx, entry in enumerate(plies):
            if not isinstance(entry, dict):
                continue
            values = [
                (entry.get("panel_name", ""), True),
                (entry.get("ply_number", ""), False),
                (entry.get("angle", ""), False),
                (entry.get("card_id", ""), True),
                (entry.get("thickness", ""), False),
                (entry.get("z_mid", ""), False),
            ]
            for col_idx, (value, align_left) in enumerate(values):
                self._ply_table.setItem(
                    row_idx, col_idx, _make_item(value, align_left=align_left)
                )
        self._ply_table.resizeColumnsToContents()
        if plies:
            self._ply_table.selectRow(0)
        else:
            self._on_ply_selection_changed()

    def _populate_materials_tab(self) -> None:
        units = self._report.get("units") or {}
        warnings = self._report.get("warnings") or []
        cards = self._report.get("cards") or []
        panels = self._report.get("panel_results") or []

        self._materials_units_card.set_value(
            self.tr("{modulus} / {length}").format(
                modulus=html.escape(str(units.get("modulus", "—"))),
                length=html.escape(str(units.get("length", "—"))),
            )
        )
        self._materials_units_card.set_note(self.tr("Input display base units"))

        default_card_id = ""
        if panels and isinstance(panels[0], dict):
            default_card_id = str(panels[0].get("base_card_id", "") or "")
        self._materials_default_card.set_value(html.escape(default_card_id or "—"))
        self._materials_default_card.set_note(self.tr("Global default card"))

        panel_override_count = sum(
            1
            for entry in panels
            if isinstance(entry, dict) and entry.get("panel_override_card_id")
        )
        ply_override_count = sum(
            int(entry.get("ply_override_count", 0))
            for entry in panels
            if isinstance(entry, dict)
        )
        self._materials_panel_override_card.set_value(str(panel_override_count))
        self._materials_panel_override_card.set_note(
            self.tr("Panels with explicit override")
        )
        self._materials_ply_override_card.set_value(str(ply_override_count))
        self._materials_ply_override_card.set_note(
            self.tr("Resolved ply-level overrides")
        )

        self._units_card.set_html(
            self.tr(
                "<b>Display units</b><br>"
                "Q̄ → {qbar}<br>"
                "t<sup>(k)</sup>, h, z → {thickness}<br>"
                "A → {a}<br>"
                "B → {b}<br>"
                "D → {d}<br><br>"
                "<b>Matrix order</b><br>"
                "Reduced 3×3 order: (x, y, xy)<br>"
                "[ABD] row order: (Nₓ, Nᵧ, Nₓᵧ, Mₓ, Mᵧ, Mₓᵧ)<br>"
                "[ABD] column order: (εₓ⁰, εᵧ⁰, γₓᵧ⁰, κₓ, κᵧ, κₓᵧ)"
            ).format(
                qbar=html.escape(str(units.get("Qbar", "—"))),
                thickness=html.escape(str(units.get("thickness", "—"))),
                a=html.escape(str(units.get("A", "—"))),
                b=html.escape(str(units.get("B", "—"))),
                d=html.escape(str(units.get("D", "—"))),
            )
        )

        if warnings:
            self._warnings_card.set_subtitle(
                self.tr("Review recommended before certification use.")
            )
            warning_lines = "<br>".join(
                f"• {html.escape(str(item))}" for item in warnings[:10]
            )
            self._warnings_card.set_html(warning_lines)
        else:
            self._warnings_card.set_subtitle(self.tr("No ABD warnings generated."))
            self._warnings_card.set_html(self.tr("<b>Status</b><br>No ABD warnings."))

        self._symbol_table.setRowCount(0)
        symbol_rows = [
            (
                "Q̄<sup>(k)</sup> = [Q̄<sub>ij</sub>]<sup>(k)</sup>",
                "Qbar",
                self.tr("Transformed reduced stiffness of ply k"),
            ),
            (
                "ΔA<sup>(k)</sup>",
                "delta_A",
                self.tr("Ply k contribution to extensional stiffness"),
            ),
            (
                "ΔB<sup>(k)</sup>",
                "delta_B",
                self.tr("Ply k contribution to extension-bending coupling"),
            ),
            (
                "ΔD<sup>(k)</sup>",
                "delta_D",
                self.tr("Ply k contribution to bending stiffness"),
            ),
            (
                "[ABD]<sup>(1..k)</sup>",
                "cumulative_ABD",
                self.tr("Cumulative laminate matrix after ply k"),
            ),
            ("θ<sup>(k)</sup>", "angle", self.tr("Ply orientation angle in degrees")),
            ("h", "total_thickness", self.tr("Panel total physical thickness")),
            ("n", "ply_count", self.tr("Active ply count in the selected panel")),
            (
                "z<sub>k</sub>, z<sub>mid</sub>, z<sub>k-1</sub>",
                "z_top, z_mid, z_bottom",
                self.tr("Top, mid and bottom coordinates of ply k"),
            ),
        ]
        self._symbol_table.setRowCount(len(symbol_rows))
        for row_idx, (notation, key, meaning) in enumerate(symbol_rows):
            notation_label = QLabel(notation)
            notation_label.setProperty("variant", "abdSymbol")
            notation_label.setTextFormat(Qt.TextFormat.RichText)
            notation_label.setWordWrap(True)
            self._symbol_table.setCellWidget(row_idx, 0, notation_label)
            self._symbol_table.setItem(row_idx, 1, _make_item(key, align_left=True))
            self._symbol_table.setItem(row_idx, 2, _make_item(meaning, align_left=True))
        self._symbol_table.resizeRowsToContents()

        self._cards_table.setRowCount(len(cards))
        for row_idx, entry in enumerate(cards):
            if not isinstance(entry, dict):
                continue
            values = [
                (entry.get("id", ""), True),
                (entry.get("name", ""), True),
                (entry.get("E1", ""), False),
                (entry.get("E2", ""), False),
                (entry.get("G12", ""), False),
                (entry.get("nu12", ""), False),
                (entry.get("ply_thickness", ""), False),
            ]
            for col_idx, (value, align_left) in enumerate(values):
                self._cards_table.setItem(
                    row_idx, col_idx, _make_item(value, align_left=align_left)
                )
        self._assignment_table.setRowCount(len(panels))
        for row_idx, entry in enumerate(panels):
            if not isinstance(entry, dict):
                continue
            values = [
                (entry.get("panel_name", ""), True),
                (entry.get("base_card_id", ""), True),
                (entry.get("panel_override_card_id", "") or "—", True),
                (entry.get("ply_override_count", 0), False),
                (", ".join(entry.get("cards_used", []) or []), True),
            ]
            for col_idx, (value, align_left) in enumerate(values):
                self._assignment_table.setItem(
                    row_idx, col_idx, _make_item(value, align_left=align_left)
                )

    def _on_panel_selection_changed(self) -> None:
        row = self._panel_table.currentRow()
        panels = self._report.get("panel_results") or []
        units = self._report.get("units") or {}
        if row < 0 or row >= len(panels):
            self._clear_panel_detail()
            return
        entry = panels[row]
        if not isinstance(entry, dict):
            self._clear_panel_detail()
            return

        cards_used = entry.get("cards_used", []) or []
        self._panel_name_card.set_value(html.escape(str(entry.get("panel_name", "—"))))
        self._panel_name_card.set_note(self.tr("Selected panel name"))
        self._panel_plies_card.set_value(str(entry.get("ply_count", "—")))
        self._panel_plies_card.set_note(self.tr("n = active ply count"))
        self._panel_thickness_card.set_value(
            _format_scalar(entry.get("total_thickness", "—"))
        )
        self._panel_thickness_card.set_note(
            self.tr("h [{unit}]").format(unit=str(units.get("thickness", "—")))
        )
        self._panel_cards_card.set_value(html.escape(", ".join(cards_used) or "—"))
        self._panel_cards_card.set_note(self.tr("Cards after precedence resolution"))

        self._panel_overview_card.set_html(
            self.tr(
                "<b>Material precedence</b><br>"
                "Global default: <b>{base}</b><br>"
                "Panel override: <b>{panel_override}</b><br>"
                "Ply overrides inside panel: <b>{ply_override_count}</b><br>"
                "Cards actually used: <b>{cards_used}</b><br><br>"
                "<b>Laminate relation</b><br>"
                "[N M]<sup>T</sup> = [ABD][ε<sup>0</sup> κ]<sup>T</sup><br>"
                "A = extensional stiffness, B = extension-bending coupling, D = bending stiffness."
            ).format(
                base=html.escape(str(entry.get("base_card_id", "") or "—")),
                panel_override=html.escape(
                    str(entry.get("panel_override_card_id", "") or "none")
                ),
                ply_override_count=html.escape(str(entry.get("ply_override_count", 0))),
                cards_used=html.escape(", ".join(cards_used) or "—"),
            )
        )

        self._panel_a_card.set_unit(str(units.get("A", "")))
        self._panel_b_card.set_unit(str(units.get("B", "")))
        self._panel_d_card.set_unit(str(units.get("D", "")))
        self._panel_abd_card.set_unit(
            self.tr("[A|B|D] blocks use {a}, {b}, {d}").format(
                a=str(units.get("A", "—")),
                b=str(units.get("B", "—")),
                d=str(units.get("D", "—")),
            )
        )

        self._panel_a_card.set_matrix(entry.get("A", []))
        self._panel_b_card.set_matrix(entry.get("B", []))
        self._panel_d_card.set_matrix(entry.get("D", []))
        self._panel_abd_card.set_matrix(entry.get("ABD", []))

    def _on_ply_selection_changed(self) -> None:
        row = self._ply_table.currentRow()
        plies = self._report.get("ply_results") or []
        units = self._report.get("units") or {}
        if row < 0 or row >= len(plies):
            self._clear_ply_detail()
            return
        entry = plies[row]
        if not isinstance(entry, dict):
            self._clear_ply_detail()
            return

        self._ply_panel_card.set_value(html.escape(str(entry.get("panel_name", "—"))))
        self._ply_panel_card.set_note(self.tr("Panel owning this active ply"))
        self._ply_index_card.set_value(str(entry.get("ply_number", "—")))
        self._ply_index_card.set_note(self.tr("k counted top → bottom"))
        self._ply_angle_card.set_value(html.escape(str(entry.get("angle", "—"))))
        self._ply_angle_card.set_note(self.tr("θ(k) in degrees"))
        self._ply_material_card.set_value(html.escape(str(entry.get("card_id", "—"))))
        self._ply_material_card.set_note(self.tr("Resolved material card"))

        self._ply_coordinates_card.set_html(
            self.tr(
                "<b>Coordinate mapping</b><br>"
                "t<sup>(k)</sup> = <b>{thickness}</b> [{thickness_unit}]<br>"
                "z<sub>k</sub> = <b>{z_top}</b> [{z_unit}]<br>"
                "z<sub>mid</sub> = <b>{z_mid}</b> [{z_unit}]<br>"
                "z<sub>k-1</sub> = <b>{z_bottom}</b> [{z_unit}]<br><br>"
                "<b>Interpretation</b><br>"
                "z = 0 at the laminate mid-plane. Positive z points toward the top surface. "
                "The stiffness contribution values for this ply are computed using exact thickness integration."
            ).format(
                thickness=html.escape(_format_scalar(entry.get("thickness", "—"))),
                thickness_unit=html.escape(str(units.get("thickness", "—"))),
                z_top=html.escape(_format_scalar(entry.get("z_top", "—"))),
                z_mid=html.escape(_format_scalar(entry.get("z_mid", "—"))),
                z_bottom=html.escape(_format_scalar(entry.get("z_bottom", "—"))),
                z_unit=html.escape(str(units.get("z", "—"))),
            )
        )

        self._ply_qbar_card.set_unit(str(units.get("Qbar", "")))
        self._ply_delta_a_card.set_unit(str(units.get("A", "")))
        self._ply_delta_b_card.set_unit(str(units.get("B", "")))
        self._ply_delta_d_card.set_unit(str(units.get("D", "")))
        self._ply_cumulative_abd_card.set_unit(
            self.tr("[A|B|D] blocks use {a}, {b}, {d}").format(
                a=str(units.get("A", "—")),
                b=str(units.get("B", "—")),
                d=str(units.get("D", "—")),
            )
        )

        self._ply_qbar_card.set_matrix(entry.get("Qbar", []))
        self._ply_delta_a_card.set_matrix(entry.get("delta_A", []))
        self._ply_delta_b_card.set_matrix(entry.get("delta_B", []))
        self._ply_delta_d_card.set_matrix(entry.get("delta_D", []))
        self._ply_cumulative_abd_card.set_matrix(entry.get("cumulative_ABD", []))

    def _clear_panel_detail(self) -> None:
        self._panel_name_card.set_value("—")
        self._panel_plies_card.set_value("—")
        self._panel_thickness_card.set_value("—")
        self._panel_cards_card.set_value("—")
        self._panel_overview_card.set_html("")
        for card in (
            self._panel_a_card,
            self._panel_b_card,
            self._panel_d_card,
            self._panel_abd_card,
        ):
            card.set_unit("")
            card.set_matrix([])

    def _clear_ply_detail(self) -> None:
        self._ply_panel_card.set_value("—")
        self._ply_index_card.set_value("—")
        self._ply_angle_card.set_value("—")
        self._ply_material_card.set_value("—")
        self._ply_coordinates_card.set_html("")
        for card in (
            self._ply_qbar_card,
            self._ply_delta_a_card,
            self._ply_delta_b_card,
            self._ply_delta_d_card,
            self._ply_cumulative_abd_card,
        ):
            card.set_unit("")
            card.set_matrix([])

    def _create_section_card(
        self, *, title: str, subtitle: str = ""
    ) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("abdSectionCard")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setProperty("variant", "abdSectionTitle")
        title_label.setWordWrap(True)
        layout.addWidget(title_label)

        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setProperty("variant", "muted")
            subtitle_label.setWordWrap(True)
            layout.addWidget(subtitle_label)
        return frame, layout

    def _create_readonly_table(
        self,
        headers: Sequence[str],
        *,
        selectable: bool = True,
    ) -> QTableWidget:
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels([str(header) for header in headers])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(32)
        table.horizontalHeader().setStretchLastSection(True)
        table.horizontalHeader().setHighlightSections(False)
        table.setWordWrap(True)
        if selectable:
            table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        else:
            table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
            table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return table

    @staticmethod
    def _clear_layout(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            child_layout = item.layout()
            if widget is not None:
                widget.deleteLater()
            elif child_layout is not None:
                AbdReportDialog._clear_layout(child_layout)

    def _build_local_stylesheet(self) -> str:
        palette = self.palette()
        window = palette.color(QPalette.ColorRole.Window)
        base = palette.color(QPalette.ColorRole.Base)
        alt = palette.color(QPalette.ColorRole.AlternateBase)
        text = palette.color(QPalette.ColorRole.Text)
        highlight = palette.color(QPalette.ColorRole.Highlight)
        mid = palette.color(QPalette.ColorRole.Mid)

        hero_start = _mix(window, highlight, 0.20)
        hero_end = _mix(base, highlight, 0.08)
        section_bg = _mix(base, window, 0.35)
        section_bg_alt = _mix(alt, window, 0.55)
        border = _rgba(mid, 0.90)
        border_soft = _rgba(mid, 0.45)
        text_soft = _rgba(text, 0.72)
        accent = _rgba(highlight, 0.95)
        accent_soft = _rgba(highlight, 0.18)

        return f"""
QFrame#abdHeroCard {{
    border: 1px solid {border};
    border-radius: 16px;
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 {_rgba(hero_start, 0.98)},
        stop: 1 {_rgba(hero_end, 0.98)}
    );
}}

QFrame#abdMetricCard, QFrame#abdSectionCard {{
    border: 1px solid {border_soft};
    border-radius: 14px;
    background-color: {_rgba(section_bg, 0.92)};
}}

QFrame#abdSectionCard {{
    background-color: {_rgba(section_bg_alt, 0.94)};
}}

QLabel[variant="abdHeroTitle"] {{
    font-size: 22px;
    font-weight: 700;
}}

QLabel[variant="abdHeroSub"] {{
    color: {text_soft};
    font-size: 12px;
}}

QLabel[variant="abdMetricValue"] {{
    font-size: 20px;
    font-weight: 700;
}}

QLabel[variant="abdSectionTitle"] {{
    font-size: 13px;
    font-weight: 700;
}}

QLabel[variant="abdSymbol"] {{
    font-size: 13px;
    font-weight: 600;
}}

QLabel[variant="abdChip"] {{
    border: 1px solid {accent};
    border-radius: 11px;
    background-color: {accent_soft};
    padding: 4px 10px;
    font-weight: 600;
}}

QTableWidget#abdMatrixTable {{
    border: 1px solid {border_soft};
    border-radius: 10px;
    background-color: {_rgba(base, 0.92)};
    gridline-color: {border_soft};
}}

QTabWidget::pane {{
    border: 1px solid {border_soft};
    border-radius: 14px;
    top: -1px;
    background-color: {_rgba(section_bg_alt, 0.55)};
}}

QTabBar::tab {{
    padding: 8px 14px;
    margin-right: 6px;
    border: 1px solid {border_soft};
    border-bottom: none;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    background-color: {_rgba(base, 0.80)};
}}

QTabBar::tab:selected {{
    background-color: {_rgba(section_bg_alt, 0.95)};
    border-color: {accent};
}}
"""

    def _on_export_json(self) -> None:
        default_name = f"abd_report_{self._report.get('solution_signature', '')[:12] or 'solution'}.json"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Export ABD JSON"),
            default_name,
            self.tr("JSON Files (*.json)"),
        )
        if not file_path:
            return
        try:
            write_abd_json(self._report, Path(file_path))
            QMessageBox.information(
                self,
                self.tr("Export Successful"),
                self.tr("ABD JSON exported to {path}").format(path=file_path),
            )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr("Export Failed"),
                self.tr("Failed to export ABD JSON: {error}").format(error=exc),
            )

    def _on_export_csv(self) -> None:
        out_dir = QFileDialog.getExistingDirectory(self, self.tr("Export ABD CSV"), "")
        if not out_dir:
            return
        try:
            paths = write_abd_csvs(self._report, Path(out_dir))
            QMessageBox.information(
                self,
                self.tr("Export Successful"),
                self.tr("ABD CSV exported to {path}").format(
                    path=", ".join(str(path) for path in paths)
                ),
            )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr("Export Failed"),
                self.tr("Failed to export ABD CSV: {error}").format(error=exc),
            )


def _format_scalar(value: Any) -> str:
    if value is None or value == "":
        return "—"
    try:
        if isinstance(value, float):
            return f"{value:.6g}"
        if isinstance(value, int):
            return str(value)
        numeric = float(value)
        return f"{numeric:.6g}"
    except Exception:
        return str(value)


def _make_item(value: Any, *, align_left: bool = False) -> QTableWidgetItem:
    text = _format_scalar(value)
    item = QTableWidgetItem(text)
    alignment = (
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        if align_left
        else Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    )
    item.setTextAlignment(alignment)
    item.setToolTip(text if text != "—" else "")
    return item


def _rgba(color: QColor, alpha: float) -> str:
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {max(0, min(255, int(alpha * 255)))})"


def _mix(a: QColor, b: QColor, ratio: float) -> QColor:
    ratio = max(0.0, min(1.0, float(ratio)))
    inv = 1.0 - ratio
    return QColor(
        int((a.red() * inv) + (b.red() * ratio)),
        int((a.green() * inv) + (b.green() * ratio)),
        int((a.blue() * inv) + (b.blue() * ratio)),
    )
