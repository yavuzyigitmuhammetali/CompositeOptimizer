"""
TUSAŞ/Boeing Digital Cockpit Main Window - Phase 9.6.1
Configuration Studio with Hybrid Control System.

Phase 9.6.1 Updates:
- Compact layout with reduced whitespace
- Scrollable Configuration Studio
- Smaller header for better space utilization
"""
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QSpinBox, QCheckBox, QPushButton, QTextEdit, QProgressBar,
    QMessageBox, QSplitter, QFrame, QComboBox, QTabWidget, QRadioButton,
    QButtonGroup, QSlider, QDoubleSpinBox, QSizePolicy, QScrollArea
)
from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QFont

import matplotlib
matplotlib.use('QtAgg')
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
import numpy as np
from matplotlib.colors import ListedColormap

from core.rules import RuleConfig, InputValidator
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45
from ui.worker import OptimizationWorker
from ui.styles import get_stylesheet, get_header_style, DEEP_SPACE, TEXT_MUTED
from ui.i18n import LanguageManager, tr


# ============================================================================
# MATPLOTLIB CANVAS WIDGET
# ============================================================================

class MatplotlibCanvas(FigureCanvasQTAgg):
    """Embedded Matplotlib Figure with dark aerospace theme."""

    def __init__(self, parent=None, width=8, height=6, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor=DEEP_SPACE)
        self.axes = self.fig.add_subplot(111)
        self.axes.set_facecolor(DEEP_SPACE)
        super().__init__(self.fig)
        self.setParent(parent)
        self._show_placeholder(tr('PLACEHOLDER_VIS'))

    def _show_placeholder(self, text: str, color: str = TEXT_MUTED):
        """Show placeholder text on canvas."""
        self.axes.clear()
        self.axes.set_facecolor(DEEP_SPACE)
        self.axes.text(0.5, 0.5, text,
                      ha='center', va='center', fontsize=14, color=color,
                      transform=self.axes.transAxes)
        self.axes.set_xticks([])
        self.axes.set_yticks([])
        self.draw()


# ============================================================================
# MAIN WINDOW CLASS - PHASE 9.6.1 COMPACT & SCROLLABLE
# ============================================================================

