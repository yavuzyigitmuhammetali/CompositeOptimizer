"""
TUSAŞ/Boeing Aerospace Digital Cockpit Styling.
Professional QSS (Qt Style Sheet) theme for the Composite Optimizer GUI.

Design Philosophy: Military-grade precision, structured density, high contrast.
"""

# ============================================================================
# COLOR PALETTE - TUSAŞ Standard
# ============================================================================

# Primary Colors
TUSAS_NAVY = "#263685"          # Primary brand color (TUSAŞ Blue)
TUSAS_NAVY_HOVER = "#3a4ca8"    # Lighter navy for hover states
TUSAS_NAVY_PRESSED = "#1a2560"  # Darker navy for pressed states

TUSAS_RED = "#E22019"           # Accent/Launch color (Turkish Flag Red)
TUSAS_RED_HOVER = "#f03028"     # Lighter red for hover
TUSAS_RED_PRESSED = "#c01810"   # Darker red for pressed

# Background Colors
DEEP_SPACE = "#0A1124"          # Main background (Deep space black)
DARK_GREY = "#2D2926"           # Panel background (Charcoal)
PANEL_BG = "#1a1f2e"            # Group box background
SURFACE_DARK = "#161b26"        # Secondary surface

# Border & Accent Colors
BORDER_LIGHT = "#404558"        # Light borders
BORDER_ACCENT = "#506080"       # Highlighted borders
DIVIDER = "#2a2f3a"             # Dividers and separators

# Text Colors
TEXT_WHITE = "#FFFFFF"          # Primary text
TEXT_OFF_WHITE = "#E0E0E0"      # Secondary text
TEXT_MUTED = "#A0A8B0"          # Muted text
TEXT_DISABLED = "#606468"       # Disabled state

# Status Colors
STATUS_SUCCESS = "#28a745"      # Success/Ready (Green)
STATUS_WARNING = "#ffc107"      # Warning (Amber)
STATUS_ERROR = "#dc3545"        # Error (Red)
STATUS_INFO = "#17a2b8"         # Info (Cyan)

# Data Visualization Colors (for progress bars, charts)
VIS_PRIMARY = "#00d4ff"         # Cyan blue (HUD style)
VIS_SECONDARY = "#ff6b35"       # Orange
VIS_TERTIARY = "#a855f7"        # Purple


# ============================================================================
# TYPOGRAPHY
# ============================================================================

FONT_FAMILY = "'Segoe UI', 'Barlow', 'Roboto', 'Arial', sans-serif"
FONT_SIZE_H1 = "16px"
FONT_SIZE_H2 = "14px"
FONT_SIZE_BODY = "11px"
FONT_SIZE_SMALL = "10px"


# ============================================================================
# MAIN STYLESHEET GENERATOR
# ============================================================================

