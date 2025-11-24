"""
Visual Matrix Designer - Interactive Editor UI (The Face)

This module provides high-performance Qt-based UI components for the Visual Matrix Designer.
Uses the Model-View-Delegate pattern for optimal performance with large grids (20,000+ cells).

Performance Target: 60 FPS during scroll and paint operations.
Architecture: QAbstractTableModel + QTableView + Custom Paint Behavior

Author: Boeing Composite Optimizer Team
"""

from __future__ import annotations

from typing import Any, Optional, Dict
from PySide6.QtCore import (
    Qt, QAbstractTableModel, QModelIndex, Signal, QPoint, QEvent
)
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QMouseEvent
from PySide6.QtWidgets import (
    QTableView, QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
    QToolBar, QButtonGroup, QAbstractItemView, QHeaderView, QLabel,
    QSizePolicy, QWidget, QSpinBox, QGroupBox, QGridLayout
)

from core.matrix_model import (
    MatrixBlueprint, CellState,
    FREE, FORCED_EMPTY, LOCKED_0, LOCKED_90, LOCKED_45, LOCKED_M45
)

# Import color scheme from existing styles
try:
    from ui.styles import (
        TUSAS_RED, STATUS_INFO, STATUS_WARNING, STATUS_SUCCESS, STATUS_ERROR,
        DARK_GREY, TEXT_WHITE, SURFACE_DARK, BORDER_LIGHT, BORDER_ACCENT,
        PANEL_BG, VIS_PRIMARY, TEXT_MUTED
    )
except ImportError:
    # Fallback colors if styles.py is not available
    TUSAS_RED = "#E22019"
    STATUS_INFO = "#17a2b8"
    STATUS_WARNING = "#ffc107"
    STATUS_SUCCESS = "#28a745"
    STATUS_ERROR = "#dc3545"
    DARK_GREY = "#2D2926"
    TEXT_WHITE = "#FFFFFF"
    SURFACE_DARK = "#161b26"
    BORDER_LIGHT = "#404558"
    BORDER_ACCENT = "#506080"
    PANEL_BG = "#1a1f2e"
    VIS_PRIMARY = "#00d4ff"
    TEXT_MUTED = "#A0A8B0"


# ============================================================================
# COLOR MAPPINGS FOR CELL STATES
# ============================================================================

# Background colors for each cell state
CELL_COLORS: Dict[int, QColor] = {
    FREE: QColor(TEXT_WHITE),                    # White - Free for GA
    FORCED_EMPTY: QColor(DARK_GREY),             # Dark Grey - Void/Dropped
    LOCKED_0: QColor(TUSAS_RED),                 # Red - 0° orientation
    LOCKED_90: QColor(STATUS_INFO),              # Blue/Cyan - 90° orientation
    LOCKED_45: QColor(STATUS_WARNING),           # Yellow - +45° orientation
    LOCKED_M45: QColor(STATUS_SUCCESS)           # Green - -45° orientation
}

# Text labels for orientations
ORIENTATION_LABELS: Dict[int, str] = {
    FREE: "",
    FORCED_EMPTY: "✖",
    LOCKED_0: "0°",
    LOCKED_90: "90°",
    LOCKED_45: "+45°",
    LOCKED_M45: "-45°"
}


# ============================================================================
# MODEL: QAbstractTableModel Implementation
# ============================================================================

