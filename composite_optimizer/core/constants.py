from enum import IntEnum
from typing import Dict, List


# =============================================================================
# CONSTANTS AND ENUMERATIONS
# =============================================================================


class Angle(IntEnum):
    """
    Ply angle encoding for the CP-SAT model.
    Internal representation uses integers for efficient constraint modeling.
    """
    DROP = -1   # Ply is dropped (does not exist in this panel)
    DEG_0 = 0   # 0 degrees - Primary load-carrying fibers
    DEG_45 = 1  # +45 degrees - Positive shear
    DEG_M45 = 2 # -45 degrees - Negative shear
    DEG_90 = 3  # 90 degrees - Transverse fibers


# Human-readable angle display mapping
ANGLE_DISPLAY: Dict[int, str] = {
    -1: 'DROP',
    0: '0',
    1: '+45',
    2: '-45',
    3: '90'
}

# Actual angle values in degrees for disorientation calculations
ANGLE_VALUES: Dict[int, int] = {
    0: 0,
    1: 45,
    2: -45,
    3: 90
}

# Valid angle codes (excluding DROP)
VALID_ANGLES: List[int] = [Angle.DEG_0, Angle.DEG_45, Angle.DEG_M45, Angle.DEG_90]

# All angle codes (including DROP)
ALL_ANGLES: List[int] = [Angle.DROP, Angle.DEG_0, Angle.DEG_45, Angle.DEG_M45, Angle.DEG_90]
