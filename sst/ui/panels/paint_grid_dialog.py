from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from sst.ui.panels.paint_lock_logic import (
    DROP_TOKEN,
    NULL_TOKEN,
    PAINT_TOOLS,
    PaintState,
    apply_edit_to_explicit,
    build_paint_state,
)
from sst.ui.theme import polish_window_surface


ValidationCallback = Callable[[List[Dict[str, Any]], PaintState], List[str]]


def _tool_color(value: Optional[str], *, explicit: bool) -> QColor:
    if value == "0":
        return QColor("#D9534F") if explicit else QColor("#F8D5D3")
    if value == "90":
        return QColor("#4C93D9") if explicit else QColor("#D6E8FB")
    if value == "+45":
        return QColor("#D6B100") if explicit else QColor("#F4E59D")
    if value == "-45":
        return QColor("#6B9C2A") if explicit else QColor("#DDECC8")
    if value == DROP_TOKEN:
        return QColor("#6E6E6E") if explicit else QColor("#D7D7D7")
    return QColor("transparent")


class PaintGridDialog(QDialog):
    def __init__(
        self,
        *,
        rows: int,
        panels: Sequence[Dict[str, Any]],
        rules_config: Optional[Sequence[Dict[str, Any]]] = None,
        explicit_cells: Optional[List[Dict[str, Any]]] = None,
        validate_candidate: Optional[ValidationCallback] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        polish_window_surface(self)
        self._rows = max(0, int(rows))
        self._panels = [dict(panel) for panel in panels]
        self._panel_count = len(self._panels)
        self._rules_config = list(rules_config or [])
        self._validate_candidate = validate_candidate
        self._selected_tool = "90"

        self._tool_buttons: Dict[str, QPushButton] = {}
        self._instructions_label: Optional[QLabel] = None
        self._tool_group: Optional[QGroupBox] = None
        self._clear_button: Optional[QPushButton] = None
        self._status_label: Optional[QLabel] = None
        self._stats_label: Optional[QLabel] = None
        self._table: Optional[QTableWidget] = None
        self._details_toggle: Optional[QToolButton] = None
        self._details_scroll: Optional[QScrollArea] = None

        self._state = build_paint_state(
            explicit_cells or [],
            rows=self._rows,
            panel_count=self._panel_count,
            panels=self._panels,
            rules_config=self._rules_config,
        )

        self._setup_ui()
        self._render_from_state()

    def _setup_ui(self) -> None:
        self.setWindowTitle(self.tr("Configure Paint Grid"))
        self.setMinimumSize(900, 560)

        layout = QVBoxLayout(self)

        self._instructions_label = QLabel(
            self.tr(
                "Select a tool, then click a cell. Angle tools paint to the left in the same row. "
                "DROP paints to the right. NULL erases explicit paint."
            )
        )
        self._instructions_label.setWordWrap(True)
        self._instructions_label.setProperty("variant", "muted")
        layout.addWidget(self._instructions_label)

        self._tool_group = QGroupBox(self.tr("Tools"))
        tool_layout = QHBoxLayout(self._tool_group)
        for tool in PAINT_TOOLS:
            button = QPushButton(tool)
            button.setCheckable(True)
            button.setMinimumWidth(70)
            button.clicked.connect(
                lambda _checked, value=tool: self._on_tool_selected(value)
            )
            self._tool_buttons[tool] = button
            tool_layout.addWidget(button)
        tool_layout.addStretch(1)

        self._clear_button = QPushButton(self.tr("Clear All"))
        self._clear_button.setProperty("role", "danger")
        self._clear_button.clicked.connect(self._on_clear_all)
        tool_layout.addWidget(self._clear_button)

        layout.addWidget(self._tool_group)

        table = QTableWidget(self._rows, self._panel_count)
        panel_headers = [
            str(panel.get("name") or f"P{idx + 1}")
            for idx, panel in enumerate(self._panels)
        ]
        table.setHorizontalHeaderLabels(panel_headers)
        table.setVerticalHeaderLabels([str(idx + 1) for idx in range(self._rows)])
        table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        table.cellClicked.connect(self._on_cell_clicked)
        self._table = table
        layout.addWidget(table, 1)

        self._status_label = QLabel("")
        self._status_label.setWordWrap(True)
        self._status_label.setProperty("variant", "muted")
        layout.addWidget(self._status_label)

        self._details_toggle = QToolButton()
        self._details_toggle.setCheckable(True)
        self._details_toggle.setChecked(False)
        self._details_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self._details_toggle.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self._details_toggle.setAutoRaise(True)
        self._details_toggle.setText(self.tr("Paint Details"))
        self._details_toggle.toggled.connect(self._on_details_toggled)
        layout.addWidget(self._details_toggle)

        details_body = QWidget()
        details_body_layout = QVBoxLayout(details_body)
        details_body_layout.setContentsMargins(0, 0, 0, 0)
        details_body_layout.setSpacing(4)

        self._stats_label = QLabel("")
        self._stats_label.setWordWrap(True)
        self._stats_label.setProperty("variant", "muted")
        details_body_layout.addWidget(self._stats_label)

        self._details_scroll = QScrollArea()
        self._details_scroll.setWidgetResizable(True)
        self._details_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._details_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._details_scroll.setMinimumHeight(72)
        self._details_scroll.setMaximumHeight(150)
        self._details_scroll.setWidget(details_body)
        self._details_scroll.setVisible(False)
        layout.addWidget(self._details_scroll)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._on_tool_selected(self._selected_tool)
        self._set_status(self.tr("Ready."), level="neutral")

    def _on_details_toggled(self, expanded: bool) -> None:
        if self._details_scroll is not None:
            self._details_scroll.setVisible(bool(expanded))
        if self._details_toggle is not None:
            self._details_toggle.setArrowType(
                Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
            )

    def _on_tool_selected(self, tool: str) -> None:
        self._selected_tool = str(tool)
        for value, button in self._tool_buttons.items():
            checked = value == self._selected_tool
            button.blockSignals(True)
            button.setChecked(checked)
            button.blockSignals(False)

    def _on_clear_all(self) -> None:
        self._try_apply_candidate([])

    def _on_cell_clicked(self, row: int, column: int) -> None:
        if row < 0 or column < 0:
            return
        candidate = apply_edit_to_explicit(
            self._state.explicit_cells,
            row=int(row),
            panel=int(column),
            value=self._selected_tool,
        )
        self._try_apply_candidate(candidate)

    def _run_full_validation(
        self,
        candidate: List[Dict[str, Any]],
        state: PaintState,
    ) -> List[str]:
        if self._validate_candidate is None:
            return []
        try:
            extra = self._validate_candidate(candidate, state)
        except Exception as exc:
            return [str(exc)]
        if not extra:
            return []
        return [str(item) for item in extra if str(item).strip()]

    def _try_apply_candidate(self, candidate: List[Dict[str, Any]]) -> None:
        state = build_paint_state(
            candidate,
            rows=self._rows,
            panel_count=self._panel_count,
            panels=self._panels,
            rules_config=self._rules_config,
        )
        errors = list(state.errors)
        errors.extend(self._run_full_validation(candidate, state))
        if errors:
            self._set_status(errors[0], level="error")
            return

        self._state = PaintState(
            explicit_cells=list(state.explicit_cells),
            derived_grid=[list(row) for row in state.derived_grid],
            lock_map=dict(state.lock_map),
            lock_payload=list(state.lock_payload),
            errors=[],
        )
        self._set_status(self.tr("Paint updated."), level="ok")
        self._render_from_state()

    def _set_status(self, message: str, *, level: str) -> None:
        if self._status_label is None:
            return
        self._status_label.setText(str(message))
        if level == "error":
            self._status_label.setProperty("validationState", "error")
        elif level == "ok":
            self._status_label.setProperty("validationState", "ok")
        else:
            self._status_label.setProperty("validationState", "neutral")

    def retranslate_ui(self) -> None:
        self.setWindowTitle(self.tr("Configure Paint Grid"))
        if self._instructions_label is not None:
            self._instructions_label.setText(
                self.tr(
                    "Select a tool, then click a cell. Angle tools paint to the left in the same row. "
                    "DROP paints to the right. NULL erases explicit paint."
                )
            )
        if self._tool_group is not None:
            self._tool_group.setTitle(self.tr("Tools"))
        if self._clear_button is not None:
            self._clear_button.setText(self.tr("Clear All"))
        if self._details_toggle is not None:
            self._details_toggle.setText(self.tr("Paint Details"))
        self._render_stats()
        self._try_apply_candidate(list(self._state.explicit_cells))

    def changeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate_ui()
        super().changeEvent(event)

    def _render_from_state(self) -> None:
        if self._table is None:
            return
        table = self._table

        explicit_keys = {
            (int(entry.get("row", -1)), int(entry.get("panel", -1)))
            for entry in self._state.explicit_cells
        }

        for r in range(self._rows):
            for p in range(self._panel_count):
                value = self._state.derived_grid[r][p]
                text = "" if value is None else str(value)
                item = table.item(r, p)
                if item is None:
                    item = QTableWidgetItem()
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    item.setFlags(
                        Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    )
                    table.setItem(r, p, item)

                item.setText(text)
                is_explicit = (r, p) in explicit_keys
                bg = _tool_color(value, explicit=is_explicit)
                item.setBackground(bg)

                font = QFont(item.font())
                font.setBold(is_explicit)
                font.setItalic(bool(value) and not is_explicit)
                item.setFont(font)

                if value == DROP_TOKEN:
                    item.setForeground(QColor("#111111"))
                elif value is None:
                    item.setForeground(QColor("#333333"))
                else:
                    item.setForeground(
                        QColor("#FFFFFF") if is_explicit else QColor("#111111")
                    )

        self._render_stats()

    def _render_stats(self) -> None:
        if self._stats_label is None:
            return
        lines: List[str] = []
        for p, panel in enumerate(self._panels):
            name = str(panel.get("name") or f"P{p + 1}")
            target_map = {
                "0": int(panel.get("count0", 0) or 0),
                "90": int(panel.get("count90", 0) or 0),
                "+45": int(panel.get("count45", 0) or 0),
                "-45": int(panel.get("countm45", 0) or 0),
            }
            used_map = {"0": 0, "90": 0, "+45": 0, "-45": 0}
            drops = 0
            for r in range(self._rows):
                value = self._state.derived_grid[r][p]
                if value is None:
                    continue
                if value == DROP_TOKEN:
                    drops += 1
                    continue
                if value in used_map:
                    used_map[value] += 1
            lines.append(
                self.tr(
                    "{name}: 0 {u0}/{t0}, 90 {u90}/{t90}, +45 {u45}/{t45}, -45 {um45}/{tm45}, DROP {drop}"
                ).format(
                    name=name,
                    u0=used_map["0"],
                    t0=target_map["0"],
                    u90=used_map["90"],
                    t90=target_map["90"],
                    u45=used_map["+45"],
                    t45=target_map["+45"],
                    um45=used_map["-45"],
                    tm45=target_map["-45"],
                    drop=drops,
                )
            )
        lines.append(
            self.tr("Locked cells: {count}").format(count=len(self._state.lock_payload))
        )
        self._stats_label.setText("\n".join(lines))

    def _on_accept(self) -> None:
        if self._state.errors:
            self._set_status(self._state.errors[0], level="error")
            return
        self.accept()

    def explicit_cells(self) -> List[Dict[str, Any]]:
        return [dict(entry) for entry in self._state.explicit_cells]

    def derived_locks(self) -> List[Dict[str, Any]]:
        return [dict(entry) for entry in self._state.lock_payload]


__all__ = ["PaintGridDialog"]
