"""
Main GUI Window for Composite Optimizer.
Professional desktop interface using PySide6 (Qt).
"""
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QSpinBox, QCheckBox, QPushButton, QTextEdit, QProgressBar,
    QMessageBox, QSplitter, QFrame
)
from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QFont, QPalette, QColor

import matplotlib
matplotlib.use('QtAgg')  # Use Qt backend for matplotlib
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap

from core.rules import RuleConfig, InputValidator
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45
from ui.worker import OptimizationWorker


class MatplotlibCanvas(FigureCanvasQTAgg):
    """Embedded Matplotlib Figure for Qt."""

    def __init__(self, parent=None, width=8, height=6, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        self.axes = self.fig.add_subplot(111)
        super().__init__(self.fig)
        self.setParent(parent)

        # Initial placeholder
        self.axes.text(0.5, 0.5, 'Optimization Result Will Appear Here',
                      ha='center', va='center', fontsize=14, color='gray',
                      transform=self.axes.transAxes)
        self.axes.set_xticks([])
        self.axes.set_yticks([])


class MainWindow(QMainWindow):
    """
    Main Application Window.
    Layout: Left Sidebar (Inputs) | Right Area (Visualization + Logs) | Bottom Progress Bar
    """

    def __init__(self):
        super().__init__()
        self.worker = None  # Optimization worker thread
        self.current_sst = None  # Store result for potential re-plotting

        self.setWindowTitle("Aerospace Composite Optimizer - PySide6 Dashboard")
        self.setGeometry(100, 100, 1400, 900)

        # Central Widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Main Layout (Horizontal: Sidebar | Content)
        main_layout = QHBoxLayout(central_widget)

        # Left Sidebar
        sidebar = self._create_sidebar()
        main_layout.addWidget(sidebar, stretch=1)

        # Right Content Area
        content = self._create_content_area()
        main_layout.addWidget(content, stretch=3)

        # Status Bar
        self.statusBar().showMessage("Ready to optimize. Configure inputs and press Start.")

    def _create_sidebar(self) -> QWidget:
        """Creates the left sidebar with input controls."""
        sidebar_widget = QWidget()
        sidebar_widget.setMaximumWidth(350)
        layout = QVBoxLayout(sidebar_widget)

        # Title
        title = QLabel("Optimization Settings")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        # Ply Count Group
        ply_group = QGroupBox("Target Ply Counts")
        ply_layout = QVBoxLayout()

        self.spin_0 = self._create_spinbox_row("0° Plies:", 10, ply_layout)
        self.spin_90 = self._create_spinbox_row("90° Plies:", 10, ply_layout)
        self.spin_45 = self._create_spinbox_row("+45° Plies:", 10, ply_layout)
        self.spin_m45 = self._create_spinbox_row("-45° Plies:", 10, ply_layout)

        ply_group.setLayout(ply_layout)
        layout.addWidget(ply_group)

        # Rules Group
        rules_group = QGroupBox("Design Rules")
        rules_layout = QVBoxLayout()

        self.check_symmetry = QCheckBox("Enforce Symmetry")
        self.check_symmetry.setChecked(True)
        rules_layout.addWidget(self.check_symmetry)

        self.check_balance = QCheckBox("Enforce Balance (±45° equal)")
        self.check_balance.setChecked(True)
        rules_layout.addWidget(self.check_balance)

        self.check_ten_percent = QCheckBox("10% Rule (Each angle ≥10%)")
        self.check_ten_percent.setChecked(True)
        rules_layout.addWidget(self.check_ten_percent)

        self.check_damtol = QCheckBox("Damtol Rule (No 0° on surface)")
        self.check_damtol.setChecked(True)
        rules_layout.addWidget(self.check_damtol)

        # Contiguity setting
        contiguity_row = QHBoxLayout()
        contiguity_row.addWidget(QLabel("Max Contiguity:"))
        self.spin_contiguity = QSpinBox()
        self.spin_contiguity.setMinimum(2)
        self.spin_contiguity.setMaximum(10)
        self.spin_contiguity.setValue(3)
        self.spin_contiguity.setToolTip("Maximum consecutive plies of same angle")
        contiguity_row.addWidget(self.spin_contiguity)
        rules_layout.addLayout(contiguity_row)

        rules_group.setLayout(rules_layout)
        layout.addWidget(rules_group)

        # Advanced Settings Group
        advanced_group = QGroupBox("Advanced Settings")
        advanced_layout = QVBoxLayout()

        # Number of panels
        panels_row = QHBoxLayout()
        panels_row.addWidget(QLabel("Number of Panels:"))
        self.spin_panels = QSpinBox()
        self.spin_panels.setMinimum(1)
        self.spin_panels.setMaximum(20)
        self.spin_panels.setValue(5)
        panels_row.addWidget(self.spin_panels)
        advanced_layout.addLayout(panels_row)

        # Generations
        gen_row = QHBoxLayout()
        gen_row.addWidget(QLabel("GA Generations:"))
        self.spin_generations = QSpinBox()
        self.spin_generations.setMinimum(10)
        self.spin_generations.setMaximum(1000)
        self.spin_generations.setValue(100)
        self.spin_generations.setSingleStep(10)
        gen_row.addWidget(self.spin_generations)
        advanced_layout.addLayout(gen_row)

        # Population size
        pop_row = QHBoxLayout()
        pop_row.addWidget(QLabel("Population Size:"))
        self.spin_population = QSpinBox()
        self.spin_population.setMinimum(20)
        self.spin_population.setMaximum(500)
        self.spin_population.setValue(100)
        self.spin_population.setSingleStep(10)
        pop_row.addWidget(self.spin_population)
        advanced_layout.addLayout(pop_row)

        advanced_group.setLayout(advanced_layout)
        layout.addWidget(advanced_group)

        # Start Button
        self.btn_start = QPushButton("START OPTIMIZATION")
        self.btn_start.setMinimumHeight(50)
        self.btn_start.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                font-size: 16px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #218838;
            }
            QPushButton:pressed {
                background-color: #1e7e34;
            }
            QPushButton:disabled {
                background-color: #6c757d;
            }
        """)
        self.btn_start.clicked.connect(self._on_start_clicked)
        layout.addWidget(self.btn_start)

        # Stop Button
        self.btn_stop = QPushButton("STOP")
        self.btn_stop.setMinimumHeight(40)
        self.btn_stop.setStyleSheet("""
            QPushButton {
                background-color: #dc3545;
                color: white;
                font-size: 14px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #c82333;
            }
        """)
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        layout.addWidget(self.btn_stop)

        layout.addStretch()
        return sidebar_widget

    def _create_spinbox_row(self, label_text: str, default_value: int, parent_layout: QVBoxLayout) -> QSpinBox:
        """Helper to create a labeled spinbox."""
        row = QHBoxLayout()
        label = QLabel(label_text)
        label.setMinimumWidth(100)
        row.addWidget(label)

        spinbox = QSpinBox()
        spinbox.setMinimum(0)
        spinbox.setMaximum(200)
        spinbox.setValue(default_value)
        row.addWidget(spinbox)

        parent_layout.addLayout(row)
        return spinbox

    def _create_content_area(self) -> QWidget:
        """Creates the right content area with visualization and logs."""
        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)

        # Splitter to divide visualization and logs
        splitter = QSplitter(Qt.Vertical)

        # Top: Matplotlib Canvas
        canvas_frame = QFrame()
        canvas_frame.setFrameStyle(QFrame.StyledPanel)
        canvas_layout = QVBoxLayout(canvas_frame)
        canvas_layout.setContentsMargins(5, 5, 5, 5)

        canvas_title = QLabel("Stacking Sequence Table (SST) Visualization")
        canvas_title_font = QFont()
        canvas_title_font.setPointSize(12)
        canvas_title_font.setBold(True)
        canvas_title.setFont(canvas_title_font)
        canvas_layout.addWidget(canvas_title)

        self.canvas = MatplotlibCanvas(self, width=8, height=5, dpi=100)
        canvas_layout.addWidget(self.canvas)

        splitter.addWidget(canvas_frame)

        # Bottom: Log Console
        log_frame = QFrame()
        log_frame.setFrameStyle(QFrame.StyledPanel)
        log_layout = QVBoxLayout(log_frame)
        log_layout.setContentsMargins(5, 5, 5, 5)

        log_title = QLabel("Optimization Log Console")
        log_title_font = QFont()
        log_title_font.setPointSize(11)
        log_title_font.setBold(True)
        log_title.setFont(log_title_font)
        log_layout.addWidget(log_title)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Courier", 9))
        self.log_text.setStyleSheet("background-color: #1e1e1e; color: #00ff00;")
        log_layout.addWidget(self.log_text)

        splitter.addWidget(log_frame)

        # Set initial splitter sizes (70% canvas, 30% logs)
        splitter.setSizes([700, 300])

        layout.addWidget(splitter)

        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("Ready - 0%")
        layout.addWidget(self.progress_bar)

        return content_widget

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
            error_msg = "Input Validation Failed:\n\n" + "\n".join(f"• {err}" for err in errors)
            QMessageBox.warning(self, "Invalid Input", error_msg)
            return

        # Clear previous results
        self.log_text.clear()
        self.canvas.axes.clear()
        self.canvas.axes.text(0.5, 0.5, 'Optimization in Progress...',
                             ha='center', va='center', fontsize=14, color='blue',
                             transform=self.canvas.axes.transAxes)
        self.canvas.axes.set_xticks([])
        self.canvas.axes.set_yticks([])
        self.canvas.draw()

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
        self.statusBar().showMessage("Optimization running...")
        self.progress_bar.setFormat("Running - 0%")

        # Start thread
        self.worker.start()

    @Slot()
    def _on_stop_clicked(self):
        """Handle Stop button click."""
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.statusBar().showMessage("Stopping optimization...")

    @Slot(int, float)
    def _on_progress_updated(self, generation: int, fitness: float):
        """Update progress bar based on generation."""
        max_gen = self.spin_generations.value()
        progress = int((generation / max_gen) * 100)
        self.progress_bar.setValue(progress)
        self.progress_bar.setFormat(f"Gen {generation}/{max_gen} - Fitness: {fitness:.6f} ({progress}%)")

    @Slot(str)
    def _on_log_message(self, message: str):
        """Append message to log console."""
        self.log_text.append(message)
        # Auto-scroll to bottom
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    @Slot(object)
    def _on_optimization_finished(self, sst):
        """Handle successful optimization completion."""
        self.current_sst = sst
        self._plot_sst(sst)
        self.progress_bar.setValue(100)
        self.progress_bar.setFormat("Complete - 100%")
        self.statusBar().showMessage("Optimization completed successfully!")

        QMessageBox.information(
            self,
            "Success",
            "Optimization complete! SST visualization displayed."
        )

    @Slot(str)
    def _on_error_occurred(self, error_msg: str):
        """Handle optimization errors."""
        QMessageBox.critical(self, "Optimization Error", error_msg)
        self.statusBar().showMessage("Optimization failed.")

    @Slot()
    def _on_worker_finished(self):
        """Cleanup when worker thread finishes."""
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)

    def _plot_sst(self, sst):
        """Plot the SST visualization on the matplotlib canvas."""
        self.canvas.axes.clear()

        num_panels = sst.num_panels
        num_plies = sst.guide_ply_count

        # Create grid for plotting
        grid = np.full((num_plies, num_panels), -1, dtype=int)

        for p in range(num_panels):
            mask = sst.panel_masks[p]
            for i in range(num_plies):
                if mask[i]:
                    grid[i, p] = sst.guide_stack[i]

        # Map to plot values: -1->0 (Drop), 0->1 (PLY_0), 1->2 (PLY_90), etc.
        plot_grid = grid + 1

        # Colormap: White (Drop), Red (0°), Blue (90°), Yellow (+45°), Green (-45°)
        cmap = ListedColormap(['#f0f0f0', '#ff4444', '#4444ff', '#eeee44', '#44cc44'])

        # Plot
        im = self.canvas.axes.imshow(plot_grid, cmap=cmap, aspect='auto', vmin=0, vmax=4,
                                     interpolation='nearest')

        # Grid lines
        self.canvas.axes.set_xticks(np.arange(num_panels))
        self.canvas.axes.set_xticklabels([f'P{i+1}' for i in range(num_panels)])
        self.canvas.axes.set_ylabel('Ply Index (0 = Outer Surface)', fontsize=10)
        self.canvas.axes.set_title('Stacking Sequence Table (SST) - Optimized', fontsize=12, fontweight='bold')

        # Add grid
        self.canvas.axes.set_xticks(np.arange(num_panels) - 0.5, minor=True)
        self.canvas.axes.set_yticks(np.arange(num_plies) - 0.5, minor=True)
        self.canvas.axes.grid(which='minor', color='black', linewidth=0.5)

        # Legend
        from matplotlib.patches import Patch
        legend_elements = [
            Patch(facecolor='#ff4444', label='0°'),
            Patch(facecolor='#4444ff', label='90°'),
            Patch(facecolor='#eeee44', label='+45°'),
            Patch(facecolor='#44cc44', label='-45°'),
            Patch(facecolor='#f0f0f0', edgecolor='black', label='Dropped')
        ]
        self.canvas.axes.legend(handles=legend_elements, loc='upper right',
                               bbox_to_anchor=(1.12, 1), frameon=True)

        self.canvas.fig.tight_layout()
        self.canvas.draw()
