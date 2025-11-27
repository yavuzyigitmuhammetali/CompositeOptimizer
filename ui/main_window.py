"""
TUSAŞ/Boeing Digital Cockpit Main Window - Phase 9.7
Configuration Studio with Hybrid Control System.

Phase 9.7 Updates:
- Hot-swap localization (instant language updates)
- No restart required for language changes
"""
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QSpinBox, QCheckBox, QPushButton, QTextEdit, QProgressBar,
    QMessageBox, QSplitter, QFrame, QComboBox, QTabWidget, QRadioButton,
    QButtonGroup, QSlider, QDoubleSpinBox, QSizePolicy, QScrollArea, QDialog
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
from core.matrix_model import MatrixBlueprint, FORCED_EMPTY
from ui.worker import OptimizationWorker
from ui.worker_anytime import AnytimeOptimizationWorker  # Phase 3: New Anytime worker
from ui.styles import get_stylesheet, get_header_style, DEEP_SPACE, TEXT_MUTED, STATUS_INFO, TEXT_WHITE, BORDER_ACCENT
from ui.i18n import LanguageManager, tr

# Audit System Integration
import audit_engine
from ui.audit_window import AuditReportDialog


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
# MAIN WINDOW CLASS - PHASE 9.7 HOT-SWAP LOCALIZATION
# ============================================================================

