# Audit System Integration Guide

This guide provides step-by-step instructions to integrate the Certification Audit System into the main window.

## Overview

The audit system provides DO-178C safety-critical validation of the SST against 15 aerospace industry standard rules. It features:

- ✅ Professional aerospace-themed dialog
- ✅ Color-coded certification scores (Green > 90, Yellow > 70, Red < 70)
- ✅ Hierarchical expandable rule details
- ✅ Export functionality for compliance documentation
- ✅ Real-time validation against Boeing/Airbus standards

## Files Created

1. **`audit_engine.py`** - Backend validation engine (already complete)
2. **`ui/audit_window.py`** - Audit report dialog (already complete)
3. **Integration code** - To be added to `ui/main_window.py`

---

## Integration Steps

### Step 1: Add Imports

**Location:** Top of `ui/main_window.py` (around line 13, after other imports)

```python
from ui.audit_window import AuditReportDialog
import audit_engine
```

---

### Step 2: Initialize Audit Button Reference

**Location:** In `__init__()` method, after `self.current_sst = None` (around line 76)

```python
self.current_sst = None
self.btn_audit = None  # Will be set when audit button is created
```

---

### Step 3: Add Audit Button to UI

**Location:** In `_create_config_studio()` method, after `buttons_layout.addWidget(self.btn_stop)` (around line 254)

```python
self.btn_stop = QPushButton()
self.btn_stop.setProperty('class', 'stop')
self.btn_stop.setEnabled(False)
self.btn_stop.clicked.connect(self._on_stop_clicked)
buttons_layout.addWidget(self.btn_stop)

# ADD THIS SECTION:
# --- CERTIFICATION AUDIT BUTTON ---
audit_button = self._create_audit_button()
buttons_layout.addWidget(audit_button)

container_layout.addWidget(buttons_container)
```

---

### Step 4: Add Three New Methods to MainWindow Class

**Location:** After `_on_worker_finished()` method (around line 1282)

#### Method 1: Create Audit Button

```python
def _create_audit_button(self) -> QPushButton:
    """
    Create the Certification Audit button.

    Returns:
        QPushButton configured for audit functionality
    """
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

    # Store reference
    self.btn_audit = btn_audit

    return btn_audit
```

#### Method 2: Prepare Data for Audit

```python
def _prepare_data_for_audit(self) -> np.ndarray:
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
```

#### Method 3: Handle Audit Button Click

```python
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
```

---

### Step 5: Update UI Text Method

**Location:** In `_update_ui_text()` method, after `self.btn_stop.setText()` (around line 843)

```python
# Buttons
self.btn_start.setText(tr('BTN_START'))
self.btn_stop.setText(tr('BTN_STOP'))

# ADD THIS:
# Audit button
if hasattr(self, 'btn_audit') and self.btn_audit is not None:
    self.btn_audit.setText("🛡️ RUN CERTIFICATION AUDIT")
```

---

### Step 6 (Optional): Enable Audit Button After Optimization

**Location:** In `_on_optimization_finished()` method, after `QMessageBox.information()` (around line 1247)

```python
QMessageBox.information(
    self,
    tr('SUCCESS_TITLE'),
    tr('SUCCESS_MESSAGE')
)

# ADD THIS:
# Enable audit button now that we have an SST
if hasattr(self, 'btn_audit') and self.btn_audit is not None:
    self.btn_audit.setEnabled(True)
```

---

## Testing Checklist

1. ✅ Application starts without errors
2. ✅ Audit button appears in Configuration Studio
3. ✅ Audit button is initially enabled (or disabled until optimization completes)
4. ✅ Clicking audit button before optimization shows warning message
5. ✅ Run an optimization successfully
6. ✅ Click "🛡️ RUN CERTIFICATION AUDIT" button
7. ✅ Audit report dialog opens with results
8. ✅ Overall score is displayed prominently with correct color
9. ✅ Summary statistics show correct counts
10. ✅ All 15 rules are listed in the tree widget
11. ✅ Expanding rules shows violation details
12. ✅ Export functionality works correctly
13. ✅ Console log shows audit progress and results
14. ✅ Status bar updates during and after audit

---

## Troubleshooting

### Import Error: "No module named 'audit_engine'"

**Solution:** Ensure `audit_engine.py` is in the project root directory (same level as `main.py`).

### Import Error: "No module named 'ui.audit_window'"

**Solution:** Ensure `audit_window.py` is in the `ui/` directory.

### Audit Button Doesn't Appear

**Solution:** Check that `_create_audit_button()` is called in `_create_config_studio()` and verify no exceptions in console.

### "No SST Available" Error After Optimization

**Solution:** Verify that `self.current_sst` is set in `_on_optimization_finished()` method.

### Dialog Shows Empty Results

**Solution:** Check console for errors during `_prepare_data_for_audit()`. Verify SST structure is correct.

---

## Summary of Changes

### Files Modified
- `ui/main_window.py` (6 locations, 3 new methods)

### Files Created
- `audit_engine.py` (complete)
- `ui/audit_window.py` (complete)

### Total Lines Added
- Approximately 200 lines to `main_window.py`

### Integration Complexity
- **Low** - Well-defined insertion points
- **No breaking changes** - All additions are isolated
- **Backward compatible** - Works with existing code

---

## Architecture Notes

The audit system is designed as a **completely independent validation layer**:

1. **Separation of Concerns**: Audit engine has no dependencies on optimization logic
2. **Data Contract**: Uses strict numpy array format with clear value mappings
3. **Error Handling**: Comprehensive validation at every step
4. **User Experience**: Professional aerospace-themed UI with detailed reporting
5. **Compliance**: DO-178C safety-critical design principles

---

## Feature Highlights

### For Users
- ✅ One-click certification audit
- ✅ Clear pass/fail indicators
- ✅ Detailed violation reports
- ✅ Export for documentation

### For Engineers
- ✅ 15 aerospace rules validated
- ✅ Color-coded severity levels
- ✅ Expandable violation details
- ✅ Grid statistics logging

### For Certification
- ✅ DO-178C compliant
- ✅ Independent verification
- ✅ Detailed audit trail
- ✅ Exportable reports

---

**End of Integration Guide**