class MatrixModel(QAbstractTableModel):
    """
    High-performance table model for the Visual Matrix Designer.

    This model connects the NumPy-backed MatrixBlueprint to Qt's view system.
    Optimized for minimal overhead during paint operations.

    Performance Characteristics:
        - data() must be O(1) - direct NumPy array access
        - No complex calculations in data() method
        - Signals used sparingly to avoid overhead
    """

    def __init__(self, blueprint: MatrixBlueprint, parent: Optional[QWidget] = None) -> None:
        """
        Initialize the model with a MatrixBlueprint.

        Args:
            blueprint: The underlying data structure
            parent: Parent QObject (optional)

        Time Complexity: O(1)
        """
        super().__init__(parent)
        self.blueprint = blueprint

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """
        Return the number of rows (plies).

        Args:
            parent: Parent index (unused for table models)

        Returns:
            int: Number of rows

        Time Complexity: O(1)
        """
        if parent.isValid():
            return 0
        return self.blueprint.max_plies

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """
        Return the number of columns (panels).

        Args:
            parent: Parent index (unused for table models)

        Returns:
            int: Number of columns

        Time Complexity: O(1)
        """
        if parent.isValid():
            return 0
        return self.blueprint.num_panels

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        """
        Return data for the specified index and role.

        CRITICAL: This method is called THOUSANDS of times during scroll/paint.
        Must be O(1) with minimal overhead.

        Args:
            index: Model index (row, column)
            role: Qt role (DisplayRole, BackgroundRole, etc.)

        Returns:
            Data for the specified role, or None

        Time Complexity: O(1) - direct array access
        """
        if not index.isValid():
            return None

        row = index.row()
        col = index.column()

        # Bounds check (should never fail with valid index)
        if row < 0 or row >= self.blueprint.max_plies:
            return None
        if col < 0 or col >= self.blueprint.num_panels:
            return None

        # Get cell value from NumPy array (O(1) operation)
        cell_value = self.blueprint.grid[row, col]

        # Display role: show orientation label
        if role == Qt.DisplayRole:
            return ORIENTATION_LABELS.get(cell_value, "")

        # Background role: return color brush
        elif role == Qt.BackgroundRole:
            color = CELL_COLORS.get(cell_value, QColor(TEXT_WHITE))
            return QBrush(color)

        # Text alignment: center all text
        elif role == Qt.TextAlignmentRole:
            return Qt.AlignCenter

        # Foreground (text color): dark text for light backgrounds, light for dark
        elif role == Qt.ForegroundRole:
            if cell_value in (FREE, LOCKED_45):  # Light backgrounds
                return QBrush(QColor("#000000"))
            else:  # Dark backgrounds
                return QBrush(QColor(TEXT_WHITE))

        return None

    def setData(self, index: QModelIndex, value: Any, role: int = Qt.EditRole) -> bool:
        """
        Set data for the specified index.

        Args:
            index: Model index (row, column)
            value: New cell state value (int)
            role: Qt role (typically EditRole)

        Returns:
            bool: True if data was set successfully

        Time Complexity: O(1) - direct array write + signal emit
        """
        if not index.isValid():
            return False

        if role != Qt.EditRole:
            return False

        row = index.row()
        col = index.column()

        # Bounds check
        if row < 0 or row >= self.blueprint.max_plies:
            return False
        if col < 0 or col >= self.blueprint.num_panels:
            return False

        # Validate the new value
        try:
            new_value = int(value)
            if new_value < -2 or new_value > 3:
                return False
        except (TypeError, ValueError):
            return False

        # Update NumPy array
        self.blueprint.grid[row, col] = new_value

        # Emit signal to update view
        self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.BackgroundRole])

        return True

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        """
        Return item flags for the specified index.

        Args:
            index: Model index

        Returns:
            Qt.ItemFlag: Flags indicating the item is enabled and selectable

        Time Complexity: O(1)
        """
        if not index.isValid():
            return Qt.NoItemFlags

        return Qt.ItemIsEnabled | Qt.ItemIsSelectable

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:
        """
        Return header data for rows and columns.

        Args:
            section: Row or column number
            orientation: Horizontal (columns) or Vertical (rows)
            role: Qt role

        Returns:
            Header label or None

        Time Complexity: O(1)
        """
        if role == Qt.DisplayRole:
            if orientation == Qt.Horizontal:
                return f"P{section + 1}"  # Panel 1, Panel 2, ...
            else:
                return f"{section + 1}"  # Ply 1, Ply 2, ...
        return None