class MainWindow(QMainWindow):
    """
    Main Application Window - Configuration Studio Interface.

    Phase 9.7 Updates:
    - Hot-swap localization support
    - All UI text updates instantly when language changes
    - No restart required
    """

    def __init__(self):
        super().__init__()
        self.worker = None
        self.current_sst = None
        self.lang_manager = LanguageManager()
        self.use_anytime_engine = True  # Phase 3: Toggle for Anytime vs Legacy engine

        # Phase 9.5: Panel definitions storage (for manual mode)
        self.panel_definitions = {}  # {panel_idx: {0: n, 90: n, 45: n, -45: n}}
        self.current_panel_idx = 0

        # Apply aerospace theme
        self.setStyleSheet(get_stylesheet())

        # Initialize UI
        self._init_ui()

        # Phase 9.7: Set initial text
        self._update_ui_text()

    def _init_ui(self):
        """Initialize the user interface (structure only)."""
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
        main_layout.addWidget(self.progress_bar)

        # Status Bar (will be set in _update_ui_text)
        self.statusBar()


    # ========================================================================
    # HEADER BAR (COMPACT - Phase 9.6.1)
    # ========================================================================

    def _create_header(self) -> QWidget:
        """Create the application header with branding and language selector."""
        header_widget = QWidget()
        header_widget.setStyleSheet(get_header_style())
        header_widget.setFixedHeight(50)

        layout = QHBoxLayout(header_widget)
        layout.setContentsMargins(10, 5, 10, 5)

        # Company Logo/Name (will be set in _update_ui_text)
        self.company_label = QLabel()
        self.company_label.setProperty('class', 'company')
        company_font = QFont()
        company_font.setPointSize(16)
        company_font.setBold(True)
        company_font.setLetterSpacing(QFont.AbsoluteSpacing, 2)
        self.company_label.setFont(company_font)
        layout.addWidget(self.company_label)

        # Divider
        divider = QFrame()
        divider.setFrameShape(QFrame.VLine)
        divider.setFixedWidth(2)
        layout.addWidget(divider)

        # Application Title (will be set in _update_ui_text)
        self.app_title = QLabel()
        title_font = QFont()
        title_font.setPointSize(12)
        title_font.setBold(True)
        self.app_title.setFont(title_font)
        layout.addWidget(self.app_title)

        layout.addStretch()

        # Subtitle
        self.subtitle = QLabel()
        subtitle_font = QFont()
        subtitle_font.setPointSize(9)
        self.subtitle.setFont(subtitle_font)
        self.subtitle.setStyleSheet(f"color: {TEXT_MUTED};")
        layout.addWidget(self.subtitle)

        # Language Selector
        lang_layout = QHBoxLayout()
        self.lang_label = QLabel()
        self.lang_label.setStyleSheet("font-size: 10px;")
        lang_layout.addWidget(self.lang_label)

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
        Create the Configuration Studio with SCROLLABLE tab content.

        Phase 9.7: Only tab content scrolls, not the entire studio.
        Title, tabs, and buttons always visible.
        """
        # Outer container (fixed width)
        studio_container = QWidget()
        studio_container.setMaximumWidth(450)
        studio_container.setMinimumWidth(400)
        container_layout = QVBoxLayout(studio_container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)

        # Title (always visible)
        self.studio_title = QLabel()
        self.studio_title.setProperty('class', 'section-header')
        self.studio_title.setStyleSheet("padding: 4px; margin-bottom: 4px;")
        container_layout.addWidget(self.studio_title)

        # Tab Widget (always visible, but content scrolls)
        self.config_tabs = QTabWidget()
        self.config_tabs.addTab(self._create_global_settings_tab(), "")  # Text set later
        self.config_tabs.addTab(self._create_panel_config_tab(), "")  # Text set later
        container_layout.addWidget(self.config_tabs)

        # Action Buttons (always visible)
        buttons_container = QWidget()
        buttons_layout = QVBoxLayout(buttons_container)
        buttons_layout.setContentsMargins(4, 4, 4, 4)
        buttons_layout.setSpacing(6)

        self.btn_start = QPushButton()
        self.btn_start.setProperty('class', 'launch')
        self.btn_start.clicked.connect(self._on_start_clicked)
        buttons_layout.addWidget(self.btn_start)

        self.btn_stop = QPushButton()
        self.btn_stop.setProperty('class', 'stop')
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        buttons_layout.addWidget(self.btn_stop)

        # --- CERTIFICATION AUDIT BUTTON ---
        self.btn_audit = QPushButton()
        self.btn_audit.setMinimumHeight(50)
        self.btn_audit.setStyleSheet(f"""
            QPushButton {{
                background-color: {STATUS_INFO};
                color: {TEXT_WHITE};
                border: 2px solid {BORDER_ACCENT};
                border-radius: 6px;
                font-size: 13px;
                font-weight: bold;
                padding: 12px;
            }}
            QPushButton:hover {{
                background-color: #20b8d0;
                border: 2px solid {TEXT_WHITE};
            }}
            QPushButton:pressed {{
                background-color: #128a9e;
            }}
            QPushButton:disabled {{
                background-color: #2a2f3a;
                color: #606468;
                border: 2px solid #404558;
            }}
        """)
        self.btn_audit.setToolTip(
            "Run DO-178C certification audit on the current SST.\n"
            "Validates against 15 aerospace industry standard rules."
        )
        self.btn_audit.clicked.connect(self._on_run_audit_clicked)
        buttons_layout.addWidget(self.btn_audit)

        container_layout.addWidget(buttons_container)

        return studio_container

    def _create_global_settings_tab(self) -> QWidget:
        """
        Tab 1: Global Settings (GA + Rules) - COMPACT with SCROLLABLE content.

        Phase 9.7: Only the content area scrolls, tab itself stays fixed.
        """
        # Tab container
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.setSpacing(0)

        # Scrollable content area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setFrameShape(QFrame.NoFrame)

        # Content widget
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(6)
        layout.setContentsMargins(4, 4, 4, 4)

        # Master Ply Counts (COMPACT)
        self.master_group = QGroupBox()
        master_layout = QVBoxLayout()
        master_layout.setSpacing(4)
        master_layout.setContentsMargins(6, 8, 6, 6)

        self.lbl_0_plies = QLabel()
        self.lbl_90_plies = QLabel()
        self.lbl_45_plies = QLabel()
        self.lbl_m45_plies = QLabel()

        self.spin_0 = self._create_spinbox_row(self.lbl_0_plies, 10, master_layout)
        self.spin_90 = self._create_spinbox_row(self.lbl_90_plies, 10, master_layout)
        self.spin_45 = self._create_spinbox_row(self.lbl_45_plies, 10, master_layout)
        self.spin_m45 = self._create_spinbox_row(self.lbl_m45_plies, 10, master_layout)

        self.master_group.setLayout(master_layout)
        layout.addWidget(self.master_group)

        # Design Rules (COMPACT)
        self.rules_group = QGroupBox()
        rules_layout = QVBoxLayout()
        rules_layout.setSpacing(4)
        rules_layout.setContentsMargins(6, 8, 6, 6)

        self.check_symmetry = QCheckBox()
        self.check_symmetry.setChecked(True)
        rules_layout.addWidget(self.check_symmetry)

        self.check_balance = QCheckBox()
        self.check_balance.setChecked(True)
        rules_layout.addWidget(self.check_balance)

        self.check_ten_percent = QCheckBox()
        self.check_ten_percent.setChecked(True)
        rules_layout.addWidget(self.check_ten_percent)

        self.check_damtol = QCheckBox()
        self.check_damtol.setChecked(True)
        rules_layout.addWidget(self.check_damtol)

        # Phase 9.6: Disorientation Rule checkbox
        self.check_disorientation = QCheckBox()
        self.check_disorientation.setChecked(True)
        rules_layout.addWidget(self.check_disorientation)

        # Contiguity (COMPACT)
        contiguity_row = QHBoxLayout()
        contiguity_row.setSpacing(4)
        self.lbl_contiguity = QLabel()
        contiguity_row.addWidget(self.lbl_contiguity)
        self.spin_contiguity = QSpinBox()
        self.spin_contiguity.setMinimum(0)
        self.spin_contiguity.setMaximum(10)
        self.spin_contiguity.setValue(3)
        contiguity_row.addWidget(self.spin_contiguity)
        rules_layout.addLayout(contiguity_row)

        self.rules_group.setLayout(rules_layout)
        layout.addWidget(self.rules_group)

        # GA Parameters (COMPACT)
        # Phase 3 Update: Removed "Generations" (irrelevant for infinite loop)
        self.ga_group = QGroupBox()
        ga_layout = QVBoxLayout()
        ga_layout.setSpacing(4)
        ga_layout.setContentsMargins(6, 8, 6, 6)

        # Population Size (no enforced upper limit)
        pop_row = QHBoxLayout()
        pop_row.setSpacing(4)
        self.lbl_population = QLabel()
        pop_row.addWidget(self.lbl_population)
        self.spin_population = QSpinBox()
        self.spin_population.setMinimum(20)
        # Use the widest 32-bit int range to avoid capping population size in the UI
        self.spin_population.setMaximum(2_147_483_647)
        self.spin_population.setValue(100)
        self.spin_population.setSingleStep(10)
        pop_row.addWidget(self.spin_population)
        ga_layout.addLayout(pop_row)

        self.ga_group.setLayout(ga_layout)
        layout.addWidget(self.ga_group)

        layout.addStretch()

        scroll_area.setWidget(content)
        tab_layout.addWidget(scroll_area)

        return tab

    def _create_panel_config_tab(self) -> QWidget:
        """
        Tab 2: Panel Configuration (Auto vs Manual) - COMPACT with SCROLLABLE content.

        Phase 9.7: Only the content area scrolls, tab itself stays fixed.
        """
        # Tab container
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.setSpacing(0)

        # Scrollable content area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setFrameShape(QFrame.NoFrame)

        # Content widget
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(6)
        layout.setContentsMargins(4, 4, 4, 4)

        # Mode Selection (COMPACT)
        self.mode_group = QGroupBox()
        mode_layout = QVBoxLayout()
        mode_layout.setSpacing(4)
        mode_layout.setContentsMargins(6, 8, 6, 6)

        self.mode_button_group = QButtonGroup()
        self.radio_auto = QRadioButton()
        self.radio_manual = QRadioButton()
        self.radio_advanced = QRadioButton()
        self.mode_button_group.addButton(self.radio_auto)
        self.mode_button_group.addButton(self.radio_manual)
        self.mode_button_group.addButton(self.radio_advanced)
        self.radio_auto.setChecked(True)

        self.radio_auto.toggled.connect(self._on_mode_changed)
        self.radio_manual.toggled.connect(self._on_mode_changed)
        self.radio_advanced.toggled.connect(self._on_mode_changed)

        mode_layout.addWidget(self.radio_auto)
        mode_layout.addWidget(self.radio_manual)
        mode_layout.addWidget(self.radio_advanced)
        self.mode_group.setLayout(mode_layout)
        layout.addWidget(self.mode_group)

        # Auto Mode Settings (COMPACT)
        self.auto_settings_widget = self._create_auto_settings()
        layout.addWidget(self.auto_settings_widget)

        # Manual Mode Settings (COMPACT)
        self.manual_settings_widget = self._create_manual_settings()
        self.manual_settings_widget.setVisible(False)
        layout.addWidget(self.manual_settings_widget)

        # Advanced Mode Settings (Visual Matrix Designer)
        self.advanced_settings_widget = self._create_advanced_settings()
        self.advanced_settings_widget.setVisible(False)
        layout.addWidget(self.advanced_settings_widget)

        layout.addStretch()

        scroll_area.setWidget(content)
        tab_layout.addWidget(scroll_area)

        return tab

    def _create_auto_settings(self) -> QWidget:
        """Auto-Taper settings - COMPACT."""
        self.auto_group = QGroupBox()
        layout = QVBoxLayout()
        layout.setSpacing(4)
        layout.setContentsMargins(6, 8, 6, 6)

        # Number of panels
        panels_row = QHBoxLayout()
        panels_row.setSpacing(4)
        self.lbl_auto_panels = QLabel()
        panels_row.addWidget(self.lbl_auto_panels)
        self.spin_panels = QSpinBox()
        self.spin_panels.setMinimum(1)
        self.spin_panels.setMaximum(20)
        self.spin_panels.setValue(5)
        panels_row.addWidget(self.spin_panels)
        layout.addLayout(panels_row)

        # Taper Factor
        taper_row = QHBoxLayout()
        taper_row.setSpacing(4)
        self.lbl_taper = QLabel()
        taper_row.addWidget(self.lbl_taper)
        self.spin_taper = QDoubleSpinBox()
        self.spin_taper.setMinimum(0.0)
        self.spin_taper.setMaximum(1.0)
        self.spin_taper.setValue(0.5)
        self.spin_taper.setSingleStep(0.1)
        self.spin_taper.setDecimals(2)
        taper_row.addWidget(self.spin_taper)
        layout.addLayout(taper_row)

        self.lbl_taper_help = QLabel()
        self.lbl_taper_help.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 8px;")
        layout.addWidget(self.lbl_taper_help)

        self.auto_group.setLayout(layout)
        return self.auto_group

    def _create_manual_settings(self) -> QWidget:
        """Manual panel definition settings - COMPACT."""
        self.manual_group = QGroupBox()
        layout = QVBoxLayout()
        layout.setSpacing(4)
        layout.setContentsMargins(6, 8, 6, 6)

        # Number of panels
        panels_row = QHBoxLayout()
        panels_row.setSpacing(4)
        self.lbl_manual_panels = QLabel()
        panels_row.addWidget(self.lbl_manual_panels)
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
        self.lbl_panel_selector = QLabel()
        selector_row.addWidget(self.lbl_panel_selector)
        self.panel_selector = QComboBox()
        for i in range(5):
            self.panel_selector.addItem(f"Panel {i+1}", i)
        self.panel_selector.currentIndexChanged.connect(self._on_panel_selected)
        selector_row.addWidget(self.panel_selector)
        layout.addLayout(selector_row)

        # Panel Ply Counts (COMPACT)
        self.panel_counts_group = QGroupBox()
        panel_counts_layout = QVBoxLayout()
        panel_counts_layout.setSpacing(4)
        panel_counts_layout.setContentsMargins(6, 8, 6, 6)

        self.lbl_panel_0 = QLabel()
        self.lbl_panel_90 = QLabel()
        self.lbl_panel_45 = QLabel()
        self.lbl_panel_m45 = QLabel()

        self.spin_panel_0 = self._create_spinbox_row(self.lbl_panel_0, 10, panel_counts_layout)
        self.spin_panel_90 = self._create_spinbox_row(self.lbl_panel_90, 10, panel_counts_layout)
        self.spin_panel_45 = self._create_spinbox_row(self.lbl_panel_45, 10, panel_counts_layout)
        self.spin_panel_m45 = self._create_spinbox_row(self.lbl_panel_m45, 10, panel_counts_layout)

        # Apply button
        self.btn_apply_panel = QPushButton()
        self.btn_apply_panel.clicked.connect(self._on_apply_panel_config)
        panel_counts_layout.addWidget(self.btn_apply_panel)

        self.panel_counts_group.setLayout(panel_counts_layout)
        layout.addWidget(self.panel_counts_group)

        # Drop Strategy
        strategy_row = QHBoxLayout()
        strategy_row.setSpacing(4)
        self.lbl_drop_strategy = QLabel()
        strategy_row.addWidget(self.lbl_drop_strategy)
        self.strategy_combo = QComboBox()
        self.strategy_combo.addItem("Balanced", "balanced")
        self.strategy_combo.addItem("Drop 90° First", "drop_90_first")
        self.strategy_combo.addItem("Drop 0° First", "drop_0_first")
        self.strategy_combo.addItem("Outer First", "outer_first")
        strategy_row.addWidget(self.strategy_combo)
        layout.addLayout(strategy_row)

        # Status
        self.manual_status = QLabel()
        self.manual_status.setStyleSheet(f"color: #ffc107; font-size: 9px;")
        layout.addWidget(self.manual_status)

        self.manual_group.setLayout(layout)

        # Initialize panel_definitions with defaults
        self._initialize_panel_definitions()

        return self.manual_group

    def _create_advanced_settings(self) -> QWidget:
        """
        Advanced Mode Settings - Visual Matrix Designer integration.

        Provides access to the full Visual Matrix Designer for pixel-perfect
        ply definitions with engineering physics validation.
        """
        from ui.styles import STATUS_INFO, VIS_PRIMARY

        self.advanced_group = QGroupBox()
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 12, 10, 10)

        # Description
        desc_label = QLabel()
        desc_label.setWordWrap(True)
        desc_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        layout.addWidget(desc_label)
        self.lbl_advanced_desc = desc_label

        # Main action button
        self.btn_open_matrix_designer = QPushButton()
        self.btn_open_matrix_designer.setProperty("class", "launch")
        self.btn_open_matrix_designer.setMinimumHeight(60)
        self.btn_open_matrix_designer.clicked.connect(self._open_matrix_designer)
        layout.addWidget(self.btn_open_matrix_designer)

        # Status label
        self.lbl_matrix_status = QLabel()
        self.lbl_matrix_status.setStyleSheet(f"color: {STATUS_INFO}; font-size: 11px; font-weight: bold;")
        self.lbl_matrix_status.setWordWrap(True)
        layout.addWidget(self.lbl_matrix_status)

        # Drop strategy (shared with advanced mode)
        strategy_row_adv = QHBoxLayout()
        strategy_row_adv.setSpacing(4)
        self.lbl_drop_strategy_adv = QLabel("Drop Strategy:")
        strategy_row_adv.addWidget(self.lbl_drop_strategy_adv)
        self.strategy_combo_adv = QComboBox()
        self.strategy_combo_adv.addItem("Balanced", "balanced")
        self.strategy_combo_adv.addItem("Drop 90° First", "drop_90_first")
        self.strategy_combo_adv.addItem("Drop 0° First", "drop_0_first")
        self.strategy_combo_adv.addItem("Outer First", "outer_first")
        strategy_row_adv.addWidget(self.strategy_combo_adv)
        layout.addLayout(strategy_row_adv)

        # Feature highlights
        features_label = QLabel()
        features_label.setWordWrap(True)
        features_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 9px;")
        layout.addWidget(features_label)
        self.lbl_advanced_features = features_label

        self.advanced_group.setLayout(layout)

        # Initialize blueprint as None
        self.matrix_blueprint = None
        self._update_matrix_status_label()

        return self.advanced_group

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

    def _derive_master_counts_from_manual(self, panel_definitions):
        """
        Build guide stack ply counts from manual panel targets by taking
        the max count per angle across all panels. Ensures the master
        laminate is thick enough to support every panel's requirements.
        """
        angles = [0, 90, 45, -45]
        master_counts = {angle: 0 for angle in angles}
        for counts in panel_definitions.values():
            for angle in angles:
                master_counts[angle] = max(master_counts[angle], counts.get(angle, 0))
        return master_counts

    def _create_spinbox_row(self, label: QLabel, default_value: int,
                           parent_layout: QVBoxLayout) -> QSpinBox:
        """Helper to create a labeled spinbox - MAINTAINS COMFORTABLE SIZE."""
        row = QHBoxLayout()
        row.setSpacing(4)

        label.setMinimumWidth(80)
        row.addWidget(label)

        spinbox = QSpinBox()
        spinbox.setMinimum(0)
        spinbox.setMaximum(200)
        spinbox.setValue(default_value)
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

        self.canvas_title = QLabel()
        self.canvas_title.setProperty('class', 'section-header')
        self.canvas_title.setStyleSheet("padding: 2px; margin-bottom: 2px;")
        layout.addWidget(self.canvas_title)

        self.canvas = MatplotlibCanvas(self, width=8, height=5, dpi=100)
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

        self.console_title = QLabel()
        self.console_title.setProperty('class', 'section-header')
        self.console_title.setStyleSheet("padding: 2px; margin-bottom: 2px;")
        layout.addWidget(self.console_title)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.log_text.setMinimumHeight(50)
        layout.addWidget(self.log_text)

        return container


    # ========================================================================
    # PHASE 9.7: HOT-SWAP LOCALIZATION
    # ========================================================================

    def _update_ui_text(self):
        """
        Update all UI text based on current language.

        Phase 9.7: Enables instant language switching without restart.
        """
        # Window title
        self.setWindowTitle(tr('WINDOW_TITLE'))

        # Header
        self.company_label.setText(tr('COMPANY_NAME'))
        self.app_title.setText(tr('WINDOW_TITLE'))
        self.subtitle.setText("Config Studio v9.7")
        self.lang_label.setText(tr('LBL_LANGUAGE'))

        # Configuration Studio
        self.studio_title.setText("⚙️ CONFIGURATION STUDIO")

        # Tab titles
        self.config_tabs.setTabText(0, "Global Settings")
        self.config_tabs.setTabText(1, "Panel Config")

        # Tab 1: Global Settings
        self.master_group.setTitle("Master Laminate (Guide Stack)")
        self.lbl_0_plies.setText("0° Plies:")
        self.lbl_90_plies.setText("90° Plies:")
        self.lbl_45_plies.setText("+45° Plies:")
        self.lbl_m45_plies.setText("-45° Plies:")

        self.rules_group.setTitle(tr('GRP_RULES'))
        self.check_symmetry.setText(tr('LBL_SYMMETRY'))
        self.check_balance.setText(tr('LBL_BALANCE'))
        self.check_ten_percent.setText(tr('LBL_TEN_PERCENT'))
        self.check_damtol.setText(tr('LBL_DAMTOL'))
        self.check_disorientation.setText("Disorientation Rule (< 45°)")
        self.check_disorientation.setToolTip("Limits angle jump between adjacent plies to 45°")
        self.lbl_contiguity.setText(tr('LBL_CONTIGUITY'))

        self.ga_group.setTitle("Genetic Algorithm")
        self.lbl_population.setText("Population Size:")

        # Tab 2: Panel Config
        self.mode_group.setTitle("Configuration Mode")
        self.radio_auto.setText("Auto-Taper (Progressive)")
        self.radio_manual.setText("Manual Definition (Per-Panel)")
        self.radio_advanced.setText("Advanced (Visual Matrix Designer)")

        # Auto settings
        self.auto_group.setTitle("Auto-Taper Settings")
        self.lbl_auto_panels.setText("Number of Panels:")
        self.lbl_taper.setText("Taper Factor:")
        self.lbl_taper_help.setText("0.0 = No taper, 1.0 = Full taper")

        # Manual settings
        self.manual_group.setTitle("Manual Panel Definition")
        self.lbl_manual_panels.setText("Number of Panels:")
        self.lbl_panel_selector.setText("Configure Panel:")
        self.panel_counts_group.setTitle("Ply Counts for Selected Panel")
        self.lbl_panel_0.setText("0° Plies:")
        self.lbl_panel_90.setText("90° Plies:")
        self.lbl_panel_45.setText("+45° Plies:")
        self.lbl_panel_m45.setText("-45° Plies:")
        self.btn_apply_panel.setText("Apply to Panel")
        self.lbl_drop_strategy.setText("Drop Strategy:")
        self.manual_status.setText("⚠ Configure all panels before starting")

        # Advanced settings
        self.advanced_group.setTitle("Visual Matrix Designer")
        self.lbl_advanced_desc.setText(
            "The Visual Matrix Designer provides pixel-perfect control over ply orientations "
            "with engineering physics validation. Paint cell states interactively, set numeric "
            "targets per panel, and ensure manufacturability with automatic continuity checks."
        )
        self.btn_open_matrix_designer.setText("🎨 OPEN MATRIX DESIGNER")
        self.lbl_advanced_features.setText(
            "✓ Excel-like interactive grid | ✓ Paint brush tools for fast editing | "
            "✓ Per-panel target constraints | ✓ Physical continuity validation | "
            "✓ Real-time statistics | ✓ 60 FPS performance (20,000+ cells)"
        )
        self.lbl_drop_strategy_adv.setText("Drop Strategy:")
        self._update_matrix_status_label()

        # Buttons
        self.btn_start.setText(tr('BTN_START'))
        self.btn_stop.setText(tr('BTN_STOP'))

        # Audit button
        if hasattr(self, 'btn_audit') and self.btn_audit is not None:
            self.btn_audit.setText("🛡️ RUN CERTIFICATION AUDIT")

        # Visualization area
        self.canvas_title.setText(tr('SECTION_VISUALIZATION'))
        self.console_title.setText(tr('SECTION_CONSOLE'))

        # Progress bar and status
        self.progress_bar.setFormat(tr('PROGRESS_READY'))
        self.statusBar().showMessage(tr('STATUS_READY'))

        # Update canvas placeholder
        self.canvas._show_placeholder(tr('PLACEHOLDER_VIS'))


    # ========================================================================
    # EVENT HANDLERS - CONFIGURATION STUDIO
    # ========================================================================

    @Slot()
    def _on_mode_changed(self):
        """Handle mode switch (Auto vs Manual vs Advanced)."""
        is_auto = self.radio_auto.isChecked()
        is_manual = self.radio_manual.isChecked()
        is_advanced = self.radio_advanced.isChecked()

        # Show/hide appropriate settings widgets
        self.auto_settings_widget.setVisible(is_auto)
        self.manual_settings_widget.setVisible(is_manual)
        self.advanced_settings_widget.setVisible(is_advanced)

        # Master laminate group behavior:
        # - Auto mode: enabled (user defines master counts)
        # - Manual mode: disabled (derived from panel definitions)
        # - Advanced mode: disabled (derived from matrix blueprint)
        self.master_group.setEnabled(is_auto)

    @Slot()
    def _on_manual_panels_changed(self):
        """Handle change in number of panels (manual mode)."""
        num_panels = self.spin_panels_manual.value()

        # Update panel selector
        self.panel_selector.blockSignals(True)
        self.panel_selector.clear()
        for i in range(num_panels):
            self.panel_selector.addItem(f"Panel {i+1}", i)
        self.panel_selector.blockSignals(False)

        # Remove configs for panels that were trimmed out
        stale_panels = [idx for idx in list(self.panel_definitions.keys()) if idx >= num_panels]
        for idx in stale_panels:
            self.panel_definitions.pop(idx, None)

        # Initialize panel definitions for new panels
        for i in range(num_panels):
            if i not in self.panel_definitions:
                self.panel_definitions[i] = {0: 10, 90: 10, 45: 10, -45: 10}

        # Ensure current selection is valid and refresh spinboxes
        self.panel_selector.setCurrentIndex(min(self.current_panel_idx, num_panels - 1))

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

    @Slot()
    def _open_matrix_designer(self):
        """
        Open the Visual Matrix Designer dialog.

        Initializes or updates the matrix blueprint and launches the interactive editor.
        On accept, updates the status label and stores the blueprint for optimization.
        """
        from core.matrix_model import MatrixBlueprint
        from ui.matrix_editor import MatrixEditorDialog

        # Get master laminate configuration
        master_counts = {
            0: self.spin_0.value(),
            90: self.spin_90.value(),
            45: self.spin_45.value(),
            -45: self.spin_m45.value()
        }

        # Calculate max plies from master counts
        max_plies = sum(master_counts.values())

        if max_plies == 0:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self,
                "Configuration Required",
                "Please define the Master Laminate configuration first.\n\n"
                "Go to the 'Global Settings' tab and set the ply counts for each orientation."
            )
            return

        # Initialize blueprint if not exists
        if self.matrix_blueprint is None:
            # Ask for number of panels
            from PySide6.QtWidgets import QInputDialog
            num_panels, ok = QInputDialog.getInt(
                self,
                "Matrix Size",
                "Enter the number of panels:",
                5,      # value
                1,      # minValue
                100     # maxValue
            )

            if not ok:
                return

            self.matrix_blueprint = MatrixBlueprint(max_plies=max_plies, num_panels=num_panels)
        else:
            # Verify blueprint size matches current master counts
            if self.matrix_blueprint.max_plies != max_plies:
                from PySide6.QtWidgets import QMessageBox
                reply = QMessageBox.question(
                    self,
                    "Blueprint Size Mismatch",
                    f"Current blueprint has {self.matrix_blueprint.max_plies} plies, "
                    f"but master laminate has {max_plies} plies.\n\n"
                    f"Do you want to create a new blueprint?",
                    QMessageBox.Yes | QMessageBox.No
                )

                if reply == QMessageBox.Yes:
                    num_panels = self.matrix_blueprint.num_panels
                    self.matrix_blueprint = MatrixBlueprint(max_plies=max_plies, num_panels=num_panels)
                else:
                    return

        # Open the editor dialog
        dialog = MatrixEditorDialog(self.matrix_blueprint, parent=self)
        result = dialog.exec()

        if result == QDialog.Accepted:
            # Update status label
            self._update_matrix_status_label()

            # Show success message
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(
                self,
                "Blueprint Saved",
                f"Matrix blueprint configured successfully!\n\n"
                f"Size: {self.matrix_blueprint.max_plies} plies × {self.matrix_blueprint.num_panels} panels\n"
                f"You can now start the optimization."
            )

    def _update_matrix_status_label(self):
        """Update the matrix blueprint status label."""
        if self.matrix_blueprint is None:
            self.lbl_matrix_status.setText("📊 Status: No blueprint defined")
            self.lbl_matrix_status.setStyleSheet("color: #ffc107; font-size: 11px; font-weight: bold;")
        else:
            stats = self.matrix_blueprint.get_statistics()
            self.lbl_matrix_status.setText(
                f"✓ Blueprint Defined: {self.matrix_blueprint.max_plies} plies × "
                f"{self.matrix_blueprint.num_panels} panels | "
                f"Locked: {stats['locked_cells']} cells ({stats['percent_locked']:.1f}%)"
            )
            self.lbl_matrix_status.setStyleSheet("color: #28a745; font-size: 11px; font-weight: bold;")


    # ========================================================================
    # EVENT HANDLERS - MAIN ACTIONS
    # ========================================================================

    @Slot()
    def _on_language_changed(self):
        """
        Handle language change.

        Phase 9.7: Instant update - NO RESTART REQUIRED!
        """
        selected_code = self.language_combo.currentData()
        self.lang_manager.set_language(selected_code)

        # Phase 9.7: Update all UI text instantly
        self._update_ui_text()

        # Show confirmation (no restart needed!)
        QMessageBox.information(
            self,
            tr('DIALOG_INFO'),
            "Language updated successfully!\nDil başarıyla güncellendi!"
        )

    @Slot()
    def _on_start_clicked(self):
        """Handle Start Optimization button click (Phase 9.5 Hybrid)."""
        # Phase 9.6: Include disorientation_rule in config
        rule_config = RuleConfig(
            symmetry_enforced=self.check_symmetry.isChecked(),
            balance_enforced=self.check_balance.isChecked(),
            ten_percent_rule=self.check_ten_percent.isChecked(),
            damtol_rule=self.check_damtol.isChecked(),
            disorientation_rule=self.check_disorientation.isChecked(),
            max_contiguity=self.spin_contiguity.value()
        )

        # Phase 9.5/10: Determine mode and gather parameters
        is_auto_mode = self.radio_auto.isChecked()
        is_manual_mode = self.radio_manual.isChecked()
        is_advanced_mode = self.radio_advanced.isChecked()

        target_counts = None
        panel_definitions = None
        drop_strategy = "balanced"
        taper_factor = self.spin_taper.value() if is_auto_mode else 0.5
        num_panels = self.spin_panels.value()  # default; may override per mode
        matrix_blueprint = None

        if is_advanced_mode:
            # ADVANCED (VMD) MODE
            if self.matrix_blueprint is None:
                QMessageBox.warning(
                    self,
                    "Matrix Blueprint Required",
                    "Please define a Matrix Blueprint first by opening the Visual Matrix Designer."
                )
                return

            target_counts = {
                0: self.spin_0.value(),
                90: self.spin_90.value(),
                45: self.spin_45.value(),
                -45: self.spin_m45.value()
            }

            # Optional sanity validation of the master laminate counts
            is_valid, errors = InputValidator.validate_feasibility(target_counts, rule_config)
            if not is_valid:
                error_list = "\n".join(f"• {err}" for err in errors)
                error_msg = tr('VALIDATION_FAILED_DETAIL', errors=error_list)
                QMessageBox.warning(self, tr('DIALOG_WARNING'), error_msg)
                return

            num_panels = self.matrix_blueprint.num_panels
            matrix_blueprint = self.matrix_blueprint
            drop_strategy = self.strategy_combo_adv.currentData()

        elif is_auto_mode:
            # AUTO MODE
            target_counts = {
                0: self.spin_0.value(),
                90: self.spin_90.value(),
                45: self.spin_45.value(),
                -45: self.spin_m45.value()
            }

            # Pre-validate master laminate
            is_valid, errors = InputValidator.validate_feasibility(target_counts, rule_config)
            if not is_valid:
                error_list = "\n".join(f"• {err}" for err in errors)
                error_msg = tr('VALIDATION_FAILED_DETAIL', errors=error_list)
                QMessageBox.warning(self, tr('DIALOG_WARNING'), error_msg)
                return

            num_panels = self.spin_panels.value()
            taper_factor = self.spin_taper.value()
            panel_definitions = None
            drop_strategy = "balanced"

        elif is_manual_mode:
            # MANUAL MODE
            num_panels = self.spin_panels_manual.value()
            taper_factor = 0.5  # Not used in manual mode
            base_definitions = self.panel_definitions
            panel_definitions = {
                idx: base_definitions[idx].copy() for idx in range(num_panels) if idx in base_definitions
            }
            drop_strategy = self.strategy_combo.currentData()

            # Validate that all required panels are configured
            missing_panels = [idx + 1 for idx in range(num_panels) if idx not in base_definitions]
            if missing_panels:
                missing_list = ", ".join(str(p) for p in missing_panels)
                QMessageBox.warning(
                    self,
                    "Configuration Incomplete",
                    f"Please configure panel(s): {missing_list}."
                )
                return

            # Derive master (guide) ply counts from manual definitions
            target_counts = self._derive_master_counts_from_manual(panel_definitions)

            # Pre-validate master laminate built from manual targets
            is_valid, errors = InputValidator.validate_feasibility(target_counts, rule_config)
            if not is_valid:
                error_list = "\n".join(f"• {err}" for err in errors)
                error_msg = tr('VALIDATION_FAILED_DETAIL', errors=error_list)
                QMessageBox.warning(self, tr('DIALOG_WARNING'), error_msg)
                return

        else:
            # Fallback: no mode selected
            QMessageBox.warning(self, tr('DIALOG_WARNING'), "Please select a configuration mode.")
            return

        # Clear previous results
        self.log_text.clear()
        self.canvas._show_placeholder(tr('PLACEHOLDER_RUNNING'), '#00d4ff')

        # Phase 3: Choose engine type
        if self.use_anytime_engine:
            # NEW: Anytime engine with infinite loop
            self.worker = AnytimeOptimizationWorker(
                target_counts=target_counts,
                rule_config=rule_config,
                num_panels=num_panels,
                pop_size=self.spin_population.value(),
                panel_definitions=panel_definitions,
                drop_strategy=drop_strategy,
                taper_factor=taper_factor,
                matrix_blueprint=matrix_blueprint,
                stagnation_threshold=50,
                cataclysm_intensity=0.5
            )

            # Connect Anytime-specific signals
            self.worker.progress_updated.connect(self._on_anytime_progress_updated)
            self.worker.solution_found.connect(self._on_solution_found)  # LIVE updates!
            self.worker.log_message.connect(self._on_log_message)
            self.worker.optimization_complete.connect(self._on_optimization_finished)
            self.worker.error_occurred.connect(self._on_error_occurred)
            self.worker.finished.connect(self._on_worker_finished)

            # Switch progress bar to indeterminate mode (no max generations)
            self.progress_bar.setRange(0, 0)  # Indeterminate/marquee mode
            self.progress_bar.setFormat("Optimizing... (Stop when satisfied)")

        else:
            # LEGACY: Original generational engine
            # Phase 3: Hardcoded to 100 generations (UI input removed)
            self.worker = OptimizationWorker(
                target_counts=target_counts,
                rule_config=rule_config,
                num_panels=num_panels,
                generations=100,  # Hardcoded (no longer user-configurable)
                pop_size=self.spin_population.value(),
                panel_definitions=panel_definitions,
                drop_strategy=drop_strategy,
                taper_factor=taper_factor,
                matrix_blueprint=matrix_blueprint
            )

            # Connect legacy signals
            self.worker.progress_updated.connect(self._on_progress_updated)
            self.worker.log_message.connect(self._on_log_message)
            self.worker.optimization_finished.connect(self._on_optimization_finished)
            self.worker.error_occurred.connect(self._on_error_occurred)
            self.worker.finished.connect(self._on_worker_finished)

            # Normal progress bar
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setFormat(tr('PROGRESS_RUNNING', progress=0))

        # Update UI state
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.statusBar().showMessage(tr('STATUS_RUNNING'))

        # Start thread
        self.worker.start()

    @Slot()
    def _on_stop_clicked(self):
        """
        Handle Stop button click (Phase 3: Immediate UI feedback).

        CRITICAL: Provide instant UI feedback BEFORE waiting for worker to stop.
        """
        if self.worker and self.worker.isRunning():
            # IMMEDIATE UI feedback (don't wait for worker)
            self.btn_stop.setEnabled(False)  # Disable immediately
            self.statusBar().showMessage("Stopping optimization... Please wait")
            self.progress_bar.setFormat("Stopping...")

            # Request worker to stop (non-blocking call)
            self.worker.stop()

            # Note: Worker will emit finished signal when done,
            # which will trigger _on_worker_finished() to re-enable Start button

    @Slot(int, float, int)
    def _on_anytime_progress_updated(self, generation: int, fitness: float, stagnation: int):
        """
        Handle progress updates from Anytime engine.

        Phase 3: Real-time fitness display instead of percentage.

        Args:
            generation: Current generation number
            fitness: Current best fitness [0.0, 1.0]
            stagnation: Generations without improvement
        """
        # Update status bar with real-time info
        status_text = (
            f"Optimizing... Gen: {generation} | "
            f"Fitness: {fitness:.6f} | "
            f"Stagnation: {stagnation}/{self.worker.stagnation_threshold if self.worker else 50}"
        )
        self.statusBar().showMessage(status_text)

        # Update progress bar text (marquee mode, so no percentage)
        if stagnation > 0:
            self.progress_bar.setFormat(
                f"Gen {generation} | Fitness {fitness:.4f} | Stagnation {stagnation}"
            )
        else:
            self.progress_bar.setFormat(
                f"Gen {generation} | Fitness {fitness:.4f} | NEW BEST! 🎯"
            )

    @Slot(object)
    def _on_solution_found(self, sst):
        """
        Handle new solution discovery (LIVE visualization).

        Phase 3: This is called EVERY time the optimizer finds a better solution,
        enabling real-time "dancing charts" as the AI evolves.

        Args:
            sst: SST object representing current best solution
        """
        try:
            # Store current best
            if isinstance(sst, MatrixBlueprint):
                self.current_blueprint = sst
                pseudo = self._blueprint_to_sst(sst)
                self.current_sst = pseudo
                self._plot_sst(pseudo)
            else:
                self.current_sst = sst
                self._plot_sst(sst)

            # Log improvement (optional, can be noisy)
            # self.log_text.append(f"✓ New best solution found!")

        except Exception as e:
            # Don't crash on visualization errors, just log
            self.log_text.append(f"⚠ Visualization update failed: {str(e)}")

    @Slot(int, float)
    def _on_progress_updated(self, generation: int, fitness: float):
        """Update progress bar (Legacy engine only)."""
        max_gen = 100  # Hardcoded (UI input removed in Phase 3)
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
            if isinstance(sst, MatrixBlueprint):
                self.current_blueprint = sst
                pseudo = self._blueprint_to_sst(sst)
                self.current_sst = pseudo
                self._plot_sst(pseudo)
            else:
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

            # Enable audit button now that we have an SST
            if hasattr(self, 'btn_audit') and self.btn_audit is not None:
                self.btn_audit.setEnabled(True)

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
        """Cleanup when worker finishes (Phase 3: Enhanced for Anytime engine)."""
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)

        # Reset progress bar to normal mode
        if self.use_anytime_engine:
            self.progress_bar.setRange(0, 100)  # Exit marquee mode
            self.progress_bar.setValue(100)
            self.progress_bar.setFormat("Optimization stopped")

        # Worker cleanup
        self.worker = None


    # ========================================================================
    # CERTIFICATION AUDIT SYSTEM
    # ========================================================================

    def _prepare_data_for_audit(self) -> np.ndarray:
        """
        Convert the current SST object to the strict numpy array format
        required by the audit_engine.

        The audit engine expects:
        - 2D NumPy array (plies x panels) with int8 dtype
        - Values: 0 (0°), 1 (90°), 2 (+45°), 3 (-45°), -2 (DROP), -1 (FREE/ERROR)

        This method handles both index-based (0, 1, 2, 3) and angle-based (0, 90, 45, -45)
        representations by using a robust mapping from core.dna constants.

        Returns:
            np.ndarray: Grid in audit engine format

        Raises:
            ValueError: If no SST is available or data is invalid
        """
        if self.current_sst is None:
            raise ValueError("No SST available. Please run optimization first.")

        num_plies = self.current_sst.guide_ply_count
        num_panels = self.current_sst.num_panels

        # Create robust mapping from core.dna constants to audit engine format
        # This handles both index-based and angle-based representations
        mapping = {
            PLY_0: 0,      # 0° → audit index 0
            PLY_90: 1,     # 90° → audit index 1
            PLY_45: 2,     # +45° → audit index 2
            PLY_M45: 3,    # -45° → audit index 3
            -2: -2,        # DROP stays DROP
            -1: -1,        # FREE stays FREE
        }

        # Also add integer representations (in case PLY constants are different)
        mapping[0] = 0
        mapping[1] = 1
        mapping[2] = 2
        mapping[3] = 3

        # Initialize grid with -2 (DROP) - this represents empty cells
        grid = np.full((num_plies, num_panels), -2, dtype=np.int8)

        # Track unmapped values for debugging
        unmapped_values = set()

        # Fill in the actual ply values where they exist
        for panel_idx in range(num_panels):
            mask = self.current_sst.panel_masks[panel_idx]

            # Validate mask dimensions
            if len(mask) != num_plies:
                raise ValueError(
                    f"Panel {panel_idx + 1} mask length ({len(mask)}) doesn't match "
                    f"guide_ply_count ({num_plies})"
                )

            for ply_idx in range(num_plies):
                if mask[ply_idx]:  # If ply exists in this panel
                    ply_value = self.current_sst.guide_stack[ply_idx]

                    # Use mapping to convert to audit engine format
                    if ply_value in mapping:
                        grid[ply_idx, panel_idx] = mapping[ply_value]
                    else:
                        # Unknown value - log and mark as error
                        unmapped_values.add(ply_value)
                        self.log_text.append(
                            f"WARNING: Unknown ply value {ply_value} at "
                            f"Panel {panel_idx + 1}, Ply {ply_idx}. Treating as FREE/ERROR."
                        )
                        grid[ply_idx, panel_idx] = -1  # Mark as FREE/ERROR

        # Log any unmapped values found
        if unmapped_values:
            self.log_text.append(
                f"WARNING: Found unmapped ply values: {sorted(unmapped_values)}"
            )
            self.log_text.append(
                f"Expected values: PLY_0={PLY_0}, PLY_90={PLY_90}, "
                f"PLY_45={PLY_45}, PLY_M45={PLY_M45}"
            )

        # Validation: Check if grid is not empty
        if np.all(grid == -2):
            raise ValueError("Grid is completely empty (all drops). Invalid SST.")

        # Log grid statistics
        self.log_text.append("\n" + "="*60)
        self.log_text.append("AUDIT DATA PREPARATION:")
        self.log_text.append(f"  Grid Size: {num_plies} plies × {num_panels} panels")
        self.log_text.append(f"  0° Plies: {np.sum(grid == 0)}")
        self.log_text.append(f"  90° Plies: {np.sum(grid == 1)}")
        self.log_text.append(f"  +45° Plies: {np.sum(grid == 2)}")
        self.log_text.append(f"  -45° Plies: {np.sum(grid == 3)}")
        self.log_text.append(f"  Drops: {np.sum(grid == -2)}")
        self.log_text.append(f"  Free/Error: {np.sum(grid == -1)}")
        self.log_text.append("="*60 + "\n")

        return grid

    @Slot()
    def _on_run_audit_clicked(self):
        """
        Handle the Certification Audit button click.

        This method:
        1. Validates that an SST exists
        2. Converts the SST to audit engine format
        3. Runs the full audit
        4. Opens the AuditReportDialog with results
        """
        from PySide6.QtWidgets import QApplication

        # Check if SST exists
        if self.current_sst is None:
            QMessageBox.warning(
                self,
                "No SST Available",
                "Please run the optimization first to generate an SST.\n\n"
                "The audit system validates the optimized stacking sequence "
                "against 15 aerospace industry standard rules."
            )
            return

        # Show progress cursor
        QApplication.setOverrideCursor(Qt.WaitCursor)

        try:
            # Log audit start
            self.log_text.append("\n" + "="*60)
            self.log_text.append("🛡️ STARTING CERTIFICATION AUDIT...")
            self.log_text.append("="*60)
            self.statusBar().showMessage("Running certification audit...")

            # Prepare data
            grid = self._prepare_data_for_audit()

            # Run audit
            self.log_text.append("Running 15 validation rules...")
            audit_results = audit_engine.run_full_audit(grid)

            # Log summary
            summary = audit_results['summary']
            self.log_text.append("\nAUDIT COMPLETE:")
            self.log_text.append(f"  Overall Score: {summary['average_score']:.2f}/100")
            self.log_text.append(f"  Rules Passed: {summary['passed_rules']}/{summary['total_rules']}")
            self.log_text.append(f"  Critical Failures: {summary['critical_failures']}")
            self.log_text.append(f"  Status: {'✅ PASSED' if summary['overall_pass'] else '❌ FAILED'}")
            self.log_text.append("="*60 + "\n")

            # Update status bar
            status_text = (
                f"Audit Complete: {summary['average_score']:.1f}/100 - "
                f"{summary['passed_rules']}/{summary['total_rules']} passed"
            )
            self.statusBar().showMessage(status_text)

            # Restore cursor before showing dialog
            QApplication.restoreOverrideCursor()

            # Open audit report dialog
            dialog = AuditReportDialog(audit_results, parent=self)
            dialog.exec()

        except ValueError as ve:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(
                self,
                "Validation Error",
                f"Failed to prepare audit data:\n\n{str(ve)}\n\n"
                "Please check the console log for details."
            )
            self.log_text.append(f"\nAUDIT ERROR: {str(ve)}\n")
            self.statusBar().showMessage("Audit failed - validation error")

        except Exception as e:
            QApplication.restoreOverrideCursor()
            import traceback
            error_details = traceback.format_exc()

            QMessageBox.critical(
                self,
                "Audit Failed",
                f"An error occurred during the audit:\n\n{str(e)}\n\n"
                "Check the console log for details."
            )

            self.log_text.append("\n" + "="*60)
            self.log_text.append("AUDIT ERROR:")
            self.log_text.append(str(e))
            self.log_text.append("\nDetails:")
            self.log_text.append(error_details)
            self.log_text.append("="*60 + "\n")

            self.statusBar().showMessage("Audit failed - error occurred")


    # ========================================================================
    # VISUALIZATION (Same as Phase 9)
    # ========================================================================

    def _blueprint_to_sst(self, blueprint: MatrixBlueprint):
        """
        Convert MatrixBlueprint to a lightweight SST-like object for plotting.
        """
        class _PseudoSST:
            pass

        num_panels = blueprint.num_panels
        num_plies = blueprint.max_plies
        grid = blueprint.grid
        keep_mask = grid != FORCED_EMPTY

        guide_stack = np.zeros(num_plies, dtype=int)
        for r in range(num_plies):
            row_vals = grid[r, :]
            valid = row_vals[row_vals != FORCED_EMPTY]
            guide_stack[r] = int(valid[0]) if valid.size > 0 else 0

        panel_masks = [keep_mask[:, p].copy() for p in range(num_panels)]

        pseudo = _PseudoSST()
        pseudo.num_panels = num_panels
        pseudo.guide_ply_count = num_plies
        pseudo.panel_masks = panel_masks
        pseudo.guide_stack = guide_stack
        return pseudo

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