class MainWindow(QMainWindow):
    """
    Main Application Window - Configuration Studio Interface.

    Phase 9.6.1 Architecture:
        ┌─────────────────────────────────────────────────────────┐
        │  HEADER BAR (Compact - 50px)                            │
        ├───────────────┬─────────────────────────────────────────┤
        │               │                                         │
        │  [SCROLLABLE] │      VISUALIZATION AREA (HUD)           │
        │  Config       │      - Matplotlib Canvas                │
        │  Studio       │      - Log Console                      │
        │  (Tabs)       │                                         │
        │               │                                         │
        ├───────────────┴─────────────────────────────────────────┤
        │  PROGRESS BAR (Status)                                  │
        └─────────────────────────────────────────────────────────┘

    Phase 9.6.1 Updates:
    - Compact spacing (6px instead of 12px)
    - Scrollable configuration area
    - Reduced header size (50px)
    - Input fields maintain comfortable size
    """

    def __init__(self):
        super().__init__()
        self.worker = None
        self.current_sst = None
        self.lang_manager = LanguageManager()

        # Phase 9.5: Panel definitions storage (for manual mode)
        self.panel_definitions = {}  # {panel_idx: {0: n, 90: n, 45: n, -45: n}}
        self.current_panel_idx = 0

        # Apply aerospace theme
        self.setStyleSheet(get_stylesheet())

        # Initialize UI
        self._init_ui()

    def _init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle(tr('WINDOW_TITLE'))
        # Phase 9.6: Optimized sizing
        self.setGeometry(100, 50, 1400, 800)
        self.setMinimumSize(1000, 700)

        # Central widget container
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Header Bar (COMPACT)
        header = self._create_header()
        main_layout.addWidget(header)

        # Main Content (Config Studio + Visualization)
        content_layout = QHBoxLayout()
        # Phase 9.6.1: Reduced margins
        content_layout.setContentsMargins(6, 6, 6, 6)
        content_layout.setSpacing(6)

        # Left: Configuration Studio (SCROLLABLE)
        config_studio = self._create_config_studio()
        content_layout.addWidget(config_studio, stretch=1)

        # Right: Visualization + Logs
        viz_area = self._create_visualization_area()
        content_layout.addWidget(viz_area, stretch=3)

        main_layout.addLayout(content_layout)

        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat(tr('PROGRESS_READY'))
        main_layout.addWidget(self.progress_bar)

        # Status Bar
        self.statusBar().showMessage(tr('STATUS_READY'))


    # ========================================================================
    # HEADER BAR (COMPACT - Phase 9.6.1)
    # ========================================================================

    def _create_header(self) -> QWidget:
        """Create the application header with branding and language selector."""
        header_widget = QWidget()
        header_widget.setStyleSheet(get_header_style())
        # Phase 9.6.1: Reduced from 70px to 50px
        header_widget.setFixedHeight(50)

        layout = QHBoxLayout(header_widget)
        # Phase 9.6.1: Reduced margins
        layout.setContentsMargins(10, 5, 10, 5)

        # Company Logo/Name (SMALLER)
        company_label = QLabel(tr('COMPANY_NAME'))
        company_label.setProperty('class', 'company')
        company_font = QFont()
        # Phase 9.6.1: Reduced from 20pt to 16pt
        company_font.setPointSize(16)
        company_font.setBold(True)
        company_font.setLetterSpacing(QFont.AbsoluteSpacing, 2)
        company_label.setFont(company_font)
        layout.addWidget(company_label)

        # Divider
        divider = QFrame()
        divider.setFrameShape(QFrame.VLine)
        divider.setFixedWidth(2)
        layout.addWidget(divider)

        # Application Title (SMALLER)
        app_title = QLabel(tr('WINDOW_TITLE'))
        title_font = QFont()
        # Phase 9.6.1: Reduced from 14pt to 12pt
        title_font.setPointSize(12)
        title_font.setBold(True)
        app_title.setFont(title_font)
        layout.addWidget(app_title)

        layout.addStretch()

        # Subtitle (COMPACT)
        subtitle = QLabel("Config Studio v9.6.1")
        subtitle_font = QFont()
        subtitle_font.setPointSize(9)
        subtitle.setFont(subtitle_font)
        subtitle.setStyleSheet(f"color: {TEXT_MUTED};")
        layout.addWidget(subtitle)

        # Language Selector (COMPACT)
        lang_layout = QHBoxLayout()
        lang_label = QLabel(tr('LBL_LANGUAGE'))
        lang_label.setStyleSheet("font-size: 10px;")
        lang_layout.addWidget(lang_label)

        self.language_combo = QComboBox()
        languages = self.lang_manager.get_available_languages()
        for code, name in languages.items():
            self.language_combo.addItem(name, code)

        current_lang = self.lang_manager.get_language()
        index = self.language_combo.findData(current_lang)
        if index >= 0:
            self.language_combo.setCurrentIndex(index)

        self.language_combo.currentIndexChanged.connect(self._on_language_changed)
        lang_layout.addWidget(self.language_combo)

        layout.addLayout(lang_layout)

        return header_widget


    # ========================================================================
    # CONFIGURATION STUDIO (SCROLLABLE - Phase 9.6.1)
    # ========================================================================

    def _create_config_studio(self) -> QWidget:
        """
        Create the Configuration Studio with SCROLLABLE tabbed interface.

        Phase 9.6.1: Wrapped in QScrollArea for vertical scrolling.
        """
        # Outer container (fixed width)
        studio_container = QWidget()
        studio_container.setMaximumWidth(450)
        studio_container.setMinimumWidth(400)
        container_layout = QVBoxLayout(studio_container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)

        # Title (outside scroll area)
        title = QLabel("⚙️ CONFIGURATION STUDIO")
        title.setProperty('class', 'section-header')
        title.setStyleSheet("padding: 4px; margin-bottom: 4px;")
        container_layout.addWidget(title)

        # ====================================================================
        # SCROLLABLE CONTENT AREA (NEW in Phase 9.6.1)
        # ====================================================================
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setFrameShape(QFrame.NoFrame)

        # Content widget inside scroll area
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        # Phase 9.6.1: Reduced spacing
        scroll_layout.setContentsMargins(4, 4, 4, 4)
        scroll_layout.setSpacing(6)

        # Tab Widget (inside scroll area)
        self.config_tabs = QTabWidget()
        self.config_tabs.addTab(self._create_global_settings_tab(), "Global Settings")
        self.config_tabs.addTab(self._create_panel_config_tab(), "Panel Config")
        scroll_layout.addWidget(self.config_tabs)

        scroll_layout.addStretch()

        # Action Buttons (inside scroll area)
        self.btn_start = QPushButton(tr('BTN_START'))
        self.btn_start.setProperty('class', 'launch')
        self.btn_start.clicked.connect(self._on_start_clicked)
        scroll_layout.addWidget(self.btn_start)

        self.btn_stop = QPushButton(tr('BTN_STOP'))
        self.btn_stop.setProperty('class', 'stop')
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        scroll_layout.addWidget(self.btn_stop)

        scroll_area.setWidget(scroll_content)
        container_layout.addWidget(scroll_area)

        return studio_container

    def _create_global_settings_tab(self) -> QWidget:
        """Tab 1: Global Settings (GA + Rules) - COMPACT."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        # Phase 9.6.1: Reduced spacing
        layout.setSpacing(6)
        layout.setContentsMargins(4, 4, 4, 4)

        # Master Ply Counts (COMPACT)
        master_group = QGroupBox("Master Laminate (Guide Stack)")
        master_layout = QVBoxLayout()
        # Phase 9.6.1: Reduced spacing
        master_layout.setSpacing(4)
        master_layout.setContentsMargins(6, 8, 6, 6)

        self.spin_0 = self._create_spinbox_row("0° Plies:", 10, master_layout)
        self.spin_90 = self._create_spinbox_row("90° Plies:", 10, master_layout)
        self.spin_45 = self._create_spinbox_row("+45° Plies:", 10, master_layout)
        self.spin_m45 = self._create_spinbox_row("-45° Plies:", 10, master_layout)

        master_group.setLayout(master_layout)
        layout.addWidget(master_group)

        # Design Rules (COMPACT)
        rules_group = QGroupBox(tr('GRP_RULES'))
        rules_layout = QVBoxLayout()
        # Phase 9.6.1: Reduced spacing
        rules_layout.setSpacing(4)
        rules_layout.setContentsMargins(6, 8, 6, 6)

        self.check_symmetry = QCheckBox(tr('LBL_SYMMETRY'))
        self.check_symmetry.setChecked(True)
        rules_layout.addWidget(self.check_symmetry)

        self.check_balance = QCheckBox(tr('LBL_BALANCE'))
        self.check_balance.setChecked(True)
        rules_layout.addWidget(self.check_balance)

        self.check_ten_percent = QCheckBox(tr('LBL_TEN_PERCENT'))
        self.check_ten_percent.setChecked(True)
        rules_layout.addWidget(self.check_ten_percent)

        self.check_damtol = QCheckBox(tr('LBL_DAMTOL'))
        self.check_damtol.setChecked(True)
        rules_layout.addWidget(self.check_damtol)

        # Phase 9.6: Disorientation Rule checkbox
        self.check_disorientation = QCheckBox("Disorientation Rule (< 45°)")
        self.check_disorientation.setChecked(True)
        self.check_disorientation.setToolTip("Limits angle jump between adjacent plies to 45°")
        rules_layout.addWidget(self.check_disorientation)

        # Contiguity (COMPACT)
        contiguity_row = QHBoxLayout()
        contiguity_row.setSpacing(4)
        contiguity_row.addWidget(QLabel(tr('LBL_CONTIGUITY')))
        self.spin_contiguity = QSpinBox()
        self.spin_contiguity.setMinimum(0)
        self.spin_contiguity.setMaximum(10)
        self.spin_contiguity.setValue(3)
        contiguity_row.addWidget(self.spin_contiguity)
        rules_layout.addLayout(contiguity_row)

        rules_group.setLayout(rules_layout)
        layout.addWidget(rules_group)

        # GA Parameters (COMPACT)
        ga_group = QGroupBox("Genetic Algorithm")
        ga_layout = QVBoxLayout()
        ga_layout.setSpacing(4)
        ga_layout.setContentsMargins(6, 8, 6, 6)

        gen_row = QHBoxLayout()
        gen_row.setSpacing(4)
        gen_row.addWidget(QLabel("Generations:"))
        self.spin_generations = QSpinBox()
        self.spin_generations.setMinimum(10)
        self.spin_generations.setMaximum(1000)
        self.spin_generations.setValue(100)
        self.spin_generations.setSingleStep(10)
        gen_row.addWidget(self.spin_generations)
        ga_layout.addLayout(gen_row)

        pop_row = QHBoxLayout()
        pop_row.setSpacing(4)
        pop_row.addWidget(QLabel("Population:"))
        self.spin_population = QSpinBox()
        self.spin_population.setMinimum(20)
        self.spin_population.setMaximum(500)
        self.spin_population.setValue(100)
        self.spin_population.setSingleStep(10)
        pop_row.addWidget(self.spin_population)
        ga_layout.addLayout(pop_row)

        ga_group.setLayout(ga_layout)
        layout.addWidget(ga_group)

        layout.addStretch()
        return tab

    def _create_panel_config_tab(self) -> QWidget:
        """
        Tab 2: Panel Configuration (Auto vs Manual) - COMPACT.
        """
        tab = QWidget()
        layout = QVBoxLayout(tab)
        # Phase 9.6.1: Reduced spacing
        layout.setSpacing(6)
        layout.setContentsMargins(4, 4, 4, 4)

        # Mode Selection (COMPACT)
        mode_group = QGroupBox("Configuration Mode")
        mode_layout = QVBoxLayout()
        mode_layout.setSpacing(4)
        mode_layout.setContentsMargins(6, 8, 6, 6)

        self.mode_button_group = QButtonGroup()
        self.radio_auto = QRadioButton("Auto-Taper (Progressive)")
        self.radio_manual = QRadioButton("Manual Definition (Per-Panel)")
        self.mode_button_group.addButton(self.radio_auto)
        self.mode_button_group.addButton(self.radio_manual)
        self.radio_auto.setChecked(True)

        self.radio_auto.toggled.connect(self._on_mode_changed)

        mode_layout.addWidget(self.radio_auto)
        mode_layout.addWidget(self.radio_manual)
        mode_group.setLayout(mode_layout)
        layout.addWidget(mode_group)

        # Auto Mode Settings (COMPACT)
        self.auto_settings_widget = self._create_auto_settings()
        layout.addWidget(self.auto_settings_widget)

        # Manual Mode Settings (COMPACT)
        self.manual_settings_widget = self._create_manual_settings()
        self.manual_settings_widget.setVisible(False)
        layout.addWidget(self.manual_settings_widget)

        layout.addStretch()
        return tab

    def _create_auto_settings(self) -> QWidget:
        """Auto-Taper settings - COMPACT."""
        widget = QGroupBox("Auto-Taper Settings")
        layout = QVBoxLayout()
        layout.setSpacing(4)
        layout.setContentsMargins(6, 8, 6, 6)

        # Number of panels
        panels_row = QHBoxLayout()
        panels_row.setSpacing(4)
        panels_row.addWidget(QLabel("Number of Panels:"))
        self.spin_panels = QSpinBox()
        self.spin_panels.setMinimum(1)
        self.spin_panels.setMaximum(20)
        self.spin_panels.setValue(5)
        panels_row.addWidget(self.spin_panels)
        layout.addLayout(panels_row)

        # Taper Factor
        taper_row = QHBoxLayout()
        taper_row.setSpacing(4)
        taper_row.addWidget(QLabel("Taper Factor:"))
        self.spin_taper = QDoubleSpinBox()
        self.spin_taper.setMinimum(0.0)
        self.spin_taper.setMaximum(1.0)
        self.spin_taper.setValue(0.5)
        self.spin_taper.setSingleStep(0.1)
        self.spin_taper.setDecimals(2)
        taper_row.addWidget(self.spin_taper)
        layout.addLayout(taper_row)

        help_label = QLabel("0.0 = No taper, 1.0 = Full taper")
        help_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 8px;")
        layout.addWidget(help_label)

        widget.setLayout(layout)
        return widget

    def _create_manual_settings(self) -> QWidget:
        """Manual panel definition settings - COMPACT."""
        widget = QGroupBox("Manual Panel Definition")
        layout = QVBoxLayout()
        layout.setSpacing(4)
        layout.setContentsMargins(6, 8, 6, 6)

        # Number of panels
        panels_row = QHBoxLayout()
        panels_row.setSpacing(4)
        panels_row.addWidget(QLabel("Number of Panels:"))
        self.spin_panels_manual = QSpinBox()
        self.spin_panels_manual.setMinimum(1)
        self.spin_panels_manual.setMaximum(20)
        self.spin_panels_manual.setValue(5)
        self.spin_panels_manual.valueChanged.connect(self._on_manual_panels_changed)
        panels_row.addWidget(self.spin_panels_manual)
        layout.addLayout(panels_row)

        # Panel Selector
        selector_row = QHBoxLayout()
        selector_row.setSpacing(4)
        selector_row.addWidget(QLabel("Configure Panel:"))
        self.panel_selector = QComboBox()
        for i in range(5):
            self.panel_selector.addItem(f"Panel {i+1}", i)
        self.panel_selector.currentIndexChanged.connect(self._on_panel_selected)
        selector_row.addWidget(self.panel_selector)
        layout.addLayout(selector_row)

        # Panel Ply Counts (COMPACT)
        panel_counts_group = QGroupBox("Ply Counts for Selected Panel")
        panel_counts_layout = QVBoxLayout()
        panel_counts_layout.setSpacing(4)
        panel_counts_layout.setContentsMargins(6, 8, 6, 6)

        self.spin_panel_0 = self._create_spinbox_row("0° Plies:", 10, panel_counts_layout)
        self.spin_panel_90 = self._create_spinbox_row("90° Plies:", 10, panel_counts_layout)
        self.spin_panel_45 = self._create_spinbox_row("+45° Plies:", 10, panel_counts_layout)
        self.spin_panel_m45 = self._create_spinbox_row("-45° Plies:", 10, panel_counts_layout)

        # Apply button
        self.btn_apply_panel = QPushButton("Apply to Panel")
        self.btn_apply_panel.clicked.connect(self._on_apply_panel_config)
        panel_counts_layout.addWidget(self.btn_apply_panel)

        panel_counts_group.setLayout(panel_counts_layout)
        layout.addWidget(panel_counts_group)

        # Drop Strategy
        strategy_row = QHBoxLayout()
        strategy_row.setSpacing(4)
        strategy_row.addWidget(QLabel("Drop Strategy:"))
        self.strategy_combo = QComboBox()
        self.strategy_combo.addItem("Balanced", "balanced")
        self.strategy_combo.addItem("Drop 90° First", "drop_90_first")
        self.strategy_combo.addItem("Drop 0° First", "drop_0_first")
        self.strategy_combo.addItem("Outer First", "outer_first")
        strategy_row.addWidget(self.strategy_combo)
        layout.addLayout(strategy_row)

        # Status
        self.manual_status = QLabel("⚠ Configure all panels before starting")
        self.manual_status.setStyleSheet(f"color: #ffc107; font-size: 9px;")
        layout.addWidget(self.manual_status)

        widget.setLayout(layout)

        # Initialize panel_definitions with defaults
        self._initialize_panel_definitions()

        return widget

    def _initialize_panel_definitions(self):
        """Initialize panel definitions with default values."""
        num_panels = self.spin_panels_manual.value()
        for i in range(num_panels):
            if i not in self.panel_definitions:
                self.panel_definitions[i] = {0: 10, 90: 10, 45: 10, -45: 10}

        # Load first panel into spinboxes
        if 0 in self.panel_definitions:
            self.spin_panel_0.setValue(self.panel_definitions[0][0])
            self.spin_panel_90.setValue(self.panel_definitions[0][90])
            self.spin_panel_45.setValue(self.panel_definitions[0][45])
            self.spin_panel_m45.setValue(self.panel_definitions[0][-45])

    def _create_spinbox_row(self, label_text: str, default_value: int,
                           parent_layout: QVBoxLayout) -> QSpinBox:
        """Helper to create a labeled spinbox - MAINTAINS COMFORTABLE SIZE."""
        row = QHBoxLayout()
        row.setSpacing(4)

        label = QLabel(label_text)
        label.setMinimumWidth(80)
        row.addWidget(label)

        spinbox = QSpinBox()
        spinbox.setMinimum(0)
        spinbox.setMaximum(200)
        spinbox.setValue(default_value)
        # Phase 9.6.1: Maintain comfortable size - DO NOT shrink
        spinbox.setMinimumWidth(60)
        row.addWidget(spinbox)

        parent_layout.addLayout(row)
        return spinbox


    # ========================================================================
    # VISUALIZATION AREA (Phase 9.6: Fixed Resizing)
    # ========================================================================

    def _create_visualization_area(self) -> QWidget:
        """Create the visualization area with HUD-style display."""
        viz_widget = QWidget()
        layout = QVBoxLayout(viz_widget)
        layout.setSpacing(6)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Vertical)
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)

        # Top: Canvas
        canvas_container = self._create_canvas_container()
        splitter.addWidget(canvas_container)

        # Bottom: Console
        console_container = self._create_console_container()
        splitter.addWidget(console_container)

        splitter.setSizes([700, 300])
        layout.addWidget(splitter)

        return viz_widget

    def _create_canvas_container(self) -> QWidget:
        """Create the matplotlib canvas container."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        title = QLabel(tr('SECTION_VISUALIZATION'))
        title.setProperty('class', 'section-header')
        title.setStyleSheet("padding: 2px; margin-bottom: 2px;")
        layout.addWidget(title)

        self.canvas = MatplotlibCanvas(self, width=8, height=5, dpi=100)
        # Phase 9.6: Allow canvas to shrink vertically
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.canvas.setMinimumSize(100, 100)
        layout.addWidget(self.canvas)

        return container

    def _create_console_container(self) -> QWidget:
        """Create the log console container."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        title = QLabel(tr('SECTION_CONSOLE'))
        title.setProperty('class', 'section-header')
        title.setStyleSheet("padding: 2px; margin-bottom: 2px;")
        layout.addWidget(title)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        # Phase 9.6: Allow log console to shrink vertically
        self.log_text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.log_text.setMinimumHeight(50)
        layout.addWidget(self.log_text)

        return container


    # ========================================================================
    # EVENT HANDLERS - CONFIGURATION STUDIO
    # ========================================================================

    @Slot()
    def _on_mode_changed(self):
        """Handle mode switch (Auto vs Manual)."""
        is_auto = self.radio_auto.isChecked()
        self.auto_settings_widget.setVisible(is_auto)
        self.manual_settings_widget.setVisible(not is_auto)

    @Slot()
    def _on_manual_panels_changed(self):
        """Handle change in number of panels (manual mode)."""
        num_panels = self.spin_panels_manual.value()

        # Update panel selector
        self.panel_selector.clear()
        for i in range(num_panels):
            self.panel_selector.addItem(f"Panel {i+1}", i)

        # Initialize panel definitions for new panels
        for i in range(num_panels):
            if i not in self.panel_definitions:
                self.panel_definitions[i] = {0: 10, 90: 10, 45: 10, -45: 10}

    @Slot()
    def _on_panel_selected(self):
        """Handle panel selection change."""
        panel_idx = self.panel_selector.currentData()
        self.current_panel_idx = panel_idx

        # Load panel definition into spinboxes
        if panel_idx in self.panel_definitions:
            config = self.panel_definitions[panel_idx]
            self.spin_panel_0.setValue(config[0])
            self.spin_panel_90.setValue(config[90])
            self.spin_panel_45.setValue(config[45])
            self.spin_panel_m45.setValue(config[-45])

    @Slot()
    def _on_apply_panel_config(self):
        """Apply current spinbox values to selected panel."""
        panel_idx = self.current_panel_idx

        self.panel_definitions[panel_idx] = {
            0: self.spin_panel_0.value(),
            90: self.spin_panel_90.value(),
            45: self.spin_panel_45.value(),
            -45: self.spin_panel_m45.value()
        }

        self.manual_status.setText(f"✓ Panel {panel_idx+1} configured")
        self.manual_status.setStyleSheet("color: #28a745; font-size: 9px;")


    # ========================================================================
    # EVENT HANDLERS - MAIN ACTIONS
    # ========================================================================

    @Slot()
    def _on_language_changed(self):
        """Handle language change."""
        selected_code = self.language_combo.currentData()
        self.lang_manager.set_language(selected_code)

        QMessageBox.information(
            self,
            tr('DIALOG_INFO'),
            "Language will update on next restart.\nDil değişikliği yeniden başlatmada uygulanacak."
        )

    @Slot()
    def _on_start_clicked(self):
        """Handle Start Optimization button click (Phase 9.5 Hybrid)."""
        # Gather master ply counts
        target_counts = {
            0: self.spin_0.value(),
            90: self.spin_90.value(),
            45: self.spin_45.value(),
            -45: self.spin_m45.value()
        }

        # Phase 9.6: Include disorientation_rule in config
        rule_config = RuleConfig(
            symmetry_enforced=self.check_symmetry.isChecked(),
            balance_enforced=self.check_balance.isChecked(),
            ten_percent_rule=self.check_ten_percent.isChecked(),
            damtol_rule=self.check_damtol.isChecked(),
            disorientation_rule=self.check_disorientation.isChecked(),
            max_contiguity=self.spin_contiguity.value()
        )

        # Pre-validate master laminate
        is_valid, errors = InputValidator.validate_feasibility(target_counts, rule_config)
        if not is_valid:
            error_list = "\n".join(f"• {err}" for err in errors)
            error_msg = tr('VALIDATION_FAILED_DETAIL', errors=error_list)
            QMessageBox.warning(self, tr('DIALOG_WARNING'), error_msg)
            return

        # Phase 9.5: Determine mode and gather parameters
        is_auto_mode = self.radio_auto.isChecked()

        if is_auto_mode:
            # AUTO MODE
            num_panels = self.spin_panels.value()
            taper_factor = self.spin_taper.value()
            panel_definitions = None
            drop_strategy = "balanced"
        else:
            # MANUAL MODE
            num_panels = self.spin_panels_manual.value()
            taper_factor = 0.5  # Not used
            panel_definitions = self.panel_definitions.copy()
            drop_strategy = self.strategy_combo.currentData()

            # Validate that all panels are configured
            if len(panel_definitions) != num_panels:
                QMessageBox.warning(
                    self,
                    "Configuration Incomplete",
                    f"Please configure all {num_panels} panels before starting."
                )
                return

        # Clear previous results
        self.log_text.clear()
        self.canvas._show_placeholder(tr('PLACEHOLDER_RUNNING'), '#00d4ff')

        # Create worker with hybrid parameters
        self.worker = OptimizationWorker(
            target_counts=target_counts,
            rule_config=rule_config,
            num_panels=num_panels,
            generations=self.spin_generations.value(),
            pop_size=self.spin_population.value(),
            panel_definitions=panel_definitions,
            drop_strategy=drop_strategy,
            taper_factor=taper_factor
        )

        # Connect signals
        self.worker.progress_updated.connect(self._on_progress_updated)
        self.worker.log_message.connect(self._on_log_message)
        self.worker.optimization_finished.connect(self._on_optimization_finished)
        self.worker.error_occurred.connect(self._on_error_occurred)
        self.worker.finished.connect(self._on_worker_finished)

        # Update UI state
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.statusBar().showMessage(tr('STATUS_RUNNING'))
        self.progress_bar.setFormat(tr('PROGRESS_RUNNING', progress=0))

        # Start thread
        self.worker.start()

    @Slot()
    def _on_stop_clicked(self):
        """Handle Stop button click."""
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.statusBar().showMessage(tr('STATUS_STOPPING'))

    @Slot(int, float)
    def _on_progress_updated(self, generation: int, fitness: float):
        """Update progress bar."""
        max_gen = self.spin_generations.value()
        progress = int((generation / max_gen) * 100)
        self.progress_bar.setValue(progress)
        self.progress_bar.setFormat(
            tr('PROGRESS_GEN', gen=generation, max_gen=max_gen,
               fitness=fitness, progress=progress)
        )

    @Slot(str)
    def _on_log_message(self, message: str):
        """Append message to console."""
        self.log_text.append(message)
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    @Slot(object)
    def _on_optimization_finished(self, sst):
        """
        Handle successful completion.

        Phase 9.5 Bug Fix: Added error handling for visualization failures.
        """
        try:
            self.current_sst = sst
            self._plot_sst(sst)
            self.progress_bar.setValue(100)
            self.progress_bar.setFormat(tr('PROGRESS_COMPLETE'))
            self.statusBar().showMessage(tr('STATUS_COMPLETE'))

            QMessageBox.information(
                self,
                tr('SUCCESS_TITLE'),
                tr('SUCCESS_MESSAGE')
            )

        except Exception as e:
            # CRITICAL: Catch visualization errors and show to user
            import traceback
            error_details = f"Visualization Error:\n\n{str(e)}\n\nDetails:\n{traceback.format_exc()}"

            self.log_text.append("\n" + "="*60)
            self.log_text.append("VISUALIZATION ERROR:")
            self.log_text.append(error_details)
            self.log_text.append("="*60)

            QMessageBox.critical(
                self,
                "Visualization Failed",
                f"Failed to plot SST visualization:\n\n{str(e)}\n\n"
                f"Check the log console for details.\n"
                f"The optimization completed successfully, but cannot be displayed."
            )

            # Reset UI state
            self.progress_bar.setValue(100)
            self.progress_bar.setFormat("Complete (Visualization Failed)")
            self.statusBar().showMessage("Optimization complete - Visualization error")

    @Slot(str)
    def _on_error_occurred(self, error_msg: str):
        """Handle errors."""
        QMessageBox.critical(self, tr('DIALOG_ERROR'), error_msg)
        self.statusBar().showMessage(tr('STATUS_FAILED'))

    @Slot()
    def _on_worker_finished(self):
        """Cleanup when worker finishes."""
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)


    # ========================================================================
    # VISUALIZATION (Same as Phase 9)
    # ========================================================================

    def _plot_sst(self, sst):
        """
        Plot SST on canvas with aerospace theme.

        Phase 9.5 Bug Fix: Added error handling and validation.
        """
        try:
            self.canvas.axes.clear()
            self.canvas.axes.set_facecolor(DEEP_SPACE)

            num_panels = sst.num_panels
            num_plies = sst.guide_ply_count

            # Validation
            if num_panels <= 0 or num_plies <= 0:
                raise ValueError(f"Invalid SST dimensions: panels={num_panels}, plies={num_plies}")

            # Create grid
            grid = np.full((num_plies, num_panels), -1, dtype=int)

            for p in range(num_panels):
                mask = sst.panel_masks[p]

                # Validate mask dimensions
                if len(mask) != num_plies:
                    raise ValueError(
                        f"Panel {p} mask length ({len(mask)}) doesn't match "
                        f"guide_ply_count ({num_plies})"
                    )

                for i in range(num_plies):
                    if mask[i]:
                        grid[i, p] = sst.guide_stack[i]

            # Map to plot values
            plot_grid = grid + 1

            # Aerospace colormap
            cmap = ListedColormap(['#1a1f2e', '#ff4444', '#4444ff', '#eeee44', '#44cc44'])

            # Plot
            self.canvas.axes.imshow(plot_grid, cmap=cmap, aspect='auto',
                                   vmin=0, vmax=4, interpolation='nearest')

            # Styling
            self.canvas.axes.set_xticks(np.arange(num_panels))
            self.canvas.axes.set_xticklabels(
                [f'{tr("CHART_PANEL_PREFIX")}{i+1}' for i in range(num_panels)],
                color='white'
            )
            self.canvas.axes.set_ylabel(tr('CHART_YLABEL'), fontsize=10, color='white')
            self.canvas.axes.set_title(tr('CHART_TITLE'), fontsize=12,
                                       fontweight='bold', color='white')

            # Grid
            self.canvas.axes.set_xticks(np.arange(num_panels) - 0.5, minor=True)
            self.canvas.axes.set_yticks(np.arange(num_plies) - 0.5, minor=True)
            self.canvas.axes.grid(which='minor', color='#404558', linewidth=0.5)

            # Make tick labels white
            self.canvas.axes.tick_params(colors='white')

            # Legend
            from matplotlib.patches import Patch
            legend_elements = [
                Patch(facecolor='#ff4444', label=tr('LEGEND_0')),
                Patch(facecolor='#4444ff', label=tr('LEGEND_90')),
                Patch(facecolor='#eeee44', label=tr('LEGEND_45')),
                Patch(facecolor='#44cc44', label=tr('LEGEND_M45')),
                Patch(facecolor='#1a1f2e', edgecolor='white', label=tr('LEGEND_DROP'))
            ]
            legend = self.canvas.axes.legend(
                handles=legend_elements,
                loc='upper right',
                bbox_to_anchor=(1.12, 1),
                frameon=True,
                facecolor=DEEP_SPACE,
                edgecolor='#404558'
            )
            for text in legend.get_texts():
                text.set_color('white')

            self.canvas.fig.tight_layout()
            self.canvas.draw()

        except Exception as e:
            # Re-raise with more context for the caller to handle
            raise RuntimeError(f"Failed to plot SST: {str(e)}") from e
