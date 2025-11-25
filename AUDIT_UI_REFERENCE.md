# Audit System UI Reference

## Visual Layout Preview

```
┌────────────────────────────────────────────────────────────────────────┐
│                🛡️ SST CERTIFICATION AUDIT REPORT                       │
│                                                                        │
│                 DO-178C CERTIFICATION AUDIT REPORT                     │
│                                                                        │
│                           ╔════════╗                                   │
│                           ║  72.5  ║  ← Large score (color-coded)     │
│                           ╚════════╝                                   │
│                                                                        │
│                  CERTIFICATION SCORE: ACCEPTABLE                       │
│                            ✅ PASSED                                   │
└────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────┐
│  SUMMARY STATISTICS                                                    │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐             │
│  │    15    │  │    12    │  │    3     │  │    1     │             │
│  │  Total   │  │  Passed  │  │  Failed  │  │ Critical │             │
│  │  Rules   │  │  Rules   │  │  Rules   │  │ Failures │             │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘             │
└────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────┐
│  📋 DETAILED RULE VALIDATION                                           │
├────────┬────────────────────┬──────────┬──────────┬──────────────────┤
│ Status │ Rule Name          │ Score    │ Severity │ Details          │
├────────┼────────────────────┼──────────┼──────────┼──────────────────┤
│ ✅     │ Symmetry           │ 100.0    │ INFO     │ PASSED           │
│        │                    │          │          │                  │
│ ⚠️     │ Balance            │ 80.0     │ WARNING  │ FAILED (2 issues)│
│   └─🟡 │ Panel 2: Imbalance of 2 plies (+45°: 5, -45°: 3)           │
│   └─🟡 │ Panel 3: Imbalance of 3 plies (+45°: 6, -45°: 3)           │
│        │                    │          │          │                  │
│ ❌     │ Contiguity         │ 0.0      │ CRITICAL │ FAILED (5 issues)│
│   └─🔴 │ Panel 1: 5 consecutive 0° plies starting at row 3          │
│   └─🔴 │ Panel 2: 4 consecutive 90° plies starting at row 8         │
│   └─🔴 │ Panel 3: 6 consecutive 0° plies starting at row 2          │
│   └─🔴 │ Panel 4: 4 consecutive +45° plies starting at row 10       │
│   └─🔴 │ Panel 5: 5 consecutive -45° plies starting at row 15       │
│        │                    │          │          │                  │
│ ✅     │ Disorientation     │ 100.0    │ INFO     │ PASSED           │
│        │                    │          │          │                  │
│ ✅     │ 10% Rule           │ 100.0    │ INFO     │ PASSED           │
│        │                    │          │          │                  │
│ ❌     │ Damage Tolerance   │ 0.0      │ CRITICAL │ FAILED (4 issues)│
│   └─🔴 │ Panel 2: Top surface (row 0) is 0° - DAMTOL violation      │
│   └─🔴 │ Panel 2: Bottom surface (row 19) is 0° - DAMTOL violation  │
│   └─🔴 │ Panel 4: Top surface (row 0) is 0° - DAMTOL violation      │
│   └─🔴 │ Panel 4: Bottom surface (row 19) is 0° - DAMTOL violation  │
│        │                    │          │          │                  │
│ ...    │ (9 more rules)     │ ...      │ ...      │ ...              │
└────────┴────────────────────┴──────────┴──────────┴──────────────────┘

┌────────────────────────────────────────────────────────────────────────┐
│  [📄 EXPORT REPORT]                                    [CLOSE]         │
└────────────────────────────────────────────────────────────────────────┘
```

---

## Color Scheme Reference

