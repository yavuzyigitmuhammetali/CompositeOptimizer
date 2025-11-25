"""
Main Window Audit Integration Code
===================================

This file contains the methods to add to ui/main_window.py for integrating
the Certification Audit System.

INSTRUCTIONS:
1. Add the import statement at the top of main_window.py
2. Add the _create_audit_button() call in _create_config_studio()
3. Add the three methods (_create_audit_button, _prepare_data_for_audit, _on_run_audit_clicked)
   to the MainWindow class

"""

# ============================================================================
# STEP 1: ADD THIS IMPORT AT THE TOP OF main_window.py
# ============================================================================
"""
Add this import with the other imports (around line 13):

from ui.audit_window import AuditReportDialog
import audit_engine
"""


# ============================================================================
# STEP 2: MODIFY _create_config_studio() METHOD
# ============================================================================
"""
In the _create_config_studio() method, add the audit button AFTER the
buttons_layout.addWidget(self.btn_stop) line (around line 253).

Add this code:

        # --- CERTIFICATION AUDIT BUTTON ---
        audit_button = self._create_audit_button()
        buttons_layout.addWidget(audit_button)

The section should look like:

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
        audit_button = self._create_audit_button()
        buttons_layout.addWidget(audit_button)

        container_layout.addWidget(buttons_container)
"""


# ============================================================================
# STEP 3: ADD THESE METHODS TO THE MainWindow CLASS
# ============================================================================
"""
Add these three methods to the MainWindow class.
Good location: After the _on_worker_finished() method (around line 1282).
"""

def _create_audit_button(self) -> 'QPushButton':
    """
    Create the Certification Audit button.

    Returns:
        QPushButton configured for audit functionality
    """
    from PySide6.QtWidgets import QPushButton
    from ui.styles import STATUS_INFO, TEXT_WHITE, BORDER_ACCENT

    btn_audit = QPushButton()
    btn_audit.setText("🛡️ RUN CERTIFICATION AUDIT")
    btn_audit.setMinimumHeight(50)
    btn_audit.setStyleSheet(f"""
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
    btn_audit.setToolTip(
        "Run DO-178C certification audit on the current SST.\n"
        "Validates against 15 aerospace industry standard rules."
    )
    btn_audit.clicked.connect(self._on_run_audit_clicked)

    # Store reference for enabling/disabling
    self.btn_audit = btn_audit

    return btn_audit


def _prepare_data_for_audit(self) -> 'np.ndarray':
    """
    Convert the current SST object to the strict numpy array format
    required by the audit_engine.

    The audit engine expects:
    - 2D NumPy array (plies x panels) with int8 dtype
    - Values: 0 (0°), 1 (90°), 2 (+45°), 3 (-45°), -2 (DROP), -1 (FREE/ERROR)

    Returns:
        np.ndarray: Grid in audit engine format

    Raises:
        ValueError: If no SST is available or data is invalid
    """
    import numpy as np
    from PySide6.QtWidgets import QMessageBox

    if self.current_sst is None:
        raise ValueError("No SST available. Please run optimization first.")

    num_plies = self.current_sst.guide_ply_count
    num_panels = self.current_sst.num_panels

    # Initialize grid with -2 (DROP) - this represents empty cells
    grid = np.full((num_plies, num_panels), -2, dtype=np.int8)

    # Fill in the actual ply values where they exist
    for panel_idx in range(num_panels):
        mask = self.current_sst.panel_masks[panel_idx]

        # Validate mask dimensions
        if len(mask) != num_plies:
            raise ValueError(
                f"Panel {panel_idx} mask length ({len(mask)}) doesn't match "
                f"guide_ply_count ({num_plies})"
            )

        for ply_idx in range(num_plies):
            if mask[ply_idx]:  # If ply exists in this panel
                ply_value = self.current_sst.guide_stack[ply_idx]

                # Validate ply value
                if ply_value not in [0, 1, 2, 3]:
                    self.log_text.append(
                        f"WARNING: Invalid ply value {ply_value} at "
                        f"panel {panel_idx}, ply {ply_idx}. Treating as FREE."
                    )
                    grid[ply_idx, panel_idx] = -1  # Mark as FREE/ERROR
                else:
                    grid[ply_idx, panel_idx] = ply_value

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


def _on_run_audit_clicked(self):
    """
    Handle the Certification Audit button click.

    This method:
    1. Validates that an SST exists
    2. Converts the SST to audit engine format
    3. Runs the full audit
    4. Opens the AuditReportDialog with results
    """
    from PySide6.QtWidgets import QMessageBox, QApplication
    from PySide6.QtCore import Qt
    from ui.audit_window import AuditReportDialog
    import audit_engine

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


# ============================================================================
# STEP 4: UPDATE _update_ui_text() METHOD
# ============================================================================
"""
Add this line in the _update_ui_text() method to set the audit button text.
Good location: After the self.btn_stop.setText() line (around line 843).

Add:

        # Audit button
        if hasattr(self, 'btn_audit'):
            self.btn_audit.setText("🛡️ RUN CERTIFICATION AUDIT")

So the section looks like:

        # Buttons
        self.btn_start.setText(tr('BTN_START'))
        self.btn_stop.setText(tr('BTN_STOP'))

        # Audit button
        if hasattr(self, 'btn_audit'):
            self.btn_audit.setText("🛡️ RUN CERTIFICATION AUDIT")
"""


# ============================================================================
# STEP 5: UPDATE _on_optimization_finished() METHOD (OPTIONAL)
# ============================================================================
"""
Optional: Enable the audit button after optimization completes.

In _on_optimization_finished() method (around line 1241), add this line
after the QMessageBox.information() call:

        # Enable audit button now that we have an SST
        if hasattr(self, 'btn_audit'):
            self.btn_audit.setEnabled(True)

So the section looks like:

            QMessageBox.information(
                self,
                tr('SUCCESS_TITLE'),
                tr('SUCCESS_MESSAGE')
            )

            # Enable audit button now that we have an SST
            if hasattr(self, 'btn_audit'):
                self.btn_audit.setEnabled(True)

        except Exception as e:
"""


# ============================================================================
# STEP 6: INITIALIZE AUDIT BUTTON STATE (OPTIONAL)
# ============================================================================
"""
Optional: In __init__() method, initialize the audit button as disabled.
Add this line after self.current_sst = None (around line 76):

        self.current_sst = None
        # Audit button will be created and disabled until SST is available
        self.btn_audit = None  # Will be set when _create_audit_button() is called
"""


# ============================================================================
# SUMMARY OF CHANGES
# ============================================================================
"""
REQUIRED CHANGES TO main_window.py:

1. ADD IMPORTS (at top):
   from ui.audit_window import AuditReportDialog
   import audit_engine

2. MODIFY _create_config_studio() (around line 253):
   Add audit button creation after btn_stop

3. ADD THREE NEW METHODS (after _on_worker_finished()):
   - _create_audit_button()
   - _prepare_data_for_audit()
   - _on_run_audit_clicked()

4. UPDATE _update_ui_text() (around line 843):
   Add audit button text update

OPTIONAL ENHANCEMENTS:

5. UPDATE _on_optimization_finished() (around line 1241):
   Enable audit button after successful optimization

6. UPDATE __init__() (around line 76):
   Initialize btn_audit reference

TESTING:
1. Run the application
2. Configure and run an optimization
3. After optimization completes, click "🛡️ RUN CERTIFICATION AUDIT"
4. Verify the audit report dialog opens with results
5. Test the export functionality
6. Verify all 15 rules are displayed with correct status/scores
"""
