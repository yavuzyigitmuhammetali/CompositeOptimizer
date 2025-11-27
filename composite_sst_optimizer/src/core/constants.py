"""
Core constants and enumerations for the SST Optimizer.

This module defines all fixed values used throughout the application.
NO MAGIC NUMBERS should exist outside this file.
"""
from __future__ import annotations

from enum import IntEnum, Enum, auto
from typing import Final, Tuple

# =============================================================================
# PLY ANGLES
# =============================================================================


class Angle(IntEnum):
    """
    Valid ply orientations in degrees.
    
    These are the only angles allowed in aerospace composite laminates
    per CMH-17 and MIL-HDBK-17F standards.
    """

    DEG_0 = 0
    DEG_45 = 45
    DEG_NEG45 = -45
    DEG_90 = 90

    @classmethod
    def all_angles(cls) -> Tuple[Angle, ...]:
        """Return all valid angles as a tuple."""
        return (cls.DEG_0, cls.DEG_45, cls.DEG_NEG45, cls.DEG_90)

    @classmethod
    def off_axis_angles(cls) -> Tuple[Angle, ...]:
        """Return angles that require balance (+45/-45)."""
        return (cls.DEG_45, cls.DEG_NEG45)

    def get_complement(self) -> Angle | None:
        """Get the complementary angle for balance (e.g., +45 -> -45)."""
        if self == Angle.DEG_45:
            return Angle.DEG_NEG45
        elif self == Angle.DEG_NEG45:
            return Angle.DEG_45
        return None  # 0° and 90° don't need complements


# =============================================================================
# CELL STATES (for Advanced Mode matrix)
# =============================================================================


class CellState(Enum):
    """
    State of a cell in the Advanced Mode matrix.
    """

    FREE = auto()  # Algorithm decides
    LOCKED = auto()  # User-specified angle
    DROP = auto()  # Ply is dropped at this panel


# =============================================================================
# RULE PRIORITIES
# =============================================================================


class RulePriority(IntEnum):
    """
    Rule priority levels - strictly ordered, NEVER change the order.
    
    Lower number = Higher priority = More important
    
    Level 0: Physical impossibilities (validation errors, not optimization)
    Level 1: User-locked values (highest optimization priority)
    Level 2-3: Hard constraints (must satisfy)
    Level 4-6: Soft constraints (optimization targets)
    """

    PHYSICAL_IMPOSSIBLE = 0  # [90, drop, 90] - cannot exist
    USER_LOCKED = 1  # User's locked positions and counts
    HARD_CRITICAL = 2  # Symmetry, Balance
    HARD_STRUCTURAL = 3  # Continuity, Covering
    SOFT_HIGH = 4  # Contiguity, Disorientation
    SOFT_MEDIUM = 5  # DamTol, 10% Rule
    SOFT_LOW = 6  # Staggering, Grouping


# =============================================================================
# DEFAULT VALUES
# =============================================================================


class Defaults:
    """Default values for optimization parameters."""

    # GA Parameters
    POPULATION_SIZE: Final[int] = 150
    MUTATION_RATE: Final[float] = 0.15
    CROSSOVER_RATE: Final[float] = 0.7
    ELITE_PERCENTAGE: Final[float] = 0.1
    TOURNAMENT_SIZE: Final[int] = 3

    # Adaptive Strategy
    STAGNATION_THRESHOLD: Final[int] = 100  # Generations before strategy change

    # Rule Parameters
    MAX_CONTIGUITY: Final[int] = 4
    MAX_DISORIENTATION: Final[int] = 45  # degrees
    MIN_PERCENTAGE_PER_ANGLE: Final[float] = 0.10  # 10% rule
    MAX_SIMULTANEOUS_DROPS: Final[int] = 2
    MAX_DELTA_N: Final[int] = 8
    INTERNAL_CONTINUITY_INTERVAL: Final[int] = 3

    # Cache
    MAX_CACHE_SIZE: Final[int] = 100_000


# =============================================================================
# PENALTY WEIGHTS
# =============================================================================


class PenaltyWeights:
    """
    Penalty weights for constraint violations.
    
    Hard constraints have infinite penalty (or very large number).
    Soft constraints have graduated penalties.
    """

    # Hard constraints - effectively infinite
    SYMMETRY: Final[float] = 1e9
    BALANCE: Final[float] = 1e9
    CONTINUITY: Final[float] = 1e9

    # Soft constraints - graduated
    COVERING: Final[float] = 1000.0
    CONTIGUITY: Final[float] = 100.0
    DISORIENTATION: Final[float] = 100.0
    DAMAGE_TOLERANCE: Final[float] = 50.0
    TEN_PERCENT: Final[float] = 50.0
    MAX_STOPPING: Final[float] = 30.0
    DELTA_N: Final[float] = 30.0
    INTERNAL_CONTINUITY: Final[float] = 20.0
    STAGGERING: Final[float] = 10.0
    GROUPING: Final[float] = 10.0
    LEAF_IN: Final[float] = 5.0


# =============================================================================
# DISPLAY COLORS (for UI - RGB tuples)
# =============================================================================


class Colors:
    """Color scheme for angle visualization."""

    ANGLE_0: Final[Tuple[int, int, int]] = (220, 60, 60)  # Red
    ANGLE_90: Final[Tuple[int, int, int]] = (60, 60, 220)  # Blue
    ANGLE_45: Final[Tuple[int, int, int]] = (60, 180, 60)  # Green
    ANGLE_NEG45: Final[Tuple[int, int, int]] = (220, 180, 60)  # Yellow/Gold
    FREE: Final[Tuple[int, int, int]] = (255, 255, 255)  # White
    DROP: Final[Tuple[int, int, int]] = (180, 180, 180)  # Gray

    @classmethod
    def get_angle_color(cls, angle: Angle) -> Tuple[int, int, int]:
        """Get color for a specific angle."""
        color_map = {
            Angle.DEG_0: cls.ANGLE_0,
            Angle.DEG_90: cls.ANGLE_90,
            Angle.DEG_45: cls.ANGLE_45,
            Angle.DEG_NEG45: cls.ANGLE_NEG45,
        }
        return color_map.get(angle, cls.FREE)