### Score Colors:
- **🟢 Green (#28a745)**: Score ≥ 90 (EXCELLENT)
- **🟡 Yellow (#ffc107)**: Score 70-89 (ACCEPTABLE)
- **🔴 Red (#dc3545)**: Score < 70 (CRITICAL)

### Severity Colors:
- **🔵 INFO (#17a2b8)**: Informational (passed rules)
- **🟡 WARNING (#ffc107)**: Minor issues, non-critical
- **🔴 CRITICAL (#dc3545)**: Major violations, must fix

### Background Colors:
- **Main Background**: Deep Space (#0A1124)
- **Panel Background**: Panel BG (#1a1f2e)
- **Borders**: Border Light (#404558)
- **Accent**: VIS Primary (#00d4ff)

### Text Colors:
- **Primary Text**: White (#FFFFFF)
- **Secondary Text**: Off-White (#E0E0E0)
- **Muted Text**: Muted Gray (#A0A8B0)

---

## Button in Main Window

The audit button will appear in the Configuration Studio, below the STOP button:

```
┌─────────────────────────────────────┐
│  ⚙️ CONFIGURATION STUDIO            │
├─────────────────────────────────────┤
│                                     │
│  [Global Settings] [Panel Config]   │
│                                     │
│  ... (configuration controls) ...   │
│                                     │
├─────────────────────────────────────┤
│                                     │
│  ┌─────────────────────────────┐   │
│  │   🚀 START OPTIMIZATION     │   │  ← Existing button (Red)
│  └─────────────────────────────┘   │
│                                     │
│  ┌─────────────────────────────┐   │
│  │   ⛔ STOP                   │   │  ← Existing button (Dark Red)
│  └─────────────────────────────┘   │
│                                     │
│  ┌─────────────────────────────┐   │
│  │  🛡️ RUN CERTIFICATION AUDIT │   │  ← NEW BUTTON (Cyan)
│  └─────────────────────────────┘   │
│                                     │
└─────────────────────────────────────┘
```

**Button Styling:**
- **Background**: Cyan (#17a2b8)
- **Height**: 50px (same as START button)
- **Font**: 13px, bold, uppercase
- **Icon**: Shield emoji 🛡️
- **Hover**: Lighter cyan (#20b8d0) with white border
- **Disabled**: Gray (#2a2f3a) when no SST available

---

## Dialog Dimensions

- **Minimum Size**: 900px × 700px
- **Default Size**: 1000px × 800px
- **Resizable**: Yes
- **Modal**: Yes (blocks main window while open)

---

## Interactive Elements

### 1. Tree Widget (Main Content Area)

**Columns:**
1. **Status** (80px): Icon only (✅/⚠️/❌)
2. **Rule Name** (250px): Bold text for rules
3. **Score** (100px): Colored based on value
4. **Severity** (120px): Colored badge
5. **Details** (Auto): Summary or violation count

**Interactions:**
- Click to expand/collapse rule details
- Scroll vertically for many rules
- Hover highlights row

### 2. Export Button

**Functionality:**
- Opens file save dialog
- Default filename: `audit_report.txt`
- Formats as plain text with structure
- Includes all rules and violations
- Success/failure message box

### 3. Close Button

**Functionality:**
- Closes dialog (returns to main window)
- No confirmation needed
- Data is not saved in dialog state

---

## Status Icons Legend

| Icon | Meaning | Used When |
|------|---------|-----------|
| ✅ | Passed | Rule passed completely |
| ⚠️ | Warning | Rule failed but not critical |
| ❌ | Failed | Rule failed critically |
| 🔴 | Critical Detail | Individual critical violation |
| 🟡 | Warning Detail | Individual warning violation |
| 🔵 | Info Detail | Individual info message |

---

## Typography

### Header (Overall Score):
- **Font**: Segoe UI / Barlow / Roboto
- **Size**: 72pt
- **Weight**: Bold
- **Color**: Dynamic (green/yellow/red)

### Rule Names:
- **Font**: Segoe UI / Barlow / Roboto
- **Size**: 11pt
- **Weight**: Bold
- **Color**: Off-White (#E0E0E0)

### Details:
- **Font**: Segoe UI / Barlow / Roboto
- **Size**: 10pt
- **Weight**: Normal
- **Color**: Muted Gray (#A0A8B0)

### Buttons:
- **Font**: Segoe UI / Barlow / Roboto
- **Size**: 13pt
- **Weight**: Bold
- **Case**: UPPERCASE

---

## Animation & Feedback

### Loading State:
- Cursor changes to wait cursor (⏳)
- Status bar shows "Running certification audit..."
- Console logs progress

### Success State:
- Cursor returns to normal
- Dialog opens with results
- Status bar shows summary
- Console logs completion

### Error State:
- Cursor returns to normal
- Error message box appears
- Console logs error details
- Status bar shows error message

---

## Accessibility Features

### High Contrast:
- All text readable against dark background
- Minimum contrast ratio: 4.5:1
- Color-blind friendly (shapes + colors)

### Keyboard Navigation:
- Tab through interactive elements
- Enter to expand/collapse tree items
- Arrow keys to navigate tree
- Escape to close dialog

### Screen Reader Support:
- Tooltips for all buttons
- Descriptive labels for all elements
- Structured heading hierarchy

---

## Responsive Behavior

### Small Window (< 900px width):
- Tree columns auto-adjust
- Horizontal scrollbar appears if needed
- Buttons stack vertically

### Large Window (> 1200px width):
- Tree columns expand proportionally
- More details visible without scrolling
- Better readability

### Height Constraints:
- Minimum 700px ensures all content visible
- Vertical scrollbar appears when needed
- Header and footer always visible

---

## Example Use Cases

### Use Case 1: Perfect SST
```
User runs optimization → Gets symmetric, balanced SST
Clicks audit button → Dialog shows:
  - Score: 95.0 (Green)
  - Status: PASSED
  - All rules: ✅
  - Export for documentation
```

### Use Case 2: Minor Issues
```
User runs optimization → Gets mostly good SST
Clicks audit button → Dialog shows:
  - Score: 75.0 (Yellow)
  - Status: ACCEPTABLE
  - Most rules: ✅
  - Few rules: ⚠️ (expandable details)
  - User reviews warnings
  - Decides to re-run or accept
```

### Use Case 3: Critical Failures
```
User runs optimization → Gets problematic SST
Clicks audit button → Dialog shows:
  - Score: 45.0 (Red)
  - Status: CRITICAL
  - Many rules: ❌
  - Detailed violations shown
  - User must fix issues
  - Re-run optimization with adjustments
```

---

## Integration Visual Flow

```
┌────────────────────┐
│   Main Window      │
│                    │
│  [Configuration]   │
│  [Visualization]   │
│  [Console]         │
│                    │
│  ┌──────────────┐  │
│  │ 🚀 START     │  │  ← User clicks START
│  └──────────────┘  │
│         ↓          │
│  Optimization runs │
│         ↓          │
│  SST Generated     │
│  (stored in        │
│   self.current_sst)│
│         ↓          │
│  ┌──────────────┐  │
│  │ 🛡️ AUDIT     │  │  ← User clicks AUDIT
│  └──────────────┘  │
└─────────┬──────────┘
          │
          ↓
    ┌─────────────────────────┐
    │  Audit Report Dialog    │
    │  ┌───────────────────┐  │
    │  │  Overall Score    │  │
    │  │     72.5          │  │
    │  └───────────────────┘  │
    │                         │
    │  ┌───────────────────┐  │
    │  │  Summary Stats    │  │
    │  └───────────────────┘  │
    │                         │
    │  ┌───────────────────┐  │
    │  │  Detailed Rules   │  │
    │  │  (Tree Widget)    │  │
    │  └───────────────────┘  │
    │                         │
    │  [Export]     [Close]   │
    └─────────────────────────┘
              │
              ↓
         User reviews
         results and
         closes dialog
              │
              ↓
    ┌─────────────────┐
    │  Back to Main   │
    │  Window         │
    └─────────────────┘
```

---

**End of UI Reference**