# ============================================================================
# VIEW: Custom QTableView with Paint Interaction
# ============================================================================

class MatrixTable(QTableView):
    """
    High-performance table view with "paint brush" interaction mode.

    Allows users to paint cell states by dragging the mouse, similar to
    Excel or image editing software.

    Performance Optimizations:
        - Pixel-based scrolling for smooth motion
        - Fixed column width for consistent rendering
        - Mouse tracking for responsive paint behavior
    """

    # Signal emitted when a cell is painted
    cell_painted = Signal(int, int, int)  # (row, col, new_state)

    def __init__(self, model: MatrixModel, parent: Optional[QWidget] = None) -> None:
        """
        Initialize the table view with optimized settings.

        Args:
            model: The MatrixModel instance
            parent: Parent widget (optional)

        Time Complexity: O(1)
        """
        super().__init__(parent)

        # Set the model
        self.setModel(model)

        # Current paint tool state (what gets painted when dragging)
        self._active_tool: int = FREE
        self._is_painting: bool = False

        # ===== PERFORMANCE OPTIMIZATIONS =====

        # Pixel-based scrolling for smooth 60 FPS
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)

        # Fixed column width for consistent rendering performance
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.horizontalHeader().setDefaultSectionSize(50)

        # Compact row height
        self.verticalHeader().setDefaultSectionSize(25)

        # Disable grid lines for cleaner look and faster painting
        self.setShowGrid(True)
        self.setGridStyle(Qt.SolidLine)

        # Enable mouse tracking for hover/paint behavior
        self.setMouseTracking(True)

        # Selection behavior
        self.setSelectionMode(QAbstractItemView.SingleSelection)

        # ===== STYLING =====
        self.setStyleSheet(f"""
            QTableView {{
                background-color: {SURFACE_DARK};
                gridline-color: {BORDER_LIGHT};
                border: 2px solid {BORDER_LIGHT};
                border-radius: 4px;
                selection-background-color: {VIS_PRIMARY};
            }}

            QTableView::item {{
                border: none;
                padding: 2px;
            }}

            QHeaderView::section {{
                background-color: {PANEL_BG};
                color: {TEXT_WHITE};
                padding: 4px;
                border: 1px solid {BORDER_LIGHT};
                font-weight: bold;
                font-size: 10px;
            }}
        """)

    def set_active_tool(self, tool_state: int) -> None:
        """
        Set the active paint tool (what gets painted when dragging).

        Args:
            tool_state: CellState value (e.g., LOCKED_0, FREE, etc.)

        Time Complexity: O(1)
        """
        if tool_state < -2 or tool_state > 3:
            raise ValueError(f"Invalid tool state: {tool_state}")
        self._active_tool = tool_state

    def get_active_tool(self) -> int:
        """
        Get the current active tool state.

        Returns:
            int: Current tool state

        Time Complexity: O(1)
        """
        return self._active_tool

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Handle mouse press - start painting.

        Args:
            event: Mouse event

        Time Complexity: O(1)
        """
        if event.button() == Qt.LeftButton:
            self._is_painting = True
            self._paint_at_position(event.pos())

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Handle mouse move - continue painting if button is held.

        Args:
            event: Mouse event

        Time Complexity: O(1) per cell painted
        """
        if self._is_painting and event.buttons() & Qt.LeftButton:
            self._paint_at_position(event.pos())

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """
        Handle mouse release - stop painting.

        Args:
            event: Mouse event

        Time Complexity: O(1)
        """
        if event.button() == Qt.LeftButton:
            self._is_painting = False

        super().mouseReleaseEvent(event)

    def _paint_at_position(self, pos: QPoint) -> None:
        """
        Paint the cell at the given position with the active tool.

        Args:
            pos: Mouse position in widget coordinates

        Time Complexity: O(1) - single cell update
        """
        # Get the index under the cursor
        index = self.indexAt(pos)

        if not index.isValid():
            return

        # Update the model (which updates the NumPy array)
        model = self.model()
        if isinstance(model, MatrixModel):
            success = model.setData(index, self._active_tool, Qt.EditRole)
            if success:
                self.cell_painted.emit(index.row(), index.column(), self._active_tool)


