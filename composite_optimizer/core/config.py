from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from .constants import ANGLE_DISPLAY


# =============================================================================
# PENALTY WEIGHTS - Tunable Parameters
# =============================================================================


class PenaltyWeights:
    """
    Penalty weights for soft constraints.
    Higher values = higher priority to avoid violation.
    
    Boeing/Airbus Standards Reference:
    - DROP_STRATEGY weights are VERY HIGH to override all other preferences
    - Engineering rules are MEDIUM priority
    - Optimization preferences are LOW priority
    
    v3.1 FIX: Strategy weights boosted to 100,000+ to ensure they dominate.
    
    v3.2 FIX: CRITICAL REBALANCING - "Lazy Solver" Bug Fix
    ========================================================
    The solver was exploiting low TEN_PERCENT_SHORTFALL to avoid 0° plies entirely
    in MINIMIZE_0_DROPS mode. Logic: "If I have no 0° plies, I never pay the 
    drop penalty!" This created illegal laminates with 0% of 0° fibers.
    
    FIX: TEN_PERCENT_SHORTFALL must be HIGHER than STRATEGY_PROTECT_0DEG
    RATIONALE: "It is better to risk dropping a 0° ply than to create an
               illegal laminate with no 0° plies at all."
    
    v4.1 PHYSICS-AWARE MATERIAL COSTS (Lamination Parameter Preservation)
    =====================================================================
    Based on Deep Research into Aerospace Composite Physics:
    
    PRIORITY HIERARCHY:
    1. PROTECT 0°: Dropping 0° reduces Buckling Load (D11) most drastically. HIGH Penalty.
    2. SACRIFICE 90°: Dropping 90° has least impact on primary load. LOW Penalty.
    3. ±45° PAIR DROPS: +45 and -45 should drop in pairs to maintain Balance (A16/D16 ≈ 0).
       → BALANCE weight boosted to force natural pair dropping.
    
    POSITION WEIGHTING:
    - Drops biased towards CENTER (Mid-plane) to preserve Bending Stiffness (D*) of outer plies.
    """
    # Engineering rules (MEDIUM priority)
    DISORIENTATION = 1000       # High cost for bad angle transitions
    CONTIGUITY = 500            # Cost for 4+ consecutive same angles
    
    # v5.0 FIX: SYMMETRY weight boosted to 500,000 (VERY HIGH)
    # This ensures the solver works AROUND symmetry rather than breaking it.
    # Critical for DISTRIBUTED strategy to maintain symmetric pair drops.
    SYMMETRY = 500000           # Cost for symmetry violations (VERY HIGH)
    
    # v4.2 FIX: BALANCE weight boosted from 50000 to 1,000,000 (ASTRONOMICAL)
    # This makes balance effectively a HARD constraint.
    # If +45 drops without -45, the imbalance penalty is so high the solver MUST avoid it.
    # Physics: Maintains A16/D16 ≈ 0 (prevents coupling/warpage)
    BALANCE_IMBALANCE = 1000000   # Cost per +45/-45 imbalance (ASTRONOMICAL)
    
    # v3.2 FIX: TEN_PERCENT_SHORTFALL boosted from 50 to 500000
    # This ensures the 10% rule is NEVER violated to game the drop strategy.
    # For a 40-ply panel: min_count = 4, so zero 0° plies = 4 * 500000 = 2,000,000 penalty
    # This exceeds any savings from avoiding 0° drop penalties.
    TEN_PERCENT_SHORTFALL = 500000  # Cost per ply below 10% minimum (WAS: 50)
    
    # Drop location preferences (Boeing/Airbus standard)
    DROP_SURFACE_PENALTY = 300  # Cost for drops near surfaces (Index 0 or N)
    DROP_STAGGER_PENALTY = 50   # REDUCED: Cost for consecutive clumped drops (was 150)
    
    # Drop Strategy weights (VERY HIGH priority - MUST dominate all others)
    # v3.1 FIX: Boosted from 500/800/2000 to 100000+ to force strategy compliance
    STRATEGY_INTERNAL_SYM = 100000   # Penalty per unit distance from mid-plane
    
    # v4.0: DISTRIBUTED strategy weights (1-in-4 Rule / Master-Ply Blending)
    STRATEGY_DISTRIBUTED_SPACING = 500000   # High penalty for violating 1-in-4 rule
    STRATEGY_DISTRIBUTED_SURFACE = 2000000  # VERY HIGH: Penalty for dropping surface plies (must dominate)
    # Gradient term to push distributed drops away from the outer 15-20% toward the core
    STRATEGY_DISTRIBUTED_SURFACE_GRADIENT = 60000
    
    # Surface protection (HARD constraint level penalty for INTERNAL mode)
    SURFACE_PROTECTION = 500000      # Extreme penalty for surface drops in INTERNAL mode
    # Stronger center attraction for INTERNAL strategy (quadratic bias)
    STRATEGY_INTERNAL_CENTER = 200000
    
    # =========================================================================
    # v4.1: PHYSICS-AWARE MATERIAL COSTS (Lamination Parameter Preservation)
    # =========================================================================
    # These weights implement the priority hierarchy from aerospace physics:
    #
    # D11 (Longitudinal Bending) ∝ Σ(Q11 * z³)  → 0° plies at surface are CRITICAL
    # D22 (Transverse Bending)   ∝ Σ(Q22 * z³)  → 90° plies contribute less to primary load
    # D16/D26 (Coupling)         → ±45° must be balanced to prevent warpage
    #
    # MATERIAL COST when dropping a ply:
    MATERIAL_COST_0DEG = 500000     # HIGH: Protect 0° (D11/Buckling critical)
    MATERIAL_COST_45DEG = 50000     # MEDIUM: ±45° important for shear, but balance handles pairing
    MATERIAL_COST_M45DEG = 50000    # MEDIUM: Same as +45 (balance constraint handles symmetry)
    MATERIAL_COST_90DEG = 10000     # LOW: Sacrifice 90° first (least impact on primary load)
    
    # POSITION COST: Prefer center drops to preserve outer ply bending stiffness
    POSITION_CENTER_BIAS = 120000    # Cost multiplier for drops away from center