def get_stylesheet() -> str:
    """
    Returns the complete QSS stylesheet for the aerospace cockpit theme.

    Returns:
        str: Complete Qt Style Sheet (QSS) string
    """
    return f"""
    /* ========================================================================
       GLOBAL APPLICATION STYLES
       ======================================================================== */

    QMainWindow {{
        background-color: {DEEP_SPACE};
        color: {TEXT_WHITE};
        font-family: {FONT_FAMILY};
        font-size: {FONT_SIZE_BODY};
    }}

    QWidget {{
        background-color: transparent;
        color: {TEXT_WHITE};
        font-family: {FONT_FAMILY};
        font-size: {FONT_SIZE_BODY};
    }}


    /* ========================================================================
       LABELS
       ======================================================================== */

    QLabel {{
        color: {TEXT_OFF_WHITE};
        background-color: transparent;
        font-size: {FONT_SIZE_BODY};
    }}

    QLabel[class="title"] {{
        color: {TEXT_WHITE};
        font-size: {FONT_SIZE_H1};
        font-weight: bold;
        letter-spacing: 1px;
    }}

    QLabel[class="section-header"] {{
        color: {TEXT_WHITE};
        font-size: {FONT_SIZE_H2};
        font-weight: bold;
        padding: 5px 0px;
    }}

    QLabel[class="muted"] {{
        color: {TEXT_MUTED};
        font-size: {FONT_SIZE_SMALL};
    }}


    /* ========================================================================
       GROUP BOXES (Control Panels)
       ======================================================================== */

    QGroupBox {{
        background-color: {PANEL_BG};
        border: 2px solid {BORDER_LIGHT};
        border-radius: 4px;
        margin-top: 16px;
        padding-top: 20px;
        font-weight: bold;
        font-size: {FONT_SIZE_H2};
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


    /* ========================================================================
       BUTTONS
       ======================================================================== */

    QPushButton {{
        background-color: {TUSAS_NAVY};
        color: {TEXT_WHITE};
        border: 1px solid {BORDER_ACCENT};
        border-radius: 4px;
        padding: 10px 16px;
        font-weight: bold;
        font-size: {FONT_SIZE_BODY};
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }}

    QPushButton:hover {{
        background-color: {TUSAS_NAVY_HOVER};
        border: 1px solid {VIS_PRIMARY};
    }}

    QPushButton:pressed {{
        background-color: {TUSAS_NAVY_PRESSED};
        border: 1px solid {TEXT_WHITE};
    }}

    QPushButton:disabled {{
        background-color: {SURFACE_DARK};
        color: {TEXT_DISABLED};
        border: 1px solid {DIVIDER};
    }}

    /* Launch Button (Red - High Action) */
    QPushButton[class="launch"] {{
        background-color: {TUSAS_RED};
        color: {TEXT_WHITE};
        border: 2px solid {TUSAS_RED};
        font-size: {FONT_SIZE_H2};
        font-weight: bold;
        min-height: 50px;
    }}

    QPushButton[class="launch"]:hover {{
        background-color: {TUSAS_RED_HOVER};
        border: 2px solid {TEXT_WHITE};
    }}

    QPushButton[class="launch"]:pressed {{
        background-color: {TUSAS_RED_PRESSED};
    }}

    QPushButton[class="launch"]:disabled {{
        background-color: {SURFACE_DARK};
        color: {TEXT_DISABLED};
        border: 2px solid {DIVIDER};
    }}

    /* Stop Button (Warning) */
    QPushButton[class="stop"] {{
        background-color: {STATUS_ERROR};
        color: {TEXT_WHITE};
        border: 1px solid {STATUS_ERROR};
        min-height: 40px;
    }}

    QPushButton[class="stop"]:hover {{
        background-color: #ff4444;
        border: 1px solid {TEXT_WHITE};
    }}


    /* ========================================================================
       INPUT CONTROLS (SpinBox, LineEdit, ComboBox)
       ======================================================================== */

    QSpinBox, QLineEdit {{
        background-color: {SURFACE_DARK};
        color: {TEXT_WHITE};
        border: 1px solid {BORDER_LIGHT};
        border-radius: 3px;
        padding: 6px 8px;
        selection-background-color: {TUSAS_NAVY};
        font-size: {FONT_SIZE_BODY};
    }}

    QSpinBox:focus, QLineEdit:focus {{
        border: 1px solid {VIS_PRIMARY};
        background-color: {PANEL_BG};
    }}

    QSpinBox:disabled, QLineEdit:disabled {{
        background-color: {DIVIDER};
        color: {TEXT_DISABLED};
        border: 1px solid {DIVIDER};
    }}

    QSpinBox::up-button, QSpinBox::down-button {{
        background-color: {TUSAS_NAVY};
        border: none;
        width: 18px;
        border-radius: 2px;
    }}

    QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
        background-color: {TUSAS_NAVY_HOVER};
    }}

    QSpinBox::up-arrow {{
        image: none;
        width: 0px;
        height: 0px;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-bottom: 6px solid {TEXT_WHITE};
    }}

    QSpinBox::down-arrow {{
        image: none;
        width: 0px;
        height: 0px;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 6px solid {TEXT_WHITE};
    }}

    QComboBox {{
        background-color: {SURFACE_DARK};
        color: {TEXT_WHITE};
        border: 1px solid {BORDER_LIGHT};
        border-radius: 3px;
        padding: 6px 8px;
        font-size: {FONT_SIZE_BODY};
        min-width: 80px;
    }}

    QComboBox:hover {{
        border: 1px solid {VIS_PRIMARY};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 20px;
    }}

    QComboBox::down-arrow {{
        image: none;
        width: 0px;
        height: 0px;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 6px solid {TEXT_WHITE};
    }}

    QComboBox QAbstractItemView {{
        background-color: {PANEL_BG};
        color: {TEXT_WHITE};
        border: 1px solid {BORDER_ACCENT};
        selection-background-color: {TUSAS_NAVY};
        selection-color: {TEXT_WHITE};
    }}


    /* ========================================================================
       CHECKBOXES
       ======================================================================== */

    QCheckBox {{
        color: {TEXT_OFF_WHITE};
        spacing: 8px;
        font-size: {FONT_SIZE_BODY};
    }}

    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border: 2px solid {BORDER_LIGHT};
        border-radius: 3px;
        background-color: {SURFACE_DARK};
    }}

    QCheckBox::indicator:hover {{
        border: 2px solid {VIS_PRIMARY};
    }}

    QCheckBox::indicator:checked {{
        background-color: {TUSAS_NAVY};
        border: 2px solid {VIS_PRIMARY};
        image: none;
    }}

    QCheckBox::indicator:checked::after {{
        content: "✓";
    }}

    QCheckBox:disabled {{
        color: {TEXT_DISABLED};
    }}

    QCheckBox::indicator:disabled {{
        background-color: {DIVIDER};
        border: 2px solid {DIVIDER};
    }}


    /* ========================================================================
       PROGRESS BAR (HUD Style)
       ======================================================================== */

    QProgressBar {{
        background-color: {SURFACE_DARK};
        border: 1px solid {BORDER_LIGHT};
        border-radius: 4px;
        text-align: center;
        color: {TEXT_WHITE};
        font-size: {FONT_SIZE_BODY};
        font-weight: bold;
        min-height: 28px;
    }}

    QProgressBar::chunk {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {VIS_PRIMARY},
            stop:1 {TUSAS_NAVY}
        );
        border-radius: 3px;
    }}


    /* ========================================================================
       TEXT EDIT (Console/Log Area)
       ======================================================================== */

    QTextEdit {{
        background-color: {DEEP_SPACE};
        color: {STATUS_SUCCESS};
        border: 2px solid {BORDER_LIGHT};
        border-radius: 4px;
        padding: 8px;
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 10px;
        selection-background-color: {TUSAS_NAVY};
    }}

    QTextEdit:focus {{
        border: 2px solid {BORDER_ACCENT};
    }}


    /* ========================================================================
       SCROLL BARS (Sleek Dark)
       ======================================================================== */

    QScrollBar:vertical {{
        background-color: {SURFACE_DARK};
        width: 12px;
        border: none;
        border-radius: 6px;
    }}

    QScrollBar::handle:vertical {{
        background-color: {BORDER_ACCENT};
        min-height: 30px;
        border-radius: 6px;
    }}

    QScrollBar::handle:vertical:hover {{
        background-color: {VIS_PRIMARY};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background-color: {SURFACE_DARK};
        height: 12px;
        border: none;
        border-radius: 6px;
    }}

    QScrollBar::handle:horizontal {{
        background-color: {BORDER_ACCENT};
        min-width: 30px;
        border-radius: 6px;
    }}

    QScrollBar::handle:horizontal:hover {{
        background-color: {VIS_PRIMARY};
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}


    /* ========================================================================
       SPLITTER
       ======================================================================== */

    QSplitter::handle {{
        background-color: {BORDER_LIGHT};
    }}

    QSplitter::handle:hover {{
        background-color: {VIS_PRIMARY};
    }}

    QSplitter::handle:vertical {{
        height: 3px;
    }}

    QSplitter::handle:horizontal {{
        width: 3px;
    }}


    /* ========================================================================
       FRAMES
       ======================================================================== */

    QFrame[frameShape="4"] {{  /* HLine */
        background-color: {DIVIDER};
        max-height: 2px;
    }}

    QFrame[frameShape="5"] {{  /* VLine */
        background-color: {DIVIDER};
        max-width: 2px;
    }}


    /* ========================================================================
       STATUS BAR
       ======================================================================== */

    QStatusBar {{
        background-color: {SURFACE_DARK};
        color: {TEXT_OFF_WHITE};
        border-top: 1px solid {BORDER_LIGHT};
        font-size: {FONT_SIZE_SMALL};
    }}

    QStatusBar::item {{
        border: none;
    }}


    /* ========================================================================
       TOOLTIPS
       ======================================================================== */

    QToolTip {{
        background-color: {PANEL_BG};
        color: {TEXT_WHITE};
        border: 1px solid {BORDER_ACCENT};
        padding: 6px 8px;
        border-radius: 3px;
        font-size: {FONT_SIZE_SMALL};
    }}


    /* ========================================================================
       MESSAGE BOXES
       ======================================================================== */

    QMessageBox {{
        background-color: {PANEL_BG};
        color: {TEXT_WHITE};
    }}

    QMessageBox QLabel {{
        color: {TEXT_WHITE};
    }}

    QMessageBox QPushButton {{
        min-width: 80px;
        min-height: 30px;
    }}
    """


def get_header_style() -> str:
    """
    Returns the stylesheet for the application header bar.
    Separate from main stylesheet for modular design.

    Returns:
        str: QSS for header widget
    """
    return f"""
    QWidget {{
        background-color: {DARK_GREY};
        border-bottom: 3px solid {TUSAS_RED};
    }}

    QLabel {{
        color: {TEXT_WHITE};
        font-size: 18px;
        font-weight: bold;
        letter-spacing: 2px;
    }}

    QLabel[class="company"] {{
        color: {TUSAS_RED};
        font-size: 20px;
    }}
    """