# ============================================================================
# DIALOG: Complete Editor Dialog with Toolbar
# ============================================================================

class MatrixEditorDialog(QDialog):
    """
    Complete Visual Matrix Designer dialog.

    Provides:
        - Toolbar with paint tool buttons
        - Interactive matrix table
        - Validation and action buttons
    """

    def __init__(
        self,
        blueprint: MatrixBlueprint,
        parent: Optional[QWidget] = None
    ) -> None:
        """
        Initialize the editor dialog.

        Args:
            blueprint: The MatrixBlueprint to edit
            parent: Parent widget (optional)

        Time Complexity: O(1) - UI construction
        """
        super().__init__(parent)

        self.blueprint = blueprint
        self.model = MatrixModel(blueprint)
        self.table = MatrixTable(self.model)

        # Track currently selected panel for target settings
        self.current_panel_idx: int = 0

        # Track ply count spinboxes (one per panel)
        self.ply_count_spinboxes: Dict[int, QSpinBox] = {}

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self) -> None:
        """
        Set up the user interface layout.

        Time Complexity: O(1)
        """
        self.setWindowTitle("Visual Matrix Designer")
        self.setMinimumSize(1000, 600)

        # Main layout
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # ===== TITLE SECTION =====
        title_label = QLabel("📐 Visual Matrix Designer")
        title_label.setStyleSheet(f"""
            QLabel {{
                color: {TEXT_WHITE};
                font-size: 18px;
                font-weight: bold;
                padding: 10px;
                background-color: {PANEL_BG};
                border-radius: 4px;
            }}
        """)
        layout.addWidget(title_label)

        # ===== TOOLBAR SECTION =====
        toolbar = self._create_toolbar()
        layout.addWidget(toolbar)

        # ===== PLY COUNT PANEL SECTION =====
        self.ply_count_panel_widget = self._create_ply_count_panel()
        layout.addWidget(self.ply_count_panel_widget)

        # ===== TABLE SECTION =====
        layout.addWidget(self.table, stretch=1)

        # ===== PANEL TARGET SETTINGS SECTION =====
        self.target_panel_widget = self._create_target_panel()
        layout.addWidget(self.target_panel_widget)

        # ===== INFO SECTION =====
        self.info_label = QLabel()
        self._update_info_label()
        self.info_label.setStyleSheet(f"""
            QLabel {{
                color: {TEXT_MUTED};
                font-size: 10px;
                padding: 5px;
            }}
        """)
        layout.addWidget(self.info_label)

        # ===== BOTTOM BUTTONS =====
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        validate_btn = QPushButton("✓ Validate Blueprint")
        validate_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {STATUS_SUCCESS};
                color: {TEXT_WHITE};
                font-weight: bold;
                padding: 10px 20px;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background-color: #32cd32;
            }}
        """)
        validate_btn.clicked.connect(self._validate_blueprint)
        button_layout.addWidget(validate_btn)

        reset_btn = QPushButton("↻ Reset All")
        reset_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {STATUS_WARNING};
                color: #000000;
                font-weight: bold;
                padding: 10px 20px;
                border-radius: 4px;
            }}
        """)
        reset_btn.clicked.connect(self._reset_blueprint)
        button_layout.addWidget(reset_btn)

        close_btn = QPushButton("✖ Close")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

    def _create_toolbar(self) -> QWidget:
        """
        Create the toolbar with paint tool buttons.

        Returns:
            QWidget: Toolbar widget

        Time Complexity: O(1)
        """
        toolbar_widget = QWidget()
        toolbar_layout = QHBoxLayout(toolbar_widget)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)

        label = QLabel("Paint Tool:")
        label.setStyleSheet(f"color: {TEXT_WHITE}; font-weight: bold;")
        toolbar_layout.addWidget(label)

        # Button group for exclusive selection
        self.tool_button_group = QButtonGroup(self)
        self.tool_button_group.setExclusive(True)

        # Tool buttons
        tools = [
            (FREE, "⬜ Free", TEXT_WHITE, "#555555"),
            (FORCED_EMPTY, "✖ Empty", DARK_GREY, TEXT_WHITE),
            (LOCKED_0, "0°", TUSAS_RED, TEXT_WHITE),
            (LOCKED_90, "90°", STATUS_INFO, TEXT_WHITE),
            (LOCKED_45, "+45°", STATUS_WARNING, "#000000"),
            (LOCKED_M45, "-45°", STATUS_SUCCESS, TEXT_WHITE),
        ]

        for state, label, bg_color, text_color in tools:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("tool_state", state)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {bg_color};
                    color: {text_color};
                    border: 2px solid {BORDER_LIGHT};
                    border-radius: 4px;
                    padding: 8px 16px;
                    font-weight: bold;
                    min-width: 80px;
                }}
                QPushButton:checked {{
                    border: 3px solid {VIS_PRIMARY};
                    background-color: {bg_color};
                }}
                QPushButton:hover {{
                    border: 2px solid {VIS_PRIMARY};
                }}
            """)

            # Set default tool (FREE)
            if state == FREE:
                btn.setChecked(True)

            self.tool_button_group.addButton(btn)
            toolbar_layout.addWidget(btn)

        toolbar_layout.addStretch()

        return toolbar_widget

    def _create_ply_count_panel(self) -> QWidget:
        """
        Create a row of spinboxes to set total ply counts per panel.

        This panel allows users to define how many plies each panel should have.
        When a user sets a ply count, the grid is automatically updated:
        - Rows 0 to (count-1) are kept as is or set to FREE (if previously FORCED_EMPTY)
        - Rows count to max_plies are set to FORCED_EMPTY (grayed out)

        Returns:
            QWidget: Ply count panel widget

        Time Complexity: O(num_panels) for spinbox creation

        Example Behavior:
            User sets Panel 1 ply count to 40:
            - Rows 0-39 in Panel 1: Active (FREE or LOCKED states allowed)
            - Rows 40-max_plies in Panel 1: FORCED_EMPTY (grayed out, unavailable)

        UI Layout:
            [Ply Counts:]  [P1: ▼ 50]  [P2: ▼ 45]  [P3: ▼ 40]  ...
        """
        # Main container
        container = QWidget()
        container.setStyleSheet(f"""
            QWidget {{
                background-color: {PANEL_BG};
                border: 2px solid {BORDER_LIGHT};
                border-radius: 4px;
                padding: 8px;
            }}
        """)

        layout = QHBoxLayout(container)
        layout.setSpacing(12)
        layout.setContentsMargins(10, 8, 10, 8)

        # Label
        label = QLabel("🔢 Ply Counts per Panel:")
        label.setStyleSheet(f"""
            QLabel {{
                color: {VIS_PRIMARY};
                font-weight: bold;
                font-size: 12px;
            }}
        """)
        layout.addWidget(label)

        # Create spinbox for each panel
        for panel_idx in range(self.blueprint.num_panels):
            # Panel label
            panel_label = QLabel(f"P{panel_idx + 1}:")
            panel_label.setStyleSheet(f"color: {TEXT_WHITE}; font-weight: bold;")
            layout.addWidget(panel_label)

            # Spinbox
            spinbox = QSpinBox()
            spinbox.setRange(1, self.blueprint.max_plies)
            spinbox.setValue(self.blueprint.max_plies)  # Default: full height
            spinbox.setSuffix(" plies")
            spinbox.setProperty("panel_idx", panel_idx)

            spinbox.setStyleSheet(f"""
                QSpinBox {{
                    background-color: #2a2f3a;
                    color: {TEXT_WHITE};
                    border: 1px solid {BORDER_LIGHT};
                    border-radius: 3px;
                    padding: 4px 8px;
                    min-width: 100px;
                    font-size: 11px;
                }}
                QSpinBox::up-button, QSpinBox::down-button {{
                    background-color: #3a3f4a;
                    border: 1px solid {BORDER_LIGHT};
                    width: 16px;
                }}
                QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
                    background-color: {VIS_PRIMARY};
                }}
            """)

            # Connect signal
            spinbox.valueChanged.connect(self._on_ply_count_changed)

            self.ply_count_spinboxes[panel_idx] = spinbox
            layout.addWidget(spinbox)

        layout.addStretch()

        return container

    def _on_ply_count_changed(self, value: int) -> None:
        """
        Handle ply count spinbox changes and update the grid.

        When a user changes a panel's ply count:
        1. Rows 0 to (value-1): Become active (if FORCED_EMPTY, convert to FREE)
        2. Rows value to max_plies: Become FORCED_EMPTY (grayed out)
        3. Locked cells in active region are preserved
        4. Table is refreshed to show visual changes

        Args:
            value: New ply count value

        Time Complexity: O(max_plies) - single column update
        """
        # Get the panel index from sender
        spinbox = self.sender()
        if spinbox is None:
            return

        panel_idx = spinbox.property("panel_idx")
        if panel_idx is None:
            return

        # Update grid for this panel
        ply_count = value
        max_plies = self.blueprint.max_plies

        # Active region: Rows 0 to (ply_count - 1)
        for row_idx in range(ply_count):
            cell_value = self.blueprint.grid[row_idx, panel_idx]
            if cell_value == FORCED_EMPTY:
                # Expand the active region
                self.blueprint.grid[row_idx, panel_idx] = FREE

        # Inactive region: Rows ply_count to max_plies
        for row_idx in range(ply_count, max_plies):
            self.blueprint.grid[row_idx, panel_idx] = FORCED_EMPTY

        # Refresh table display
        top_left = self.model.index(0, panel_idx)
        bottom_right = self.model.index(max_plies - 1, panel_idx)
        self.model.dataChanged.emit(top_left, bottom_right)

        # Update info label
        self._update_info_label()

    def _create_target_panel(self) -> QWidget:
        """
        Create the Panel Target Settings panel.

        This panel allows users to define numeric target counts for each orientation
        per panel. It shows the currently selected panel and provides spinboxes
        for each orientation with real-time locked vs target statistics.

        Returns:
            QWidget: Target settings panel widget

        Time Complexity: O(1)
        """
        from PySide6.QtWidgets import QGroupBox, QGridLayout, QSpinBox

        # Main group box
        group_box = QGroupBox("⚙ Panel Target Settings")
        group_box.setStyleSheet(f"""
            QGroupBox {{
                background-color: {PANEL_BG};
                border: 2px solid {BORDER_LIGHT};
                border-radius: 4px;
                margin-top: 12px;
                padding-top: 16px;
                font-weight: bold;
                font-size: 12px;
                color: {TEXT_WHITE};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 12px;
                top: 4px;
                color: {VIS_PRIMARY};
                background-color: {PANEL_BG};
                padding: 2px 8px;
                border: 1px solid {BORDER_ACCENT};
                border-radius: 3px;
            }}
        """)

        layout = QGridLayout(group_box)
        layout.setSpacing(10)

        # Current panel label
        self.current_panel_label = QLabel("Current Panel: P1")
        self.current_panel_label.setStyleSheet(f"""
            QLabel {{
                color: {VIS_PRIMARY};
                font-size: 13px;
                font-weight: bold;
            }}
        """)
        layout.addWidget(self.current_panel_label, 0, 0, 1, 4)

        # Instructions
        instructions = QLabel("Click any cell in the matrix to select a panel, then set target counts below:")
        instructions.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        instructions.setWordWrap(True)
        layout.addWidget(instructions, 1, 0, 1, 4)

        # Orientation target inputs (row 2)
        orientations = [
            (0, "0°", TUSAS_RED),
            (1, "90°", STATUS_INFO),
            (2, "+45°", STATUS_WARNING),
            (3, "-45°", STATUS_SUCCESS)
        ]

        self.target_spinboxes = {}
        self.target_stat_labels = {}

        for col_idx, (orient_value, orient_label, color) in enumerate(orientations):
            # Label
            label = QLabel(orient_label)
            label.setStyleSheet(f"""
                QLabel {{
                    color: {color};
                    font-weight: bold;
                    font-size: 12px;
                }}
            """)
            layout.addWidget(label, 2, col_idx)

            # SpinBox
            spinbox = QSpinBox()
            spinbox.setRange(0, 200)  # 0 means no constraint
            spinbox.setValue(0)
            spinbox.setPrefix("Target: ")
            spinbox.setSpecialValueText("No Limit")
            spinbox.setProperty("orientation", orient_value)
            spinbox.valueChanged.connect(self._on_target_changed)
            self.target_spinboxes[orient_value] = spinbox
            layout.addWidget(spinbox, 3, col_idx)

            # Stats label (Locked: X / Target: Y)
            stat_label = QLabel("Locked: 0")
            stat_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
            self.target_stat_labels[orient_value] = stat_label
            layout.addWidget(stat_label, 4, col_idx)

        return group_box

    def _connect_signals(self) -> None:
        """
        Connect signals to slots.

        Time Complexity: O(1)
        """
        # When tool button is clicked, update the active tool
        self.tool_button_group.buttonClicked.connect(self._on_tool_changed)

        # When cell is painted, update info label and target stats
        self.table.cell_painted.connect(self._on_cell_painted)

        # When cell is clicked, update panel selection
        self.table.clicked.connect(self._on_cell_clicked)

    def _on_tool_changed(self, button: QPushButton) -> None:
        """
        Handle tool button click.

        Args:
            button: The clicked button

        Time Complexity: O(1)
        """
        tool_state = button.property("tool_state")
        self.table.set_active_tool(tool_state)

    def _on_cell_painted(self, row: int, col: int, state: int) -> None:
        """
        Handle cell painted event.

        Args:
            row: Row index
            col: Column index
            state: New cell state

        Time Complexity: O(1)
        """
        self._update_info_label()
        self._update_target_stats()

    def _on_cell_clicked(self, index: QModelIndex) -> None:
        """
        Handle cell click - update panel selection for target settings.

        Args:
            index: Model index of clicked cell

        Time Complexity: O(n) - counts locked cells in panel
        """
        if not index.isValid():
            return

        panel_idx = index.column()
        self.current_panel_idx = panel_idx
        self._update_target_panel_for_panel(panel_idx)

    def _on_target_changed(self, value: int) -> None:
        """
        Handle target count spinbox value change.

        Updates the blueprint's target_counts dictionary with the new value.

        Args:
            value: New target count value

        Time Complexity: O(1)
        """
        sender = self.sender()
        if not isinstance(sender, QWidget):
            return

        orientation = sender.property("orientation")
        if orientation is None:
            return

        # Update the blueprint's target counts
        key = (self.current_panel_idx, orientation)

        if value == 0:
            # Remove constraint if value is 0 (no limit)
            self.blueprint.target_counts.pop(key, None)
        else:
            self.blueprint.target_counts[key] = value

        # Update stats display
        self._update_target_stats()

    def _update_target_panel_for_panel(self, panel_idx: int) -> None:
        """
        Update the target panel UI to show settings for the specified panel.

        Loads target counts from blueprint and updates spinboxes and stats.

        Args:
            panel_idx: Panel column index

        Time Complexity: O(n) - counts locked cells in panel
        """
        # Update label
        self.current_panel_label.setText(f"Current Panel: P{panel_idx + 1}")

        # Load target counts and update spinboxes
        for orientation in [0, 1, 2, 3]:
            key = (panel_idx, orientation)
            target_count = self.blueprint.target_counts.get(key, 0)

            # Block signals to avoid triggering _on_target_changed
            spinbox = self.target_spinboxes[orientation]
            spinbox.blockSignals(True)
            spinbox.setValue(target_count)
            spinbox.blockSignals(False)

        # Update stats
        self._update_target_stats()

    def _update_target_stats(self) -> None:
        """
        Update the locked vs target statistics labels for the current panel.

        Time Complexity: O(n) - counts locked cells in panel
        """
        panel_idx = self.current_panel_idx

        if panel_idx < 0 or panel_idx >= self.blueprint.num_panels:
            return

        # Count locked cells per orientation in current panel
        orientation_counts = {0: 0, 1: 0, 2: 0, 3: 0}

        for row_idx in range(self.blueprint.max_plies):
            cell_value = self.blueprint.grid[row_idx, panel_idx]
            if cell_value in orientation_counts:
                orientation_counts[cell_value] += 1

        # Update stat labels
        for orientation in [0, 1, 2, 3]:
            locked_count = orientation_counts[orientation]
            target_count = self.blueprint.target_counts.get((panel_idx, orientation), 0)

            if target_count > 0:
                # Show both locked and target
                stat_text = f"Locked: {locked_count} / Target: {target_count}"

                # Color code: red if exceeded, green if OK
                if locked_count > target_count:
                    color = STATUS_ERROR
                elif locked_count == target_count:
                    color = STATUS_SUCCESS
                else:
                    color = TEXT_MUTED
            else:
                # No constraint set
                stat_text = f"Locked: {locked_count} (No limit)"
                color = TEXT_MUTED

            label = self.target_stat_labels[orientation]
            label.setText(stat_text)
            label.setStyleSheet(f"color: {color}; font-size: 10px;")

    def _update_info_label(self) -> None:
        """
        Update the info label with current statistics.

        Time Complexity: O(n*m) - scans entire grid
        """
        stats = self.blueprint.get_statistics()
        info_text = (
            f"Grid: {self.blueprint.max_plies}×{self.blueprint.num_panels} | "
            f"Locked: {stats['locked_cells']} ({stats['percent_locked']:.1f}%) | "
            f"Free: {stats['free_cells']} | "
            f"Empty: {stats['empty_cells']} | "
            f"0°: {stats['orientation_counts']['0°']} | "
            f"90°: {stats['orientation_counts']['90°']} | "
            f"+45°: {stats['orientation_counts']['+45°']} | "
            f"-45°: {stats['orientation_counts']['-45°']}"
        )
        self.info_label.setText(info_text)

    def _validate_blueprint(self) -> None:
        """
        Validate the blueprint and show result dialog.

        Time Complexity: O(n*m)
        """
        is_valid, error_msg = self.blueprint.validate()

        if is_valid:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(
                self,
                "Validation Successful",
                "✓ Blueprint validation passed!\n\nAll cell states are valid."
            )
        else:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self,
                "Validation Failed",
                f"✖ Blueprint validation failed:\n\n{error_msg}"
            )

    def _reset_blueprint(self) -> None:
        """
        Reset the blueprint to all FREE cells.

        Time Complexity: O(1) + O(n*m) for view update
        """
        from PySide6.QtWidgets import QMessageBox

        reply = QMessageBox.question(
            self,
            "Reset Blueprint",
            "Are you sure you want to reset all cells to FREE?\n\nThis cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.blueprint.reset()

            # Force model to update the view
            self.model.beginResetModel()
            self.model.endResetModel()

            self._update_info_label()
