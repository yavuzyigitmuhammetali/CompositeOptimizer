"""
TUSAŞ/Boeing Digital Cockpit Main Window.
Aerospace-grade professional interface with internationalization support.

Phase 9: Professional GUI with Digital Cockpit Aesthetic
"""
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QSpinBox, QCheckBox, QPushButton, QTextEdit, QProgressBar,
    QMessageBox, QSplitter, QFrame, QComboBox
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
        # Configure matplotlib for dark theme
        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor=DEEP_SPACE)
        self.axes = self.fig.add_subplot(111)
        self.axes.set_facecolor(DEEP_SPACE)
        super().__init__(self.fig)
        self.setParent(parent)

        # Initial placeholder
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
# MAIN WINDOW CLASS
# ============================================================================

class MainWindow(QMainWindow):
    """
    Main Application Window - Digital Cockpit Interface.

    Layout Architecture:
        ┌─────────────────────────────────────────────────────────┐
        │  HEADER BAR (TUSAŞ/Boeing + Language Selector)          │
        ├───────────────┬─────────────────────────────────────────┤
        │               │                                         │
        │   CONTROL     │      VISUALIZATION AREA (HUD)           │
        │   PANEL       │      - Matplotlib Canvas                │
        │   (Settings)  │      - Log Console                      │
        │               │                                         │
        ├───────────────┴─────────────────────────────────────────┤
        │  PROGRESS BAR (Status)                                  │
        └─────────────────────────────────────────────────────────┘
    """

    def __init__(self):
        super().__init__()
        self.worker = None
        self.current_sst = None
        self.lang_manager = LanguageManager()

        # Apply aerospace theme
        self.setStyleSheet(get_stylesheet())

        # Initialize UI
        self._init_ui()

    def _init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle(tr('WINDOW_TITLE'))
        self.setGeometry(100, 50, 1600, 1000)

        # Central widget container
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Header Bar
        header = self._create_header()
        main_layout.addWidget(header)

        # Main Content (Sidebar + Content Area)
        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(8, 8, 8, 8)
        content_layout.setSpacing(8)

        # Left: Control Panel
        sidebar = self._create_control_panel()
        content_layout.addWidget(sidebar, stretch=1)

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
    # HEADER BAR
    # ========================================================================

    def _create_header(self) -> QWidget:
        """Create the application header with branding and language selector."""
        header_widget = QWidget()
        header_widget.setStyleSheet(get_header_style())
        header_widget.setFixedHeight(70)

        layout = QHBoxLayout(header_widget)
        layout.setContentsMargins(20, 10, 20, 10)

        # Company Logo/Name
        company_label = QLabel(tr('COMPANY_NAME'))
        company_label.setProperty('class', 'company')
        company_font = QFont()
        company_font.setPointSize(20)
        company_font.setBold(True)
        company_font.setLetterSpacing(QFont.AbsoluteSpacing, 3)
        company_label.setFont(company_font)
        layout.addWidget(company_label)

        # Divider
        divider = QFrame()
        divider.setFrameShape(QFrame.VLine)
        divider.setFixedWidth(2)
        layout.addWidget(divider)

        # Application Title
        app_title = QLabel(tr('WINDOW_TITLE'))
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        app_title.setFont(title_font)
        layout.addWidget(app_title)

        layout.addStretch()

        # Subtitle
        subtitle = QLabel(tr('APP_SUBTITLE'))
        subtitle_font = QFont()
        subtitle_font.setPointSize(10)
        subtitle.setFont(subtitle_font)
        subtitle.setStyleSheet(f"color: {TEXT_MUTED};")
        layout.addWidget(subtitle)

        # Language Selector
        lang_layout = QHBoxLayout()
        lang_label = QLabel(tr('LBL_LANGUAGE'))
        lang_label.setStyleSheet("font-size: 11px;")
        lang_layout.addWidget(lang_label)

        self.language_combo = QComboBox()
        languages = self.lang_manager.get_available_languages()
        for code, name in languages.items():
            self.language_combo.addItem(name, code)

        # Set current language
        current_lang = self.lang_manager.get_language()
        index = self.language_combo.findData(current_lang)
        if index >= 0:
            self.language_combo.setCurrentIndex(index)

        self.language_combo.currentIndexChanged.connect(self._on_language_changed)
        lang_layout.addWidget(self.language_combo)

        layout.addLayout(lang_layout)

        return header_widget


    # ========================================================================
    # CONTROL PANEL (LEFT SIDEBAR)
    # ========================================================================

    def _create_control_panel(self) -> QWidget:
        """Create the left control panel with all settings."""
        panel_widget = QWidget()
        panel_widget.setMaximumWidth(400)
        layout = QVBoxLayout(panel_widget)
        layout.setSpacing(12)

        # Section Title
        title = QLabel(tr('SECTION_SETTINGS'))
        title.setProperty('class', 'section-header')
        layout.addWidget(title)

        # Ply Count Group
        ply_group = self._create_ply_count_group()
        layout.addWidget(ply_group)

        # Rules Group
        rules_group = self._create_rules_group()
        layout.addWidget(rules_group)

        # Advanced Settings Group
        advanced_group = self._create_advanced_group()
        layout.addWidget(advanced_group)

        layout.addStretch()

        # Action Buttons
        self.btn_start = QPushButton(tr('BTN_START'))
        self.btn_start.setProperty('class', 'launch')
        self.btn_start.clicked.connect(self._on_start_clicked)
        layout.addWidget(self.btn_start)

        self.btn_stop = QPushButton(tr('BTN_STOP'))
        self.btn_stop.setProperty('class', 'stop')
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        layout.addWidget(self.btn_stop)

        return panel_widget

    def _create_ply_count_group(self) -> QGroupBox:
        """Create ply count input group."""
        group = QGroupBox(tr('GRP_PLY_COUNTS'))
        layout = QVBoxLayout()
        layout.setSpacing(8)

        self.spin_0 = self._create_spinbox_row(
            tr('LBL_PLY_0'), 10, layout, tr('TIP_PLY_0'))
        self.spin_90 = self._create_spinbox_row(
            tr('LBL_PLY_90'), 10, layout, tr('TIP_PLY_90'))
        self.spin_45 = self._create_spinbox_row(
            tr('LBL_PLY_45'), 10, layout, tr('TIP_PLY_45'))
        self.spin_m45 = self._create_spinbox_row(
            tr('LBL_PLY_M45'), 10, layout, tr('TIP_PLY_M45'))

        group.setLayout(layout)
        return group

    def _create_rules_group(self) -> QGroupBox:
        """Create design rules group."""
        group = QGroupBox(tr('GRP_RULES'))
        layout = QVBoxLayout()
        layout.setSpacing(10)

        self.check_symmetry = QCheckBox(tr('LBL_SYMMETRY'))
        self.check_symmetry.setChecked(True)
        self.check_symmetry.setToolTip(tr('TIP_SYMMETRY'))
        layout.addWidget(self.check_symmetry)

        self.check_balance = QCheckBox(tr('LBL_BALANCE'))
        self.check_balance.setChecked(True)
        self.check_balance.setToolTip(tr('TIP_BALANCE'))
        layout.addWidget(self.check_balance)

        self.check_ten_percent = QCheckBox(tr('LBL_TEN_PERCENT'))
        self.check_ten_percent.setChecked(True)
        self.check_ten_percent.setToolTip(tr('TIP_TEN_PERCENT'))
        layout.addWidget(self.check_ten_percent)

        self.check_damtol = QCheckBox(tr('LBL_DAMTOL'))
        self.check_damtol.setChecked(True)
        self.check_damtol.setToolTip(tr('TIP_DAMTOL'))
        layout.addWidget(self.check_damtol)

        # Contiguity setting
        contiguity_row = QHBoxLayout()
        contiguity_label = QLabel(tr('LBL_CONTIGUITY'))
        contiguity_row.addWidget(contiguity_label)

        self.spin_contiguity = QSpinBox()
        self.spin_contiguity.setMinimum(2)
        self.spin_contiguity.setMaximum(10)
        self.spin_contiguity.setValue(3)
        self.spin_contiguity.setToolTip(tr('TIP_CONTIGUITY'))
        contiguity_row.addWidget(self.spin_contiguity)

        layout.addLayout(contiguity_row)

        group.setLayout(layout)
        return group

    def _create_advanced_group(self) -> QGroupBox:
        """Create advanced settings group."""
        group = QGroupBox(tr('GRP_ADVANCED'))
        layout = QVBoxLayout()
        layout.setSpacing(8)

        # Panels
        panels_row = QHBoxLayout()
        panels_row.addWidget(QLabel(tr('LBL_PANELS')))
        self.spin_panels = QSpinBox()
        self.spin_panels.setMinimum(1)
        self.spin_panels.setMaximum(20)
        self.spin_panels.setValue(5)
        self.spin_panels.setToolTip(tr('TIP_PANELS'))
        panels_row.addWidget(self.spin_panels)
        layout.addLayout(panels_row)

        # Generations
        gen_row = QHBoxLayout()
        gen_row.addWidget(QLabel(tr('LBL_GENERATIONS')))
        self.spin_generations = QSpinBox()
        self.spin_generations.setMinimum(10)
        self.spin_generations.setMaximum(1000)
        self.spin_generations.setValue(100)
        self.spin_generations.setSingleStep(10)
        self.spin_generations.setToolTip(tr('TIP_GENERATIONS'))
        gen_row.addWidget(self.spin_generations)
        layout.addLayout(gen_row)

        # Population
        pop_row = QHBoxLayout()
        pop_row.addWidget(QLabel(tr('LBL_POPULATION')))
        self.spin_population = QSpinBox()
        self.spin_population.setMinimum(20)
        self.spin_population.setMaximum(500)
        self.spin_population.setValue(100)
        self.spin_population.setSingleStep(10)
        self.spin_population.setToolTip(tr('TIP_POPULATION'))
        pop_row.addWidget(self.spin_population)
        layout.addLayout(pop_row)

        group.setLayout(layout)
        return group

    def _create_spinbox_row(self, label_text: str, default_value: int,
                           parent_layout: QVBoxLayout, tooltip: str = "") -> QSpinBox:
        """Helper to create a labeled spinbox."""
        row = QHBoxLayout()
        label = QLabel(label_text)
        label.setMinimumWidth(120)
        if tooltip:
            label.setToolTip(tooltip)
        row.addWidget(label)

        spinbox = QSpinBox()
        spinbox.setMinimum(0)
        spinbox.setMaximum(200)
        spinbox.setValue(default_value)
        if tooltip:
            spinbox.setToolTip(tooltip)
        row.addWidget(spinbox)

        parent_layout.addLayout(row)
        return spinbox


    # ========================================================================
    # VISUALIZATION AREA (RIGHT SIDE)
    # ========================================================================

    def _create_visualization_area(self) -> QWidget:
        """Create the visualization area with HUD-style display."""
        viz_widget = QWidget()
        layout = QVBoxLayout(viz_widget)
        layout.setSpacing(8)

        # Splitter for canvas and console
        splitter = QSplitter(Qt.Vertical)

        # Top: Matplotlib Canvas
        canvas_container = self._create_canvas_container()
        splitter.addWidget(canvas_container)

        # Bottom: Console
        console_container = self._create_console_container()
        splitter.addWidget(console_container)

        # Set initial sizes (70% canvas, 30% console)
        splitter.setSizes([700, 300])

        layout.addWidget(splitter)

        return viz_widget

    def _create_canvas_container(self) -> QWidget:
        """Create the matplotlib canvas container."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(5, 5, 5, 5)

        # Title
        title = QLabel(tr('SECTION_VISUALIZATION'))
        title.setProperty('class', 'section-header')
        layout.addWidget(title)

        # Canvas
        self.canvas = MatplotlibCanvas(self, width=8, height=5, dpi=100)
        layout.addWidget(self.canvas)

        return container

    def _create_console_container(self) -> QWidget:
        """Create the log console container."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(5, 5, 5, 5)

        # Title
        title = QLabel(tr('SECTION_CONSOLE'))
        title.setProperty('class', 'section-header')
        layout.addWidget(title)

        # Console text area
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        layout.addWidget(self.log_text)

        return container


    # ========================================================================
    # EVENT HANDLERS
    # ========================================================================

    @Slot()
    def _on_language_changed(self):
        """Handle language change."""
        selected_code = self.language_combo.currentData()
        self.lang_manager.set_language(selected_code)

        # Show restart message
        QMessageBox.information(
            self,
            tr('DIALOG_INFO'),
            "Language will update on next restart.\nDil değişikliği yeniden başlatmada uygulanacak."
        )

    @Slot()
    def _on_start_clicked(self):
        """Handle Start Optimization button click."""
        # Gather inputs
        target_counts = {
            0: self.spin_0.value(),
            90: self.spin_90.value(),
            45: self.spin_45.value(),
            -45: self.spin_m45.value()
        }

        rule_config = RuleConfig(
            symmetry_enforced=self.check_symmetry.isChecked(),
            balance_enforced=self.check_balance.isChecked(),
            ten_percent_rule=self.check_ten_percent.isChecked(),
            damtol_rule=self.check_damtol.isChecked(),
            max_contiguity=self.spin_contiguity.value()
        )

        # Pre-validate
        is_valid, errors = InputValidator.validate_feasibility(target_counts, rule_config)
        if not is_valid:
            error_list = "\n".join(f"• {err}" for err in errors)
            error_msg = tr('VALIDATION_FAILED_DETAIL', errors=error_list)
            QMessageBox.warning(self, tr('DIALOG_WARNING'), error_msg)
            return

        # Clear previous results
        self.log_text.clear()
        self.canvas._show_placeholder(tr('PLACEHOLDER_RUNNING'), '#00d4ff')

        # Create and start worker
        self.worker = OptimizationWorker(
            target_counts=target_counts,
            rule_config=rule_config,
            num_panels=self.spin_panels.value(),
            generations=self.spin_generations.value(),
            pop_size=self.spin_population.value()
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
        """Handle successful completion."""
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
    # VISUALIZATION
    # ========================================================================

    def _plot_sst(self, sst):
        """Plot SST on canvas with aerospace theme."""
        self.canvas.axes.clear()
        self.canvas.axes.set_facecolor(DEEP_SPACE)

        num_panels = sst.num_panels
        num_plies = sst.guide_ply_count

        # Create grid
        grid = np.full((num_plies, num_panels), -1, dtype=int)

        for p in range(num_panels):
            mask = sst.panel_masks[p]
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