# =============================================================================
# DATA STRUCTURES
# =============================================================================


@dataclass
class RuleConfig:
    """
    Configures a design rule.
    
    enabled   → Whether the rule participates in the model.
    is_hard   → Hard constraint (must be satisfied) vs. soft (penalty only).
    weight    → Penalty weight when soft. Ignored if disabled or hard.
    """
    enabled: bool = True
    is_hard: bool = False
    weight: int = 0  # Ignored if is_hard=True or enabled=False


@dataclass
class LockConstraint:
    """Represents a user-defined locked cell constraint."""
    panel: int
    ply_index: int
    angle: int
    
    def __str__(self) -> str:
        return f"Lock[Panel {self.panel}, Ply {self.ply_index}] = {ANGLE_DISPLAY.get(self.angle, '?')}"


@dataclass
class TargetConstraint:
    """Represents a user-defined angle count target for a panel."""
    panel: int
    angle: int
    count: int
    is_exact: bool = True  # True for exact count, False for minimum
    
    def __str__(self) -> str:
        op = "==" if self.is_exact else ">="
        return f"Target[Panel {self.panel}, {ANGLE_DISPLAY.get(self.angle, '?')}] {op} {self.count}"


@dataclass
class SolverConfig:
    """Configuration parameters for the CP-SAT solver and constraints."""
    
    # HARD rule flags (physical constraints - cannot be violated)
    covering: bool = True           # No surface drops
    continuity: bool = True         # No re-birth (global ply continuity + identity)
    blending: bool = True           # Same ply angle across panels (shared ply model)
    
    # Dynamic rule configuration (engineering guidelines)
    symmetry: RuleConfig = field(default_factory=lambda: RuleConfig(
        enabled=True, is_hard=False, weight=PenaltyWeights.SYMMETRY
    ))
    
    balance: RuleConfig = field(default_factory=lambda: RuleConfig(
        enabled=True, is_hard=False, weight=PenaltyWeights.BALANCE_IMBALANCE
    ))
    
    ten_percent_rule: RuleConfig = field(default_factory=lambda: RuleConfig(
        enabled=True, is_hard=False, weight=PenaltyWeights.TEN_PERCENT_SHORTFALL
    ))
    
    contiguity: RuleConfig = field(default_factory=lambda: RuleConfig(
        enabled=True, is_hard=False, weight=PenaltyWeights.CONTIGUITY
    ))
    contiguity_max: int = 3         # Maximum consecutive identical angles before penalty
    
    disorientation: RuleConfig = field(default_factory=lambda: RuleConfig(
        enabled=True, is_hard=False, weight=PenaltyWeights.DISORIENTATION
    ))
    disorientation_max: int = 45    # Maximum angle change between adjacent plies
    
    damtol: RuleConfig = field(default_factory=lambda: RuleConfig(
        enabled=True, is_hard=True, weight=PenaltyWeights.SURFACE_PROTECTION
    ))
    
    staggering: RuleConfig = field(default_factory=lambda: RuleConfig(
        enabled=True, is_hard=False, weight=PenaltyWeights.DROP_STAGGER_PENALTY
    ))
    
    # Center-biased drop penalty (Boeing/Airbus standard)
    center_drop_enabled: bool = True
    center_drop_weight: int = PenaltyWeights.DROP_SURFACE_PENALTY
    center_drop_surface_zone: int = 2  # Number of plies from each surface to penalize

    # Strategy-specific toggles
    preserve_zero_drops: bool = True    # DISTRIBUTED: keep 0° counts identical across panels
    
    # Solver parameters
    time_limit_seconds: float = 60.0
    num_workers: int = 8
    log_search_progress: bool = False


@dataclass
class SolutionReport:
    """Encapsulates the complete solution report."""
    status: str
    fitness_score: int
    solve_time: float
    violations: List[str]
    penalty_breakdown: Dict[str, int]
    angle_stats: Dict[int, Dict[str, int]]
    solution_matrix: Optional[np.ndarray]


# OptimizerConfig is an alias for SolverConfig to align with package naming.
OptimizerConfig = SolverConfig
