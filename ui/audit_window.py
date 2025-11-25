"""
Audit Report Dialog - Aerospace Certification Quality Assurance Interface
==========================================================================

DO-178C Safety-Critical Visualization for Boeing Certification

This module provides a professional, high-contrast dialog for displaying
the results of the independent audit engine validation.

Design Philosophy:
- Dark aerospace theme with high contrast
- Color-coded status indicators (Green/Yellow/Red)
- Hierarchical expandable details using QTreeWidget
- Professional Boeing/Airbus certification styling
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTreeWidget, QTreeWidgetItem, QWidget, QFrame, QSizePolicy,
    QHeaderView, QMessageBox, QFileDialog
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon, QColor

from ui.styles import (
    DEEP_SPACE, PANEL_BG, BORDER_LIGHT, BORDER_ACCENT,
    TEXT_WHITE, TEXT_OFF_WHITE, TEXT_MUTED,
    STATUS_SUCCESS, STATUS_WARNING, STATUS_ERROR, STATUS_INFO,
    VIS_PRIMARY, TUSAS_NAVY, FONT_FAMILY
)


class AuditReportDialog(QDialog):
    """
    Professional Audit Report Dialog for SST Validation Results.

    Displays comprehensive certification audit results with:
    - Overall certification score (0-100)
    - Summary statistics (passed/failed rules)
    - Hierarchical rule details with expandable violations
    - Export functionality for compliance documentation
    """

    def __init__(self, audit_results: dict, parent=None):
        """
        Initialize the audit report dialog.

        Args:
            audit_results: Dictionary from audit_engine.run_full_audit()
                          Contains 'results', 'summary', and 'passed' keys
            parent: Parent widget (QMainWindow)
        """
        super().__init__(parent)
        self.audit_results = audit_results
        self.results = audit_results['results']
        self.summary = audit_results['summary']

        self._init_ui()

    def _init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle("🛡️ SST Certification Audit Report")
        self.setMinimumSize(900, 700)
        self.resize(1000, 800)

        # Apply aerospace styling
        self.setStyleSheet(self._get_dialog_stylesheet())

        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        # Header Section
        header_widget = self._create_header()
        main_layout.addWidget(header_widget)

        # Summary Section
        summary_widget = self._create_summary()
        main_layout.addWidget(summary_widget)

        # Divider
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setStyleSheet(f"background-color: {BORDER_ACCENT};")
        divider.setFixedHeight(2)
        main_layout.addWidget(divider)

        # Details Section (Tree Widget)
        details_label = QLabel("📋 DETAILED RULE VALIDATION")
        details_label.setStyleSheet(f"""
            color: {TEXT_WHITE};
            font-size: 14px;
            font-weight: bold;
            padding: 8px 0px;
        """)
        main_layout.addWidget(details_label)

        self.tree_widget = self._create_details_tree()
        main_layout.addWidget(self.tree_widget)

        # Footer Buttons
        footer_widget = self._create_footer()
        main_layout.addWidget(footer_widget)

    def _create_header(self) -> QWidget:
        """Create the header with overall certification score."""
        header = QWidget()
        header.setStyleSheet(f"""
            QWidget {{
                background-color: {PANEL_BG};
                border: 2px solid {BORDER_ACCENT};
                border-radius: 8px;
                padding: 16px;
            }}
        """)

        layout = QVBoxLayout(header)
        layout.setSpacing(8)

        # Title
        title = QLabel("DO-178C CERTIFICATION AUDIT REPORT")
        title.setAlignment(Qt.AlignCenter)
        title_font = QFont(FONT_FAMILY)
        title_font.setPointSize(18)
        title_font.setBold(True)
        title_font.setLetterSpacing(QFont.AbsoluteSpacing, 2)
        title.setFont(title_font)
        title.setStyleSheet(f"color: {VIS_PRIMARY};")
        layout.addWidget(title)

        # Overall Score
        overall_score = self.summary['average_score']
        score_color = self._get_score_color(overall_score)
        score_status = self._get_score_status(overall_score)

        score_label = QLabel(f"{overall_score:.1f}")
        score_label.setAlignment(Qt.AlignCenter)
        score_font = QFont(FONT_FAMILY)
        score_font.setPointSize(72)
        score_font.setBold(True)
        score_label.setFont(score_font)
        score_label.setStyleSheet(f"color: {score_color};")
        layout.addWidget(score_label)

        # Status Text
        status_label = QLabel(f"CERTIFICATION SCORE: {score_status}")
        status_label.setAlignment(Qt.AlignCenter)
        status_font = QFont(FONT_FAMILY)
        status_font.setPointSize(14)
        status_font.setBold(True)
        status_label.setFont(status_font)
        status_label.setStyleSheet(f"color: {score_color};")
        layout.addWidget(status_label)

        # Overall Pass/Fail
        overall_status = "✅ PASSED" if self.summary['overall_pass'] else "❌ FAILED"
        overall_color = STATUS_SUCCESS if self.summary['overall_pass'] else STATUS_ERROR
        overall_label = QLabel(overall_status)
        overall_label.setAlignment(Qt.AlignCenter)
        overall_font = QFont(FONT_FAMILY)
        overall_font.setPointSize(16)
        overall_font.setBold(True)
        overall_label.setFont(overall_font)
        overall_label.setStyleSheet(f"color: {overall_color};")
        layout.addWidget(overall_label)

        return header

    def _create_summary(self) -> QWidget:
        """Create the summary statistics section."""
        summary = QWidget()
        summary.setStyleSheet(f"""
            QWidget {{
                background-color: {PANEL_BG};
                border: 1px solid {BORDER_LIGHT};
                border-radius: 6px;
                padding: 12px;
            }}
        """)

        layout = QHBoxLayout(summary)
        layout.setSpacing(20)

        # Summary statistics
        stats = [
            ("Total Rules", self.summary['total_rules'], TEXT_OFF_WHITE),
            ("Passed", self.summary['passed_rules'], STATUS_SUCCESS),
            ("Failed", self.summary['failed_rules'], STATUS_ERROR),
            ("Critical Failures", self.summary['critical_failures'], STATUS_ERROR)
        ]

        for label_text, value, color in stats:
            stat_widget = self._create_stat_widget(label_text, value, color)
            layout.addWidget(stat_widget)

        return summary

    def _create_stat_widget(self, label: str, value: int, color: str) -> QWidget:
        """Create a single statistic display widget."""
        widget = QWidget()
        widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QVBoxLayout(widget)
        layout.setSpacing(4)
        layout.setContentsMargins(0, 0, 0, 0)

        # Value (large number)
        value_label = QLabel(str(value))
        value_label.setAlignment(Qt.AlignCenter)
        value_font = QFont(FONT_FAMILY)
        value_font.setPointSize(32)
        value_font.setBold(True)
        value_label.setFont(value_font)
        value_label.setStyleSheet(f"color: {color};")
        layout.addWidget(value_label)

        # Label
        text_label = QLabel(label)
        text_label.setAlignment(Qt.AlignCenter)
        text_font = QFont(FONT_FAMILY)
        text_font.setPointSize(10)
        text_label.setFont(text_font)
        text_label.setStyleSheet(f"color: {TEXT_MUTED};")
        layout.addWidget(text_label)

        return widget

    def _create_details_tree(self) -> QTreeWidget:
        """Create the hierarchical tree widget for rule details."""
        tree = QTreeWidget()
        tree.setHeaderLabels(["Status", "Rule Name", "Score", "Severity", "Details"])
        tree.setColumnWidth(0, 80)  # Status icon
        tree.setColumnWidth(1, 250)  # Rule name
        tree.setColumnWidth(2, 100)  # Score
        tree.setColumnWidth(3, 120)  # Severity

        # Styling
        tree.setStyleSheet(f"""
            QTreeWidget {{
                background-color: {DEEP_SPACE};
                color: {TEXT_OFF_WHITE};
                border: 2px solid {BORDER_LIGHT};
                border-radius: 6px;
                padding: 4px;
                font-size: 11px;
            }}

            QTreeWidget::item {{
                padding: 8px 4px;
                border-bottom: 1px solid {BORDER_LIGHT};
            }}

            QTreeWidget::item:hover {{
                background-color: {TUSAS_NAVY};
            }}

            QTreeWidget::item:selected {{
                background-color: {BORDER_ACCENT};
            }}

            QHeaderView::section {{
                background-color: {PANEL_BG};
                color: {VIS_PRIMARY};
                font-weight: bold;
                font-size: 12px;
                padding: 8px;
                border: 1px solid {BORDER_ACCENT};
            }}
        """)

        # Populate tree with rule results
        self._populate_tree(tree)

        # Expand all by default
        tree.expandAll()

        # Resize columns to content
        for i in range(tree.columnCount()):
            tree.resizeColumnToContents(i)

        return tree

    def _populate_tree(self, tree: QTreeWidget):
        """Populate the tree widget with rule results."""
        for rule_key, result in self.results.items():
            # Create top-level item for the rule
            rule_item = QTreeWidgetItem()

            # Status Icon
            status_icon = "✅" if result.passed else ("⚠️" if result.severity == "WARNING" else "❌")
            rule_item.setText(0, status_icon)

            # Rule Name
            rule_item.setText(1, result.rule_name)

            # Score with color
            score_text = f"{result.score:.1f}/100"
            rule_item.setText(2, score_text)
            score_color = self._get_score_color(result.score)
            rule_item.setForeground(2, QColor(score_color))

            # Severity with color
            rule_item.setText(3, result.severity)
            severity_color = self._get_severity_color(result.severity)
            rule_item.setForeground(3, QColor(severity_color))

            # Summary in details column
            summary_text = "PASSED" if result.passed else f"FAILED ({len(result.details)} issues)"
            rule_item.setText(4, summary_text)

            # Make top-level items bold
            font = rule_item.font(1)
            font.setBold(True)
            for col in range(5):
                rule_item.setFont(col, font)

            tree.addTopLevelItem(rule_item)

            # Add detail children if there are issues
            if result.details:
                for detail in result.details[:100]:  # Limit to first 100 details
                    detail_item = QTreeWidgetItem(rule_item)
                    detail_item.setText(1, detail)
                    detail_item.setForeground(1, QColor(TEXT_MUTED))

                    # Determine icon based on severity
                    if result.severity == "CRITICAL":
                        detail_item.setText(0, "🔴")
                    elif result.severity == "WARNING":
                        detail_item.setText(0, "🟡")
                    else:
                        detail_item.setText(0, "🔵")

                # If more than 100 details, add a note
                if len(result.details) > 100:
                    more_item = QTreeWidgetItem(rule_item)
                    more_item.setText(1, f"... and {len(result.details) - 100} more issues")
                    more_item.setForeground(1, QColor(TEXT_MUTED))

    def _create_footer(self) -> QWidget:
        """Create the footer with action buttons."""
        footer = QWidget()
        layout = QHBoxLayout(footer)
        layout.setSpacing(12)

        # Export Report Button
        btn_export = QPushButton("📄 EXPORT REPORT")
        btn_export.setMinimumHeight(45)
        btn_export.setStyleSheet(f"""
            QPushButton {{
                background-color: {TUSAS_NAVY};
                color: {TEXT_WHITE};
                border: 2px solid {BORDER_ACCENT};
                border-radius: 6px;
                font-size: 13px;
                font-weight: bold;
                padding: 12px 24px;
            }}
            QPushButton:hover {{
                background-color: {VIS_PRIMARY};
                border: 2px solid {TEXT_WHITE};
            }}
        """)
        btn_export.clicked.connect(self._export_report)
        layout.addWidget(btn_export)

        layout.addStretch()

        # Close Button
        btn_close = QPushButton("CLOSE")
        btn_close.setMinimumHeight(45)
        btn_close.setMinimumWidth(150)
        btn_close.setStyleSheet(f"""
            QPushButton {{
                background-color: {BORDER_ACCENT};
                color: {TEXT_WHITE};
                border: 2px solid {BORDER_LIGHT};
                border-radius: 6px;
                font-size: 13px;
                font-weight: bold;
                padding: 12px 24px;
            }}
            QPushButton:hover {{
                background-color: {TEXT_WHITE};
                color: {DEEP_SPACE};
                border: 2px solid {TEXT_WHITE};
            }}
        """)
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)

        return footer

    # ========================================================================
    # HELPER METHODS
    # ========================================================================

    def _get_score_color(self, score: float) -> str:
        """Get color code based on score value."""
        if score >= 90:
            return STATUS_SUCCESS
        elif score >= 70:
            return STATUS_WARNING
        else:
            return STATUS_ERROR

    def _get_score_status(self, score: float) -> str:
        """Get status text based on score value."""
        if score >= 90:
            return "EXCELLENT"
        elif score >= 80:
            return "GOOD"
        elif score >= 70:
            return "ACCEPTABLE"
        elif score >= 50:
            return "MARGINAL"
        else:
            return "CRITICAL"

    def _get_severity_color(self, severity: str) -> str:
        """Get color code based on severity level."""
        if severity == "CRITICAL":
            return STATUS_ERROR
        elif severity == "WARNING":
            return STATUS_WARNING
        else:
            return STATUS_INFO

    def _get_dialog_stylesheet(self) -> str:
        """Get the dialog-specific stylesheet."""
        return f"""
            QDialog {{
                background-color: {DEEP_SPACE};
                color: {TEXT_WHITE};
                font-family: {FONT_FAMILY};
            }}

            QLabel {{
                color: {TEXT_OFF_WHITE};
            }}
        """

    def _export_report(self):
        """Export the audit report to a text file."""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Audit Report",
            "audit_report.txt",
            "Text Files (*.txt);;All Files (*)"
        )

        if not file_path:
            return

        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("=" * 80 + "\n")
                f.write("SST CERTIFICATION AUDIT REPORT\n")
                f.write("DO-178C Safety-Critical Validation\n")
                f.write("=" * 80 + "\n\n")

                # Summary
                f.write("SUMMARY\n")
                f.write("-" * 80 + "\n")
                f.write(f"Overall Score:        {self.summary['average_score']:.2f}/100\n")
                f.write(f"Total Rules:          {self.summary['total_rules']}\n")
                f.write(f"Passed Rules:         {self.summary['passed_rules']}\n")
                f.write(f"Failed Rules:         {self.summary['failed_rules']}\n")
                f.write(f"Critical Failures:    {self.summary['critical_failures']}\n")
                f.write(f"Overall Status:       {'PASSED' if self.summary['overall_pass'] else 'FAILED'}\n")
                f.write("\n")

                # Detailed Results
                f.write("DETAILED RESULTS\n")
                f.write("-" * 80 + "\n\n")

                for rule_key, result in self.results.items():
                    status_symbol = "✓" if result.passed else "✗"
                    f.write(f"{status_symbol} {result.rule_name}\n")
                    f.write(f"   Score: {result.score:.2f}/100 | Severity: {result.severity}\n")

                    if result.details:
                        f.write(f"   Issues Found: {len(result.details)}\n")
                        for detail in result.details[:50]:  # Limit to first 50
                            f.write(f"   - {detail}\n")
                        if len(result.details) > 50:
                            f.write(f"   ... and {len(result.details) - 50} more issues\n")
                    else:
                        f.write("   No issues found.\n")

                    f.write("\n")

                f.write("=" * 80 + "\n")
                f.write("End of Report\n")

            QMessageBox.information(
                self,
                "Export Successful",
                f"Audit report exported successfully to:\n{file_path}"
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "Export Failed",
                f"Failed to export report:\n{str(e)}"
            )
