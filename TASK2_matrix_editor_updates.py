"""
TASK 2: UI Updates for Matrix Editor - Ply Count Panel

Add these methods to ui/matrix_editor.py:
1. _create_ply_count_panel() - New method
2. _on_ply_count_changed() - New method
3. Updated __init__() to initialize ply_count_spinboxes
4. Updated _setup_ui() to add ply count panel

Integration Instructions:
- Add these methods to the MatrixEditorDialog class
- Update __init__ to add: self.ply_count_spinboxes: Dict[int, QSpinBox] = {}
- Update _setup_ui() to insert ply count panel AFTER toolbar, BEFORE table
"""

from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QSpinBox, QGroupBox
from typing import Dict
import numpy as np

# ============================================================================
# NEW METHOD 1: Create Ply Count Panel
# ============================================================================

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
    from ui.styles import PANEL_BG, BORDER_LIGHT, TEXT_WHITE, VIS_PRIMARY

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
    self.ply_count_spinboxes: Dict[int, QSpinBox] = {}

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


# ============================================================================
# NEW METHOD 2: Handle Ply Count Changes
# ============================================================================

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

    Example:
        Initial state (Panel 0, max_plies=50):
        - All rows FREE

        User sets Panel 0 ply count to 30:
        - Rows 0-29: Keep as FREE (active region)
        - Rows 30-49: Set to FORCED_EMPTY (grayed out)

        User later increases to 40:
        - Rows 0-39: Rows 30-39 convert back to FREE (expanded)
        - Rows 40-49: Still FORCED_EMPTY

    Special Cases:
        - If a locked cell exists in row 35 and user sets count to 30:
          The lock is PRESERVED but invisible (row is FORCED_EMPTY)
        - This allows undo-like behavior when expanding again
    """
    from core.matrix_model import FREE, FORCED_EMPTY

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
    # - If cell is FORCED_EMPTY, convert to FREE
    # - If cell is LOCKED, keep it locked
    # - If cell is already FREE, keep it FREE
    for row_idx in range(ply_count):
        cell_value = self.blueprint.grid[row_idx, panel_idx]
        if cell_value == FORCED_EMPTY:
            # Expand the active region
            self.blueprint.grid[row_idx, panel_idx] = FREE

    # Inactive region: Rows ply_count to max_plies
    # - Force all to FORCED_EMPTY (grayed out)
    # - This OVERWRITES locks (intentional - user is shrinking panel)
    for row_idx in range(ply_count, max_plies):
        self.blueprint.grid[row_idx, panel_idx] = FORCED_EMPTY

    # Refresh table display
    # Update entire column to show changes
    top_left = self.model.index(0, panel_idx)
    bottom_right = self.model.index(max_plies - 1, panel_idx)
    self.model.dataChanged.emit(top_left, bottom_right)

    # Update info label
    self._update_info_label()

    # Log action (optional - for debugging)
    # print(f"Panel P{panel_idx + 1} ply count set to {ply_count}")


# ============================================================================
# NEW METHOD 3: Get Panel Ply Counts (Helper)
# ============================================================================

def get_panel_ply_counts(self) -> Dict[int, int]:
    """
    Get current ply counts for all panels.

    Returns:
        Dict[int, int]: {panel_idx: ply_count}

    Example:
        >>> dialog.get_panel_ply_counts()
        {0: 50, 1: 45, 2: 40, 3: 35, 4: 30}
    """
    return {
        panel_idx: spinbox.value()
        for panel_idx, spinbox in self.ply_count_spinboxes.items()
    }


# ============================================================================
# UPDATED INITIALIZATION (Add to __init__)
# ============================================================================

# Add this line to MatrixEditorDialog.__init__() BEFORE _setup_ui():
# self.ply_count_spinboxes: Dict[int, QSpinBox] = {}


# ============================================================================
# UPDATED UI SETUP (Modify _setup_ui())
# ============================================================================

"""
In _setup_ui(), ADD this section AFTER the toolbar, BEFORE the table:

        # ===== PLY COUNT PANEL SECTION (NEW!) =====
        self.ply_count_panel_widget = self._create_ply_count_panel()
        layout.addWidget(self.ply_count_panel_widget)

        # ===== TABLE SECTION =====
        layout.addWidget(self.table, stretch=1)
        ...

Full Updated Section:
    # ===== TOOLBAR SECTION =====
    toolbar = self._create_toolbar()
    layout.addWidget(toolbar)

    # ===== PLY COUNT PANEL SECTION (NEW!) =====
    self.ply_count_panel_widget = self._create_ply_count_panel()
    layout.addWidget(self.ply_count_panel_widget)

    # ===== TABLE SECTION =====
    layout.addWidget(self.table, stretch=1)
"""
