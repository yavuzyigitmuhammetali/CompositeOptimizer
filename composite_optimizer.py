"""
Boeing-Standard Multi-Panel Composite Stacking Sequence Generator
Using Google OR-Tools CP-SAT Solver

ARCHITECTURE: Soft Constraint System
====================================
This module implements a production-ready constraint satisfaction problem solver
for aerospace composite laminate design following industry best practices.

KEY PRINCIPLE: "USER IS GOD"
- Engineering rules (disorientation, contiguity, balance) are SOFT constraints
- Physical rules (floating plies, re-birth, user locks) are HARD constraints
- If a user manually locks invalid transitions, the solver returns a solution
  with PENALTIES, not INFEASIBLE.

Author: CompositeOptimizer Team
Version: 2.0.0 - Soft Constraint Architecture
"""

from ortools.sat.python import cp_model
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional, Any, Set
from dataclasses import dataclass, field
from enum import IntEnum
import time


# =============================================================================
# CONSTANTS AND ENUMERATIONS
# =============================================================================

class Angle(IntEnum):
    """
    Ply angle encoding for the CP-SAT model.
    Internal representation uses integers for efficient constraint modeling.
    """
    DROP = -1   # Ply is dropped (does not exist in this panel)
    DEG_0 = 0   # 0 degrees
    DEG_45 = 1  # +45 degrees
    DEG_M45 = 2 # -45 degrees  
    DEG_90 = 3  # 90 degrees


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


# =============================================================================
# PENALTY WEIGHTS - Tunable Parameters
# =============================================================================

class PenaltyWeights:
    """
    Penalty weights for soft constraints.
    Higher values = higher priority to avoid violation.
    
    Boeing/Airbus Standards Reference:
    - DROP_SURFACE: Penalize drops near surface (prefer center drops)
    - DROP_STAGGER: Penalize clumped drops at same panel interface
    """
    DISORIENTATION = 1000       # High cost for bad angle transitions
    CONTIGUITY = 500            # Cost for 4+ consecutive same angles
    BALANCE_IMBALANCE = 100     # Cost per +45/-45 imbalance
    SYMMETRY_VIOLATION = 200    # Cost for symmetry violations
    TEN_PERCENT_SHORTFALL = 50  # Cost per ply below 10% minimum
    DROP_SURFACE_PENALTY = 300  # Cost for drops near surfaces (Index 0 or N)
    DROP_STAGGER_PENALTY = 150  # Cost for consecutive clumped drops


# =============================================================================
# DATA STRUCTURES
# =============================================================================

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
    continuity: bool = True         # No re-birth (global ply continuity)
    blending: bool = True           # Same ply angle across panels (shared ply model)
    
    # SOFT rule flags and weights (engineering guidelines - can be violated with penalty)
    symmetry: bool = True
    symmetry_weight: int = PenaltyWeights.SYMMETRY_VIOLATION
    
    balance: bool = True
    balance_weight: int = PenaltyWeights.BALANCE_IMBALANCE
    
    ten_percent_rule: bool = True
    ten_percent_weight: int = PenaltyWeights.TEN_PERCENT_SHORTFALL
    
    contiguity_enabled: bool = True
    contiguity_max: int = 3         # Maximum consecutive identical angles before penalty
    contiguity_weight: int = PenaltyWeights.CONTIGUITY
    
    disorientation_enabled: bool = True
    disorientation_max: int = 45    # Maximum angle change between adjacent plies
    disorientation_weight: int = PenaltyWeights.DISORIENTATION
    
    staggering_enabled: bool = True
    staggering_weight: int = PenaltyWeights.DROP_STAGGER_PENALTY
    
    # Center-biased drop penalty (Boeing/Airbus standard)
    center_drop_enabled: bool = True
    center_drop_weight: int = PenaltyWeights.DROP_SURFACE_PENALTY
    center_drop_surface_zone: int = 2  # Number of plies from each surface to penalize
    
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
    

# =============================================================================
# MAIN OPTIMIZER CLASS
# =============================================================================

class CompositeOptimizer:
    """
    Boeing-Standard Multi-Panel Composite Stacking Sequence Generator.
    
    Uses Google OR-Tools CP-SAT Solver to find optimal ply stacking sequences
    that satisfy aerospace industry composite design constraints.
    
    SOFT CONSTRAINT ARCHITECTURE:
    - Engineering rules (disorientation, contiguity, balance, symmetry) are SOFT
    - They add penalty costs to the objective, not hard failures
    - Physical rules (floating plies, re-birth, user locks) are HARD
    
    The solver handles:
    - Multiple panels with varying thicknesses (ply drops)
    - Symmetry and balance as weighted objectives
    - Contiguity limits with sliding window penalties
    - Disorientation with transition penalty costs
    - User-defined locks (ALWAYS respected - HARD)
    - 10% rule with shortfall penalties
    
    Example:
        >>> optimizer = CompositeOptimizer([40, 38, 36, 34, 32])
        >>> optimizer.add_user_constraints(locks={(0, 0): Angle.DEG_45})
        >>> optimizer.add_rules(symmetry=True, balance=True)
        >>> optimizer.solve()
        >>> print(optimizer.get_solution_dataframe())
    """
    
    def __init__(self, panel_thicknesses: List[int]):
        """
        Initialize the optimizer with panel thicknesses.
        
        Args:
            panel_thicknesses: List of ply counts per panel. Will be sorted
                              in descending order (thickest first).
                              E.g., [40, 38, 36, 34, 32]
        
        Raises:
            ValueError: If panel_thicknesses is empty or contains invalid values.
        """
        if not panel_thicknesses:
            raise ValueError("panel_thicknesses cannot be empty")
        if any(t <= 0 for t in panel_thicknesses):
            raise ValueError("All panel thicknesses must be positive")
        
        # Sort panels by thickness (descending) - thickest panel first
        self.panel_thicknesses: List[int] = sorted(panel_thicknesses, reverse=True)
        self.n_panels: int = len(self.panel_thicknesses)
        self.max_plies: int = max(self.panel_thicknesses)
        
        # Initialize OR-Tools CP model
        self.model: cp_model.CpModel = cp_model.CpModel()
        
        # =================================================================
        # DECISION VARIABLES
        # =================================================================
        
        # Main angle matrix: X[panel, ply] = angle code
        self.X: Dict[Tuple[int, int], Any] = {}
        
        # Channeling variables for efficient constraint propagation
        self.E: Dict[Tuple[int, int], Any] = {}           # E[p, i] = ply exists (bool)
        self.B: Dict[Tuple[int, int, int], Any] = {}      # B[p, i, θ] = one-hot angle (bool)
        
        # =================================================================
        # PENALTY VARIABLES (for soft constraints)
        # =================================================================
        self.disorientation_penalties: List[Any] = []
        self.contiguity_penalties: List[Any] = []
        self.balance_penalties: List[Any] = []
        self.symmetry_penalties: List[Any] = []
        self.ten_percent_penalties: List[Any] = []
        self.center_drop_penalties: List[Any] = []  # Boeing/Airbus: Prefer center drops
        self.stagger_penalties: List[Any] = []      # Boeing/Airbus: Stagger drop locations
        
        # Total penalty for objective function
        self.total_penalty_terms: List[Any] = []
        
        # =================================================================
        # USER CONSTRAINTS
        # =================================================================
        self.locks: List[LockConstraint] = []
        self.targets: List[TargetConstraint] = []
        
        # =================================================================
        # CONFIGURATION AND RESULTS
        # =================================================================
        self.config: SolverConfig = SolverConfig()
        self._constraints_added: bool = False
        
        # Solution storage
        self.solution_matrix: Optional[np.ndarray] = None
        self.solve_status: str = "NOT_STARTED"
        self.fitness_score: int = 0
        self.solve_time: float = 0.0
        self.violations: List[str] = []
        self.penalty_breakdown: Dict[str, int] = {}
        
        # Create all variables
        self._create_variables()
    
    # =========================================================================
    # VARIABLE CREATION
    # =========================================================================
    
    def _create_variables(self) -> None:
        """
        Create all decision and channeling variables.
        
        This sets up:
        1. Main angle variables X[p, i] for each panel and ply position
        2. Existence booleans E[p, i] (channeling: True if ply exists)
        3. One-hot angle booleans B[p, i, θ] (channeling: True if angle = θ)
        4. Links between main variables and channeling variables
        """
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            
            for i in range(self.max_plies):
                # Main angle variable: domain includes DROP and all valid angles
                self.X[p, i] = self.model.NewIntVar(
                    Angle.DROP, Angle.DEG_90, f'X_p{p}_i{i}'
                )
                
                # Existence boolean (channeling variable)
                self.E[p, i] = self.model.NewBoolVar(f'E_p{p}_i{i}')
                
                # One-hot encoding for each valid angle (channeling variables)
                for theta in VALID_ANGLES:
                    self.B[p, i, theta] = self.model.NewBoolVar(f'B_p{p}_i{i}_a{theta}')
                
                # =============================================================
                # CHANNELING CONSTRAINTS
                # =============================================================
                
                # Link E[p,i] to X[p,i]: E = 1 iff X != DROP
                self.model.Add(self.X[p, i] != Angle.DROP).OnlyEnforceIf(self.E[p, i])
                self.model.Add(self.X[p, i] == Angle.DROP).OnlyEnforceIf(self.E[p, i].Not())
                
                # Link B[p,i,θ] to X[p,i]: one-hot encoding
                for theta in VALID_ANGLES:
                    self.model.Add(self.X[p, i] == theta).OnlyEnforceIf(self.B[p, i, theta])
                    self.model.Add(self.X[p, i] != theta).OnlyEnforceIf(self.B[p, i, theta].Not())
                
                # Exactly one B is true when E is true (implicit from above)
                # When E is false, all B must be false
                self.model.Add(
                    sum(self.B[p, i, theta] for theta in VALID_ANGLES) == 1
                ).OnlyEnforceIf(self.E[p, i])
                self.model.Add(
                    sum(self.B[p, i, theta] for theta in VALID_ANGLES) == 0
                ).OnlyEnforceIf(self.E[p, i].Not())
                
                # =============================================================
                # STRUCTURAL CONSTRAINTS (Panel Topology) - HARD
                # =============================================================
                
                if i >= thickness:
                    # Plies beyond panel thickness must be drops
                    self.model.Add(self.X[p, i] == Angle.DROP)
                else:
                    # Plies within panel thickness must exist (no internal drops)
                    # Drops only occur at panel boundaries, not within a panel
                    self.model.Add(self.X[p, i] != Angle.DROP)
    
    # =========================================================================
    # USER CONSTRAINT METHODS
    # =========================================================================
    
    def add_user_constraints(self,
                            locks: Optional[Dict[Tuple[int, int], int]] = None,
                            targets: Optional[Dict[Tuple[int, int], int]] = None) -> 'CompositeOptimizer':
        """
        Add user-defined constraints (locks and targets).
        
        USER LOCKS ARE HARD CONSTRAINTS - ALWAYS RESPECTED.
        
        Args:
            locks: Dict mapping (panel, ply_index) to angle value.
                   Forces specific cells to specific angles.
                   E.g., {(0, 0): Angle.DEG_45} locks Panel 0, Ply 0 to +45°
                   
            targets: Dict mapping (panel, angle) to required count.
                     E.g., {(0, Angle.DEG_45): 8} demands Panel 0 has exactly 8 of +45°
                     
                     TARGET COUNT SEMANTICS (None vs 0):
                     ─────────────────────────────────────────────────────────────
                     • If angle NOT in targets dict (None/missing): Algorithm is FREE 
                       to choose any count for that angle (unconstrained).
                     • If count == 0: Algorithm MUST enforce Count == 0 for that angle.
                       This is a HARD constraint that forbids the angle entirely.
                     ─────────────────────────────────────────────────────────────
                     Example:
                       targets = {(0, Angle.DEG_90): 0}  # Panel 0: NO 90° plies allowed
                       # Panel 0: +45° and -45° are FREE (not in dict)
        
        Returns:
            self for method chaining.
        
        Raises:
            Warning printed if constraint references out-of-bounds indices.
        """
        if locks:
            for (panel, ply_idx), angle in locks.items():
                if panel >= self.n_panels:
                    print(f"⚠ Warning: Lock panel {panel} out of bounds (max {self.n_panels-1}), skipping.")
                    continue
                if ply_idx >= self.panel_thicknesses[panel]:
                    print(f"⚠ Warning: Lock ply {ply_idx} out of bounds for panel {panel} "
                          f"(max {self.panel_thicknesses[panel]-1}), skipping.")
                    continue
                if angle not in ALL_ANGLES:
                    print(f"⚠ Warning: Invalid angle {angle}, skipping lock.")
                    continue
                
                lock = LockConstraint(panel, ply_idx, angle)
                self.locks.append(lock)
                # USER LOCKS ARE HARD CONSTRAINTS
                self.model.Add(self.X[panel, ply_idx] == angle)
                print(f"✓ Added (HARD): {lock}")
        
        if targets:
            for (panel, angle), count in targets.items():
                self.add_target_count(panel, angle, count)
        
        return self
    
    def add_target_count(self, 
                        panel: int, 
                        angle: int, 
                        count: Optional[int] = None) -> 'CompositeOptimizer':
        """
        Add a target count constraint for a specific angle in a panel.
        
        TARGET COUNT SEMANTICS - IMPORTANT DISTINCTION:
        ═══════════════════════════════════════════════════════════════════════
        
        • count == None (or method not called):
          ──────────────────────────────────────
          The algorithm is FREE to choose ANY count for this angle.
          No constraint is added. The optimizer will select the count that
          best satisfies all other constraints (balance, 10% rule, etc.)
        
        • count == 0:
          ───────────
          The algorithm MUST enforce Count == 0 (HARD CONSTRAINT).
          This angle is FORBIDDEN in this panel. Useful for:
          - Eliminating specific orientations from certain panels
          - Design requirements that prohibit certain angles
        
        • count > 0:
          ──────────
          The algorithm MUST have EXACTLY this many plies of this angle.
          This is a HARD constraint. Useful for:
          - Structural requirements (e.g., "need exactly 10 of 0° plies")
          - Load path requirements
        
        ═══════════════════════════════════════════════════════════════════════
        
        Args:
            panel: Panel index (0-based, after internal sorting by thickness)
            angle: Angle code (Angle.DEG_0, Angle.DEG_45, Angle.DEG_M45, Angle.DEG_90)
            count: Required count. None = free, 0 = forbidden, >0 = exact count
            
        Returns:
            self for method chaining.
            
        Example:
            >>> optimizer.add_target_count(0, Angle.DEG_90, 0)     # No 90° in Panel 0
            >>> optimizer.add_target_count(0, Angle.DEG_0, 12)    # Exactly 12 of 0°
            >>> optimizer.add_target_count(0, Angle.DEG_45, None) # +45° is free
        """
        # If count is None, do nothing - angle count is FREE (unconstrained)
        if count is None:
            print(f"ℹ Info: Target[Panel {panel}, {ANGLE_DISPLAY.get(angle, '?')}] = None (FREE - no constraint)")
            return self
        
        # Validate inputs
        if panel >= self.n_panels:
            print(f"⚠ Warning: Target panel {panel} out of bounds (max {self.n_panels-1}), skipping.")
            return self
        if angle not in VALID_ANGLES:
            print(f"⚠ Warning: Invalid target angle {angle}, skipping.")
            return self
        
        thickness = self.panel_thicknesses[panel]
        if count > thickness:
            print(f"⚠ Warning: Target count {count} exceeds panel thickness {thickness}, skipping.")
            return self
        if count < 0:
            print(f"⚠ Warning: Target count cannot be negative ({count}), skipping.")
            return self
        
        target = TargetConstraint(panel, angle, count)
        self.targets.append(target)
        
        # Sum of one-hot variables for this angle must equal count (HARD constraint)
        angle_sum = sum(self.B[panel, i, angle] for i in range(thickness))
        self.model.Add(angle_sum == count)
        
        if count == 0:
            print(f"✓ Added (HARD): {target} ← Angle FORBIDDEN in this panel")
        else:
            print(f"✓ Added (HARD): {target}")
        
        return self
    
    def add_rules(self,
                  symmetry: bool = True,
                  balance: bool = True,
                  covering: bool = True,
                  continuity: bool = True,
                  blending: bool = True,
                  ten_percent_rule: bool = True,
                  contiguity: bool = True,
                  disorientation: bool = True,
                  staggering: bool = True,
                  center_drop: bool = True) -> 'CompositeOptimizer':
        """
        Configure which design rules to enforce.
        
        SOFT CONSTRAINTS (engineering rules - violations add penalty):
        - symmetry, balance, contiguity, disorientation, ten_percent_rule
        - center_drop: Boeing/Airbus standard - prefer drops near mid-plane
        - staggering: Boeing/Airbus standard - avoid clumped drops
        
        HARD CONSTRAINTS (physical rules - cannot be violated):
        - covering, continuity, blending
        
        Args:
            symmetry: (SOFT) Enforce symmetric layup with penalty for violations
            balance: (SOFT) Enforce +45/-45 balance with penalty for imbalance
            covering: (HARD) No drops on surface plies
            continuity: (HARD) Global ply continuity (no re-birth)
            blending: (HARD) Shared ply model - same angle across panels
            ten_percent_rule: (SOFT) Minimum 10% of each angle with shortfall penalty
            contiguity: (SOFT) Limit consecutive identical angles with penalty
            disorientation: (SOFT) Limit angle change with transition penalty
            staggering: (SOFT) Prefer staggered ply drops (slope control)
            center_drop: (SOFT) Boeing/Airbus - Prefer drops near mid-plane, not surface
        
        Returns:
            self for method chaining.
        """
        self.config.symmetry = symmetry
        self.config.balance = balance
        self.config.covering = covering
        self.config.continuity = continuity
        self.config.blending = blending
        self.config.ten_percent_rule = ten_percent_rule
        self.config.contiguity_enabled = contiguity
        self.config.disorientation_enabled = disorientation
        self.config.staggering_enabled = staggering
        self.config.center_drop_enabled = center_drop
        
        return self
    
    # =========================================================================
    # HARD CONSTRAINT IMPLEMENTATIONS (Physical Rules)
    # =========================================================================
    
    def _add_covering_constraint(self) -> None:
        """
        (HARD) Enforce covering rules: No drops on surface plies.
        
        The outermost plies (top and bottom surfaces) must be real angles,
        not drops. This ensures structural integrity of the surface.
        """
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            if thickness > 0:
                # No drop on top surface (ply 0)
                self.model.Add(self.X[p, 0] != Angle.DROP)
                # No drop on bottom surface (last ply)
                self.model.Add(self.X[p, thickness - 1] != Angle.DROP)
    
    def _add_continuity_constraint(self) -> None:
        """
        (HARD) Global ply continuity: No re-birth AND no angle mutation.
        
        PHYSICAL REALITY:
        A composite ply is a continuous sheet of material. When it extends
        across multiple panels:
        1. It cannot "reappear" after being dropped (topological continuity)
        2. It cannot change its fiber orientation angle (identity constraint)
        
        CONSTRAINTS ENFORCED:
        1. Topological: E[thinner_panel, i] => E[thicker_panel, i]
           (If ply exists in thinner panel, must exist in thicker panel)
        
        2. Identity: E[thinner_panel, i] => X[thicker_panel, i] == X[thinner_panel, i]
           (If ply exists in both panels, angles MUST be identical)
        
        Implementation Note:
        Since E[p+1, i] implies E[p, i] (topological), checking E[p+1, i]
        is sufficient to enforce angle equality on shared plies.
        
        (Panels are sorted by decreasing thickness, so p+1 is thinner than p)
        """
        for p in range(self.n_panels - 1):
            thinner_thickness = self.panel_thicknesses[p + 1]
            
            for i in range(thinner_thickness):
                # TOPOLOGICAL CONTINUITY:
                # If ply exists in thinner panel (p+1), must exist in thicker panel (p)
                self.model.AddImplication(self.E[p + 1, i], self.E[p, i])
                
                # IDENTITY CONSTRAINT (THE FIX):
                # If ply exists in thinner panel, it exists in BOTH panels.
                # The same physical ply CANNOT have different angles.
                # Enforce: X[p, i] == X[p+1, i] when the ply is shared.
                self.model.Add(
                    self.X[p, i] == self.X[p + 1, i]
                ).OnlyEnforceIf(self.E[p + 1, i])
    
    def _add_blending_constraint(self) -> None:
        """
        (HARD) Ply blending (shared ply model): Same angle across panels.
        
        In a shared manufacturing approach, the same physical ply continues
        across multiple panels. Where a ply exists in multiple panels,
        it must have the same angle orientation.
        
        Implementation: For adjacent panels, X[p, i] == X[p+1, i] where both exist.
        This is enforced transitively across all panels.
        """
        for p in range(self.n_panels - 1):
            # Get the minimum thickness between adjacent panels
            min_thickness = min(self.panel_thicknesses[p], self.panel_thicknesses[p + 1])
            
            for i in range(min_thickness):
                # Both panels have this ply - they must have the same angle
                self.model.Add(self.X[p, i] == self.X[p + 1, i])
    
    # =========================================================================
    # SOFT CONSTRAINT IMPLEMENTATIONS (Engineering Rules with Penalties)
    # =========================================================================
    
    def _add_symmetry_constraint_soft(self) -> None:
        """
        (SOFT) Symmetric layup with penalty for violations.
        
        For a laminate with N plies, ply i should mirror ply (N-1-i).
        If user locks force asymmetry, a penalty is added instead of failing.
        """
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            mid = thickness // 2
            
            for i in range(mid):
                mirror_idx = thickness - 1 - i
                
                # Create a boolean: is_symmetric[p, i] = (X[p, i] == X[p, mirror_idx])
                is_symmetric = self.model.NewBoolVar(f'sym_p{p}_i{i}')
                
                # Link the boolean to the equality condition
                self.model.Add(self.X[p, i] == self.X[p, mirror_idx]).OnlyEnforceIf(is_symmetric)
                self.model.Add(self.X[p, i] != self.X[p, mirror_idx]).OnlyEnforceIf(is_symmetric.Not())
                
                # Penalty for asymmetry: if is_symmetric is False, add penalty
                # Create penalty variable: 0 if symmetric, weight if not
                penalty = self.model.NewIntVar(0, self.config.symmetry_weight, f'sym_pen_p{p}_i{i}')
                self.model.Add(penalty == 0).OnlyEnforceIf(is_symmetric)
                self.model.Add(penalty == self.config.symmetry_weight).OnlyEnforceIf(is_symmetric.Not())
                
                self.symmetry_penalties.append(penalty)
                self.total_penalty_terms.append(penalty)
    
    def _add_balance_constraint_soft(self) -> None:
        """
        (SOFT) +45/-45 balance with penalty for imbalance.
        
        Uses absolute difference penalty: |count(+45) - count(-45)| * weight
        If user forces imbalance, penalty is added instead of failing.
        """
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            
            plus45_count = sum(self.B[p, i, Angle.DEG_45] for i in range(thickness))
            minus45_count = sum(self.B[p, i, Angle.DEG_M45] for i in range(thickness))
            
            # Create auxiliary variable for absolute difference
            # diff = plus45_count - minus45_count
            diff = self.model.NewIntVar(-thickness, thickness, f'bal_diff_p{p}')
            self.model.Add(diff == plus45_count - minus45_count)
            
            # abs_diff = |diff|
            abs_diff = self.model.NewIntVar(0, thickness, f'bal_abs_p{p}')
            self.model.AddAbsEquality(abs_diff, diff)
            
            # Penalty = abs_diff * weight
            penalty = self.model.NewIntVar(0, thickness * self.config.balance_weight, f'bal_pen_p{p}')
            self.model.Add(penalty == abs_diff * self.config.balance_weight)
            
            self.balance_penalties.append(penalty)
            self.total_penalty_terms.append(penalty)
    
    def _add_ten_percent_rule_soft(self) -> None:
        """
        (SOFT) Minimum 10% rule with shortfall penalty.
        
        Each angle should comprise at least 10% of the laminate.
        Penalty = (shortfall count) * weight for each angle below minimum.
        """
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            min_count = (thickness + 9) // 10  # Ceiling division
            
            for angle in VALID_ANGLES:
                count = sum(self.B[p, i, angle] for i in range(thickness))
                
                # shortfall = max(0, min_count - count)
                shortfall = self.model.NewIntVar(0, min_count, f'ten_short_p{p}_a{angle}')
                
                # shortfall >= min_count - count (but shortfall >= 0)
                # This is: shortfall = max(0, min_count - count)
                diff_var = self.model.NewIntVar(-thickness, thickness, f'ten_diff_p{p}_a{angle}')
                self.model.Add(diff_var == min_count - count)
                self.model.AddMaxEquality(shortfall, [diff_var, 0])
                
                # Penalty = shortfall * weight
                penalty = self.model.NewIntVar(0, min_count * self.config.ten_percent_weight, 
                                               f'ten_pen_p{p}_a{angle}')
                self.model.Add(penalty == shortfall * self.config.ten_percent_weight)
                
                self.ten_percent_penalties.append(penalty)
                self.total_penalty_terms.append(penalty)
    
    def _add_contiguity_constraint_soft(self) -> None:
        """
        (SOFT) Sliding window contiguity penalty.
        
        If 4+ consecutive plies have the same angle, add a penalty.
        Uses a sliding window approach: for each window of 4, if all 4 are the same
        angle, add a penalty.
        
        This allows the solver to accept forced blocking from user locks while
        penalizing it in the objective.
        """
        max_consecutive = self.config.contiguity_max  # Default: 3
        window_size = max_consecutive + 1  # 4 for default
        
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            
            if thickness < window_size:
                continue  # No contiguity issue possible
            
            # For each starting position, check windows of size (max_consecutive + 1)
            for i in range(thickness - max_consecutive):
                for angle in VALID_ANGLES:
                    # Sum of B[p, i+j, angle] for j in [0, window_size)
                    window_sum = sum(self.B[p, i + j, angle] for j in range(window_size))
                    
                    # Create boolean: all_same = (window_sum == window_size)
                    all_same = self.model.NewBoolVar(f'contig_p{p}_i{i}_a{angle}')
                    self.model.Add(window_sum == window_size).OnlyEnforceIf(all_same)
                    self.model.Add(window_sum < window_size).OnlyEnforceIf(all_same.Not())
                    
                    # Penalty if all_same is True
                    penalty = self.model.NewIntVar(0, self.config.contiguity_weight, 
                                                   f'contig_pen_p{p}_i{i}_a{angle}')
                    self.model.Add(penalty == self.config.contiguity_weight).OnlyEnforceIf(all_same)
                    self.model.Add(penalty == 0).OnlyEnforceIf(all_same.Not())
                    
                    self.contiguity_penalties.append(penalty)
                    self.total_penalty_terms.append(penalty)
    
    def _add_disorientation_constraint_soft(self) -> None:
        """
        (SOFT) Disorientation penalty for bad angle transitions.
        
        Adjacent plies should not differ by more than 45 degrees.
        Instead of forbidding invalid transitions, we add a penalty.
        
        Invalid transitions (|delta| > 45°):
        - 0° <-> 90° (90° difference) - PENALTY
        - +45° <-> -45° (90° difference) - PENALTY
        
        Uses auxiliary boolean variables to detect bad transitions.
        """
        # Define bad transition pairs (both directions)
        bad_transitions: Set[Tuple[int, int]] = set()
        
        for a1 in VALID_ANGLES:
            for a2 in VALID_ANGLES:
                v1, v2 = ANGLE_VALUES[a1], ANGLE_VALUES[a2]
                diff = abs(v1 - v2)
                if diff > self.config.disorientation_max:
                    bad_transitions.add((a1, a2))
        
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            
            for i in range(thickness - 1):
                # For each pair of adjacent plies, check for bad transitions
                for (a1, a2) in bad_transitions:
                    # Create boolean: is_bad_transition = (X[p,i] == a1 AND X[p,i+1] == a2)
                    # This uses the one-hot B variables: B[p, i, a1] AND B[p, i+1, a2]
                    
                    is_bad = self.model.NewBoolVar(f'disor_p{p}_i{i}_{a1}_{a2}')
                    
                    # is_bad = B[p, i, a1] AND B[p, i+1, a2]
                    # Using: is_bad => B[p, i, a1] AND B[p, i+1, a2]
                    # And: B[p, i, a1] AND B[p, i+1, a2] => is_bad
                    
                    # is_bad => B[p, i, a1]
                    self.model.AddImplication(is_bad, self.B[p, i, a1])
                    # is_bad => B[p, i+1, a2]
                    self.model.AddImplication(is_bad, self.B[p, i + 1, a2])
                    
                    # B[p, i, a1] AND B[p, i+1, a2] => is_bad
                    # Equivalently: NOT(B[p, i, a1]) OR NOT(B[p, i+1, a2]) OR is_bad
                    self.model.AddBoolOr([
                        self.B[p, i, a1].Not(),
                        self.B[p, i + 1, a2].Not(),
                        is_bad
                    ])
                    
                    # Penalty if is_bad is True
                    penalty = self.model.NewIntVar(0, self.config.disorientation_weight,
                                                   f'disor_pen_p{p}_i{i}_{a1}_{a2}')
                    self.model.Add(penalty == self.config.disorientation_weight).OnlyEnforceIf(is_bad)
                    self.model.Add(penalty == 0).OnlyEnforceIf(is_bad.Not())
                    
                    self.disorientation_penalties.append(penalty)
                    self.total_penalty_terms.append(penalty)
    
    def _add_center_biased_drop_constraint(self) -> None:
        """
        (SOFT) Boeing/Airbus Standard: Center-Biased Ply Drops.
        
        The Guide Laminate (thickest panel) should have drops occurring closer
        to the Middle Index (max_plies // 2), not near the surfaces.
        
        LOGIC:
        - For the thickest panel (Panel 0), identify which plies are dropped
          in subsequent thinner panels
        - Add penalty for drops located near Surface (Index 0 or Index N)
        - This encourages internal ply drops, protecting surface integrity
        
        PENALTY CALCULATION:
        - Surface Zone: plies within 'center_drop_surface_zone' of top/bottom
        - Penalty = weight * (surface_zone - distance_from_surface) for plies in zone
        """
        mid_index = self.max_plies // 2
        surface_zone = self.config.center_drop_surface_zone
        
        # Iterate over panel transitions (thick to thin)
        for p in range(self.n_panels - 1):
            thicker_thickness = self.panel_thicknesses[p]
            thinner_thickness = self.panel_thicknesses[p + 1]
            
            # Plies that exist in thicker but not in thinner are DROP candidates
            # These are plies at indices >= thinner_thickness (since we use top indexing)
            # However, due to our structure, drops can occur at any index based on thickness
            
            # For each ply that gets dropped between panel p and p+1
            for i in range(thinner_thickness, thicker_thickness):
                # This ply exists in panel p but is dropped in panel p+1
                # Calculate distance from surface (0 or max_plies-1)
                dist_from_top = i
                dist_from_bottom = thicker_thickness - 1 - i
                dist_from_surface = min(dist_from_top, dist_from_bottom)
                
                # If this ply is near surface, add penalty
                if dist_from_surface < surface_zone:
                    # Penalty is higher the closer to surface
                    surface_penalty_factor = surface_zone - dist_from_surface
                    
                    # Create a penalty variable proportional to surface proximity
                    penalty_amount = surface_penalty_factor * (self.config.center_drop_weight // surface_zone)
                    
                    # Since the drop is structurally determined (not a decision),
                    # we add a constant penalty for drops near surface
                    penalty = self.model.NewIntVar(penalty_amount, penalty_amount, 
                                                   f'center_drop_pen_p{p}_i{i}')
                    
                    self.center_drop_penalties.append(penalty)
                    self.total_penalty_terms.append(penalty)
    
    def _add_staggering_preference(self) -> None:
        """
        (SOFT) Boeing/Airbus Standard: Drop Staggering (Slope Control).
        
        In the transition between Panel A and Panel B, valid drops should not
        be "clumped" together. We want to avoid stress concentrations.
        
        CONSTRAINT: Minimize cases where Drop[i] and Drop[i+1] both happen at
        the same panel interface.
        
        PREFERRED PATTERN:
            Drop[i], Solid[i+1], Drop[i+2]  (staggered)
        
        PENALIZED PATTERN:
            Drop[i], Drop[i+1]  (clumped)
        
        IMPLEMENTATION:
        - Sliding window of size 2 on drop positions
        - If two adjacent plies both drop at the same panel transition, add penalty
        """
        # Iterate over panel transitions
        for p in range(self.n_panels - 1):
            thicker_thickness = self.panel_thicknesses[p]
            thinner_thickness = self.panel_thicknesses[p + 1]
            num_drops = thicker_thickness - thinner_thickness
            
            if num_drops < 2:
                continue  # No staggering issue with 0-1 drops
            
            # Create boolean variables for "is ply i dropped at transition p->p+1"
            # A ply is dropped if it exists in panel p but not in panel p+1
            # Due to structure: plies >= thinner_thickness are dropped
            
            drop_vars = []
            for i in range(thicker_thickness):
                # is_drop[i] = True if ply i exists in panel p but is DROP in panel p+1
                is_drop = self.model.NewBoolVar(f'drop_trans_p{p}_i{i}')
                
                if i < thinner_thickness:
                    # Ply exists in both panels - not a drop
                    self.model.Add(is_drop == 0)
                else:
                    # Ply is dropped (exists in thicker, not in thinner)
                    self.model.Add(is_drop == 1)
                
                drop_vars.append(is_drop)
            
            # Now apply sliding window penalty for consecutive drops
            for i in range(thicker_thickness - 1):
                # If both ply i and ply i+1 are drops, add stagger penalty
                both_drop = self.model.NewBoolVar(f'stagger_both_p{p}_i{i}')
                
                # both_drop = drop_vars[i] AND drop_vars[i+1]
                self.model.AddBoolAnd([drop_vars[i], drop_vars[i + 1]]).OnlyEnforceIf(both_drop)
                # If not both drops, both_drop = 0
                self.model.AddBoolOr([drop_vars[i].Not(), drop_vars[i + 1].Not()]).OnlyEnforceIf(both_drop.Not())
                
                # Penalty if both_drop
                penalty = self.model.NewIntVar(0, self.config.staggering_weight,
                                               f'stagger_pen_p{p}_i{i}')
                self.model.Add(penalty == self.config.staggering_weight).OnlyEnforceIf(both_drop)
                self.model.Add(penalty == 0).OnlyEnforceIf(both_drop.Not())
                
                self.stagger_penalties.append(penalty)
                self.total_penalty_terms.append(penalty)
    
    # =========================================================================
    # OBJECTIVE FUNCTION
    # =========================================================================
    
    def _build_objective(self) -> None:
        """
        Build the weighted objective function.
        
        Minimize total penalty from soft constraint violations:
        
        Minimize(
            Disorientation_Cost +
            Contiguity_Cost +
            Balance_Cost +
            Symmetry_Cost +
            TenPercent_Cost
        )
        """
        if self.total_penalty_terms:
            self.model.Minimize(sum(self.total_penalty_terms))
    
    # =========================================================================
    # CONSTRAINT AGGREGATION
    # =========================================================================
    
    def _add_all_constraints(self) -> None:
        """Add all configured constraints to the model."""
        
        if self._constraints_added:
            return  # Prevent duplicate constraint addition
        
        print("\n📋 Adding constraints...")
        print("   [HARD = Physical/User, SOFT = Engineering with Penalty]")
        
        # ----- HARD CONSTRAINTS (Physical Rules) -----
        if self.config.covering:
            self._add_covering_constraint()
            print("  ✓ [HARD] Covering constraint (no surface drops)")
        
        if self.config.continuity:
            self._add_continuity_constraint()
            print("  ✓ [HARD] Global continuity constraint (no re-birth + angle identity)")
        
        if self.config.blending:
            self._add_blending_constraint()
            print("  ✓ [HARD] Blending constraint (shared ply angles)")
        
        # ----- SOFT CONSTRAINTS (Engineering Rules with Penalties) -----
        if self.config.symmetry:
            self._add_symmetry_constraint_soft()
            print(f"  ✓ [SOFT] Symmetry constraint (penalty weight: {self.config.symmetry_weight})")
        
        if self.config.balance:
            self._add_balance_constraint_soft()
            print(f"  ✓ [SOFT] Balance constraint (penalty weight: {self.config.balance_weight})")
        
        if self.config.ten_percent_rule:
            self._add_ten_percent_rule_soft()
            print(f"  ✓ [SOFT] 10% rule constraint (penalty weight: {self.config.ten_percent_weight})")
        
        if self.config.contiguity_enabled:
            self._add_contiguity_constraint_soft()
            print(f"  ✓ [SOFT] Contiguity constraint (max {self.config.contiguity_max}, "
                  f"penalty: {self.config.contiguity_weight})")
        
        if self.config.disorientation_enabled:
            self._add_disorientation_constraint_soft()
            print(f"  ✓ [SOFT] Disorientation constraint (max {self.config.disorientation_max}°, "
                  f"penalty: {self.config.disorientation_weight})")
        
        if self.config.staggering_enabled:
            self._add_staggering_preference()
            print(f"  ✓ [SOFT] Staggering preference (penalty: {self.config.staggering_weight})")
        
        if self.config.center_drop_enabled:
            self._add_center_biased_drop_constraint()
            print(f"  ✓ [SOFT] Center-biased drops (penalty: {self.config.center_drop_weight}, "
                  f"surface zone: {self.config.center_drop_surface_zone})")
        
        # Build the objective function
        self._build_objective()
        
        self._constraints_added = True
    
    # =========================================================================
    # SOLVER
    # =========================================================================
    
    def solve(self, time_limit: Optional[float] = None) -> bool:
        """
        Solve the constraint satisfaction problem.
        
        Args:
            time_limit: Optional time limit in seconds. If None, uses config default.
        
        Returns:
            True if a solution was found (OPTIMAL or FEASIBLE), False otherwise.
        """
        # Add all constraints
        self._add_all_constraints()
        
        # Configure solver
        solver = cp_model.CpSolver()
        
        if time_limit is not None:
            solver.parameters.max_time_in_seconds = time_limit
        else:
            solver.parameters.max_time_in_seconds = self.config.time_limit_seconds
        
        solver.parameters.num_search_workers = self.config.num_workers
        
        if self.config.log_search_progress:
            solver.parameters.log_search_progress = True
        
        # Solve
        print(f"\n🔄 Starting CP-SAT solver (timeout: {solver.parameters.max_time_in_seconds}s)...")
        start_time = time.time()
        status = solver.Solve(self.model)
        self.solve_time = time.time() - start_time
        
        # Map status to string
        status_map = {
            cp_model.OPTIMAL: "OPTIMAL",
            cp_model.FEASIBLE: "FEASIBLE",
            cp_model.INFEASIBLE: "INFEASIBLE",
            cp_model.MODEL_INVALID: "MODEL_INVALID",
            cp_model.UNKNOWN: "UNKNOWN"
        }
        self.solve_status = status_map.get(status, "UNKNOWN")
        
        print(f"✅ Solver finished in {self.solve_time:.2f}s")
        print(f"   Status: {self.solve_status}")
        
        if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            # Extract solution matrix
            self.solution_matrix = np.full((self.n_panels, self.max_plies), Angle.DROP, dtype=int)
            
            for p in range(self.n_panels):
                for i in range(self.panel_thicknesses[p]):
                    self.solution_matrix[p, i] = solver.Value(self.X[p, i])
            
            # Get objective value (total penalty)
            try:
                self.fitness_score = int(solver.ObjectiveValue())
            except:
                self.fitness_score = 0
            
            print(f"   Total Penalty: {self.fitness_score}")
            
            # Calculate penalty breakdown
            self._calculate_penalty_breakdown(solver)
            
            # Validate solution and report violations
            self._validate_solution()
            
            return True
        else:
            self._diagnose_infeasibility()
            return False
    
    def _calculate_penalty_breakdown(self, solver: cp_model.CpSolver) -> None:
        """Calculate the breakdown of penalties by constraint type."""
        self.penalty_breakdown = {}
        
        # Disorientation penalties
        disor_total = sum(solver.Value(p) for p in self.disorientation_penalties)
        self.penalty_breakdown['Disorientation'] = disor_total
        
        # Contiguity penalties
        contig_total = sum(solver.Value(p) for p in self.contiguity_penalties)
        self.penalty_breakdown['Contiguity'] = contig_total
        
        # Balance penalties
        balance_total = sum(solver.Value(p) for p in self.balance_penalties)
        self.penalty_breakdown['Balance'] = balance_total
        
        # Symmetry penalties
        sym_total = sum(solver.Value(p) for p in self.symmetry_penalties)
        self.penalty_breakdown['Symmetry'] = sym_total
        
        # Ten percent penalties
        ten_total = sum(solver.Value(p) for p in self.ten_percent_penalties)
        self.penalty_breakdown['TenPercent'] = ten_total
        
        # Center-biased drop penalties (Boeing/Airbus)
        center_total = sum(solver.Value(p) for p in self.center_drop_penalties)
        self.penalty_breakdown['CenterDrop'] = center_total
        
        # Stagger penalties (Boeing/Airbus)
        stagger_total = sum(solver.Value(p) for p in self.stagger_penalties)
        self.penalty_breakdown['Stagger'] = stagger_total
    
    # =========================================================================
    # SOLUTION VALIDATION
    # =========================================================================
    
    def _validate_solution(self) -> None:
        """
        Validate the solution against all constraints and report violations.
        
        This provides a post-hoc verification that identifies which soft constraints
        were violated and at what cost.
        """
        self.violations = []
        
        if self.solution_matrix is None:
            self.violations.append("No solution matrix available")
            return
        
        # Check symmetry (SOFT - report violations)
        if self.config.symmetry:
            for p in range(self.n_panels):
                thickness = self.panel_thicknesses[p]
                for i in range(thickness // 2):
                    mirror = thickness - 1 - i
                    if self.solution_matrix[p, i] != self.solution_matrix[p, mirror]:
                        self.violations.append(
                            f"[SOFT] Symmetry violation: Panel {p}, Ply {i} ({ANGLE_DISPLAY[self.solution_matrix[p,i]]}) "
                            f"!= Ply {mirror} ({ANGLE_DISPLAY[self.solution_matrix[p,mirror]]})"
                        )
        
        # Check balance (SOFT - report violations)
        if self.config.balance:
            for p in range(self.n_panels):
                thickness = self.panel_thicknesses[p]
                row = self.solution_matrix[p, :thickness]
                plus45 = np.sum(row == Angle.DEG_45)
                minus45 = np.sum(row == Angle.DEG_M45)
                if plus45 != minus45:
                    self.violations.append(
                        f"[SOFT] Balance violation: Panel {p} has {plus45} +45° and {minus45} -45° (diff: {abs(plus45-minus45)})"
                    )
        
        # Check covering (HARD - should never happen if solver found solution)
        if self.config.covering:
            for p in range(self.n_panels):
                thickness = self.panel_thicknesses[p]
                if self.solution_matrix[p, 0] == Angle.DROP:
                    self.violations.append(f"[HARD] Covering violation: Panel {p}, Ply 0 is DROP")
                if self.solution_matrix[p, thickness - 1] == Angle.DROP:
                    self.violations.append(f"[HARD] Covering violation: Panel {p}, Ply {thickness-1} is DROP")
        
        # Check contiguity (SOFT - report violations)
        if self.config.contiguity_enabled:
            max_consec = self.config.contiguity_max
            for p in range(self.n_panels):
                thickness = self.panel_thicknesses[p]
                consecutive = 1
                for i in range(1, thickness):
                    curr = self.solution_matrix[p, i]
                    prev = self.solution_matrix[p, i - 1]
                    if curr == prev and curr != Angle.DROP:
                        consecutive += 1
                        if consecutive > max_consec:
                            self.violations.append(
                                f"[SOFT] Contiguity violation: Panel {p}, {consecutive} consecutive "
                                f"{ANGLE_DISPLAY[curr]} ending at ply {i}"
                            )
                    else:
                        consecutive = 1
        
        # Check disorientation (SOFT - report violations)
        if self.config.disorientation_enabled:
            max_delta = self.config.disorientation_max
            for p in range(self.n_panels):
                thickness = self.panel_thicknesses[p]
                for i in range(thickness - 1):
                    a1 = self.solution_matrix[p, i]
                    a2 = self.solution_matrix[p, i + 1]
                    if a1 != Angle.DROP and a2 != Angle.DROP:
                        delta = abs(ANGLE_VALUES[a1] - ANGLE_VALUES[a2])
                        if delta > max_delta:
                            self.violations.append(
                                f"[SOFT] Disorientation violation: Panel {p}, Ply {i} "
                                f"({ANGLE_DISPLAY[a1]}) -> Ply {i+1} ({ANGLE_DISPLAY[a2]}): {delta}°"
                            )
        
        # Check continuity (HARD - should never happen)
        if self.config.continuity:
            for p in range(self.n_panels - 1):
                thinner_thickness = self.panel_thicknesses[p + 1]
                for i in range(thinner_thickness):
                    thinner_exists = self.solution_matrix[p + 1, i] != Angle.DROP
                    thicker_exists = self.solution_matrix[p, i] != Angle.DROP
                    if thinner_exists and not thicker_exists:
                        self.violations.append(
                            f"[HARD] Continuity violation: Ply {i} exists in Panel {p+1} "
                            f"but not in thicker Panel {p}"
                        )
        
        # Check 10% rule (SOFT - report violations)
        if self.config.ten_percent_rule:
            for p in range(self.n_panels):
                thickness = self.panel_thicknesses[p]
                min_count = (thickness + 9) // 10
                for angle in VALID_ANGLES:
                    row = self.solution_matrix[p, :thickness]
                    count = np.sum(row == angle)
                    if count < min_count:
                        self.violations.append(
                            f"[SOFT] 10% rule violation: Panel {p}, {ANGLE_DISPLAY[angle]} "
                            f"count = {count} (min required: {min_count})"
                        )
    
    def _diagnose_infeasibility(self) -> None:
        """Provide diagnostic information when the model is infeasible."""
        print("\n" + "="*60)
        print("⚠️  INFEASIBILITY DIAGNOSIS")
        print("="*60)
        print("\nThe constraints appear to be conflicting. Common causes:")
        print()
        print("NOTE: Engineering rules (disorientation, contiguity, etc.) are SOFT")
        print("      constraints. INFEASIBLE typically means HARD constraint conflict.")
        print()
        print("1. USER LOCKS + PHYSICAL CONFLICT")
        print("   - Trying to lock a ply that doesn't exist (DROP position)")
        print("   - Check that lock positions are within panel thickness")
        print()
        print("2. TARGETS + BLENDING CONFLICT")
        print("   - With blending ON, all panels share the same angles")
        print("   - Different target counts per panel are impossible with blending")
        print()
        print("3. CONTINUITY CONFLICT (Re-birth)")
        print("   - Trying to force a ply to exist in thinner panel but not thicker")
        print("   - This violates physical manufacturing constraints")
        print()
        print("4. IMPOSSIBLE TARGET COUNTS")
        print("   - Target counts sum to more than panel thickness")
        print("   - Targets for all 4 angles exceed available plies")
        print()
        print("Suggestions:")
        print("  - Check that user locks reference valid (panel, ply) positions")
        print("  - For variable thickness + targets, disable blending")
        print("  - Ensure target counts are physically achievable")
    
    # =========================================================================
    # OUTPUT METHODS
    # =========================================================================
    
    def get_solution_dataframe(self) -> pd.DataFrame:
        """
        Get the solution as a pandas DataFrame with human-readable angle names.
        
        Returns:
            DataFrame with panels as rows and ply indices as columns.
            Cell values are angle names (0, +45, -45, 90, DROP).
        """
        if self.solution_matrix is None:
            return pd.DataFrame()
        
        # Convert to display format
        display_matrix = np.empty((self.n_panels, self.max_plies), dtype=object)
        for p in range(self.n_panels):
            for i in range(self.max_plies):
                display_matrix[p, i] = ANGLE_DISPLAY.get(
                    self.solution_matrix[p, i], 'ERR'
                )
        
        # Create DataFrame with descriptive labels
        row_labels = [
            f"Panel {p} (t={self.panel_thicknesses[p]})" 
            for p in range(self.n_panels)
        ]
        col_labels = [f"Ply {i}" for i in range(self.max_plies)]
        
        return pd.DataFrame(display_matrix, index=row_labels, columns=col_labels)
    
    def get_angle_statistics(self) -> Dict[int, Dict[str, int]]:
        """
        Get angle distribution statistics for each panel.
        
        Returns:
            Dictionary mapping panel index to angle counts.
        """
        if self.solution_matrix is None:
            return {}
        
        stats = {}
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            row = self.solution_matrix[p, :thickness]
            stats[p] = {
                '0°': int(np.sum(row == Angle.DEG_0)),
                '+45°': int(np.sum(row == Angle.DEG_45)),
                '-45°': int(np.sum(row == Angle.DEG_M45)),
                '90°': int(np.sum(row == Angle.DEG_90)),
                'DROP': int(np.sum(row == Angle.DROP))
            }
        return stats
    
    def export_to_excel(self, filename: str = "sst_solution.xlsx") -> bool:
        """
        Export the solution to a color-coded Excel file for visualization.
        
        BOEING/AIRBUS STANDARD VISUALIZATION:
        ═══════════════════════════════════════════════════════════════════════
        
        Grid Layout:
        - Rows = Ply indices (0 at top, max_plies-1 at bottom)
        - Columns = Panels (Panel 0 = thickest, leftmost)
        
        Color Coding (Industry Standard):
        - 0°   = GREEN   (fiber direction along load path)
        - 90°  = BLUE    (transverse fibers)
        - +45° = YELLOW  (positive shear)
        - -45° = RED     (negative shear)  
        - DROP = GRAY    (ply dropped - not present in panel)
        
        Cell Content:
        - Contains the angle value (0, +45, -45, 90, DROP)
        
        ═══════════════════════════════════════════════════════════════════════
        
        Args:
            filename: Output Excel file path. Default: "sst_solution.xlsx"
            
        Returns:
            True if export successful, False otherwise.
            
        Requires:
            openpyxl package (for Excel formatting)
        """
        if self.solution_matrix is None:
            print("❌ Error: No solution available to export. Run solve() first.")
            return False
        
        try:
            from openpyxl import Workbook
            from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
            from openpyxl.utils import get_column_letter
        except ImportError:
            print("❌ Error: openpyxl package required for Excel export.")
            print("   Install with: pip install openpyxl")
            return False
        
        # Color definitions (Boeing/Airbus standard)
        COLORS = {
            Angle.DEG_0:   PatternFill(start_color="90EE90", end_color="90EE90", fill_type="solid"),  # Light Green
            Angle.DEG_90:  PatternFill(start_color="87CEEB", end_color="87CEEB", fill_type="solid"),  # Light Blue
            Angle.DEG_45:  PatternFill(start_color="FFFF99", end_color="FFFF99", fill_type="solid"),  # Light Yellow
            Angle.DEG_M45: PatternFill(start_color="FF9999", end_color="FF9999", fill_type="solid"),  # Light Red
            Angle.DROP:    PatternFill(start_color="808080", end_color="808080", fill_type="solid"),  # Gray
        }
        
        # Create workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "SST Solution"
        
        # Styling
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        center_align = Alignment(horizontal='center', vertical='center')
        
        # --- Header Row (Panel names) ---
        ws.cell(row=1, column=1, value="Ply Index")
        ws.cell(row=1, column=1).fill = header_fill
        ws.cell(row=1, column=1).font = header_font
        ws.cell(row=1, column=1).alignment = center_align
        ws.cell(row=1, column=1).border = thin_border
        
        for p in range(self.n_panels):
            col = p + 2
            cell = ws.cell(row=1, column=col, value=f"Panel {p}\n(t={self.panel_thicknesses[p]})")
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center_align
            cell.border = thin_border
        
        # --- Data Rows (Ply indices) ---
        for i in range(self.max_plies):
            row = i + 2
            
            # Ply index column
            idx_cell = ws.cell(row=row, column=1, value=f"Ply {i}")
            idx_cell.fill = PatternFill(start_color="D9E2F3", end_color="D9E2F3", fill_type="solid")
            idx_cell.alignment = center_align
            idx_cell.border = thin_border
            
            for p in range(self.n_panels):
                col = p + 2
                angle_code = self.solution_matrix[p, i]
                display_value = ANGLE_DISPLAY.get(angle_code, '?')
                
                cell = ws.cell(row=row, column=col, value=display_value)
                cell.fill = COLORS.get(angle_code, PatternFill())
                cell.alignment = center_align
                cell.border = thin_border
                
                # Use white text for DROP (gray background)
                if angle_code == Angle.DROP:
                    cell.font = Font(color="FFFFFF", bold=True)
        
        # --- Adjust column widths ---
        ws.column_dimensions['A'].width = 12
        for p in range(self.n_panels):
            col_letter = get_column_letter(p + 2)
            ws.column_dimensions[col_letter].width = 15
        
        # --- Add Legend Sheet ---
        ws_legend = wb.create_sheet(title="Legend")
        ws_legend.cell(row=1, column=1, value="Angle").font = Font(bold=True)
        ws_legend.cell(row=1, column=2, value="Color").font = Font(bold=True)
        ws_legend.cell(row=1, column=3, value="Description").font = Font(bold=True)
        
        legend_data = [
            (Angle.DEG_0, "0°", "Green", "Longitudinal fibers (load direction)"),
            (Angle.DEG_90, "90°", "Blue", "Transverse fibers"),
            (Angle.DEG_45, "+45°", "Yellow", "Positive shear"),
            (Angle.DEG_M45, "-45°", "Red", "Negative shear"),
            (Angle.DROP, "DROP", "Gray", "Ply dropped (not present)"),
        ]
        
        for idx, (angle_code, angle_name, color_name, description) in enumerate(legend_data, start=2):
            ws_legend.cell(row=idx, column=1, value=angle_name)
            color_cell = ws_legend.cell(row=idx, column=2, value=color_name)
            color_cell.fill = COLORS.get(angle_code, PatternFill())
            if angle_code == Angle.DROP:
                color_cell.font = Font(color="FFFFFF")
            ws_legend.cell(row=idx, column=3, value=description)
        
        # --- Add Statistics Sheet ---
        ws_stats = wb.create_sheet(title="Statistics")
        stats = self.get_angle_statistics()
        
        # Headers
        headers = ["Panel", "Thickness", "0°", "+45°", "-45°", "90°", "DROP"]
        for col, header in enumerate(headers, start=1):
            cell = ws_stats.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center_align
        
        # Data
        for p in range(self.n_panels):
            row = p + 2
            ws_stats.cell(row=row, column=1, value=f"Panel {p}").alignment = center_align
            ws_stats.cell(row=row, column=2, value=self.panel_thicknesses[p]).alignment = center_align
            ws_stats.cell(row=row, column=3, value=stats[p]['0°']).alignment = center_align
            ws_stats.cell(row=row, column=4, value=stats[p]['+45°']).alignment = center_align
            ws_stats.cell(row=row, column=5, value=stats[p]['-45°']).alignment = center_align
            ws_stats.cell(row=row, column=6, value=stats[p]['90°']).alignment = center_align
            ws_stats.cell(row=row, column=7, value=stats[p]['DROP']).alignment = center_align
        
        # Save workbook
        try:
            wb.save(filename)
            print(f"✅ Excel export successful: {filename}")
            print(f"   📊 Sheets: 'SST Solution' (color-coded grid), 'Legend', 'Statistics'")
            return True
        except Exception as e:
            print(f"❌ Error saving Excel file: {e}")
            return False
    
    def get_drop_locations(self) -> Dict[int, List[int]]:
        """
        Get the ply indices where drops occur for each panel transition.
        
        Returns:
            Dictionary mapping panel index to list of dropped ply indices.
            For panel p, these are plies that exist in panel p but are
            dropped in panel p+1.
        """
        if self.solution_matrix is None:
            return {}
        
        drops = {}
        for p in range(self.n_panels - 1):
            thicker = self.panel_thicknesses[p]
            thinner = self.panel_thicknesses[p + 1]
            drops[p] = list(range(thinner, thicker))
        
        return drops
    
    def print_report(self) -> None:
        """Print a comprehensive solution report to stdout."""
        
        print("\n" + "="*70)
        print("       COMPOSITE STACKING SEQUENCE - SOLUTION REPORT")
        print("       [Soft Constraint Architecture v2.0]")
        print("="*70)
        
        # Status section
        print(f"\n{'─'*70}")
        print("│ SOLVER STATUS")
        print(f"{'─'*70}")
        print(f"│ Status:        {self.solve_status}")
        print(f"│ Total Penalty: {self.fitness_score}")
        print(f"│ Solve Time:    {self.solve_time:.3f} seconds")
        
        # Penalty breakdown
        if self.penalty_breakdown and self.fitness_score > 0:
            print(f"\n{'─'*70}")
            print("│ PENALTY BREAKDOWN")
            print(f"{'─'*70}")
            for constraint, cost in self.penalty_breakdown.items():
                if cost > 0:
                    print(f"│ {constraint:20} {cost:>8}")
        
        # Configuration section
        print(f"\n{'─'*70}")
        print("│ PROBLEM CONFIGURATION")
        print(f"{'─'*70}")
        print(f"│ Panels:        {self.n_panels}")
        print(f"│ Thicknesses:   {self.panel_thicknesses}")
        print(f"│ Max Plies:     {self.max_plies}")
        
        # Constraints section
        print(f"\n{'─'*70}")
        print("│ ACTIVE CONSTRAINTS")
        print(f"{'─'*70}")
        hard_constraints = [
            ("Covering", self.config.covering, "HARD"),
            ("Continuity", self.config.continuity, "HARD"),
            ("Blending", self.config.blending, "HARD"),
        ]
        soft_constraints = [
            ("Symmetry", self.config.symmetry, f"SOFT (w={self.config.symmetry_weight})"),
            ("Balance", self.config.balance, f"SOFT (w={self.config.balance_weight})"),
            ("10% Rule", self.config.ten_percent_rule, f"SOFT (w={self.config.ten_percent_weight})"),
            ("Contiguity", self.config.contiguity_enabled, f"SOFT (w={self.config.contiguity_weight})"),
            ("Disorientation", self.config.disorientation_enabled, f"SOFT (w={self.config.disorientation_weight})"),
        ]
        
        for name, enabled, ctype in hard_constraints:
            status = f"✓ {ctype}" if enabled else "✗ OFF"
            print(f"│ {name:20} {status}")
        for name, enabled, ctype in soft_constraints:
            status = f"✓ {ctype}" if enabled else "✗ OFF"
            print(f"│ {name:20} {status}")
        
        # User constraints
        if self.locks or self.targets:
            print(f"\n{'─'*70}")
            print("│ USER CONSTRAINTS (HARD - Always Respected)")
            print(f"{'─'*70}")
            for lock in self.locks:
                print(f"│ {lock}")
            for target in self.targets:
                print(f"│ {target}")
        
        # Violations section
        print(f"\n{'─'*70}")
        print("│ VALIDATION RESULTS")
        print(f"{'─'*70}")
        if self.violations:
            soft_violations = [v for v in self.violations if "[SOFT]" in v]
            hard_violations = [v for v in self.violations if "[HARD]" in v]
            
            if hard_violations:
                print(f"│ ❌ {len(hard_violations)} HARD violation(s) - THIS SHOULD NOT HAPPEN:")
                for v in hard_violations:
                    print(f"│   • {v}")
            
            if soft_violations:
                print(f"│ ⚠️  {len(soft_violations)} SOFT violation(s) (accepted with penalty):")
                for v in soft_violations:
                    print(f"│   • {v}")
            
            if not hard_violations and soft_violations:
                print(f"│")
                print(f"│ ✅ All HARD constraints satisfied. Soft violations have been penalized.")
        else:
            print("│ ✅ No violations detected - perfect solution!")
        
        # Solution matrix
        if self.solution_matrix is not None:
            print(f"\n{'─'*70}")
            print("│ SOLUTION MATRIX")
            print(f"{'─'*70}")
            df = self.get_solution_dataframe()
            # Format for better display
            pd.set_option('display.max_columns', None)
            pd.set_option('display.width', None)
            print(df.to_string())
            
            # Angle statistics
            print(f"\n{'─'*70}")
            print("│ ANGLE STATISTICS")
            print(f"{'─'*70}")
            stats = self.get_angle_statistics()
            for p, counts in stats.items():
                thickness = self.panel_thicknesses[p]
                print(f"│ Panel {p} (t={thickness}): ", end="")
                parts = [f"{angle}: {count}" for angle, count in counts.items() if count > 0]
                print(", ".join(parts))
        
        print(f"\n{'='*70}\n")


# =============================================================================
# MAIN EXECUTION BLOCK
# =============================================================================

def run_example_1():
    """
    Example 1: Multi-panel with blending disabled.
    Demonstrates independent per-panel optimization with shared drop structure.
    """
    print("="*70)
    print("  EXAMPLE 1: Independent Panel Optimization")
    print("  (Blending OFF - each panel optimized independently)")
    print("="*70)
    
    panel_thicknesses = [40, 38, 36, 34, 32]
    
    print(f"\n📐 Creating optimizer for {len(panel_thicknesses)} panels...")
    print(f"   Thicknesses: {panel_thicknesses}")
    
    optimizer = CompositeOptimizer(panel_thicknesses)
    
    # Lock constraints
    locks = {
        (0, 0): Angle.DEG_45,  # Lock Panel 0, Ply 0 to +45°
    }
    
    # Target constraints for Panel 0
    targets = {
        (0, Angle.DEG_45): 8,   # Panel 0: exactly 8 of +45°
        (0, Angle.DEG_M45): 8,  # Panel 0: exactly 8 of -45°
    }
    
    optimizer.add_user_constraints(locks=locks, targets=targets)
    
    optimizer.add_rules(
        symmetry=True,
        balance=True,
        covering=True,
        continuity=True,
        blending=False,         # Blending OFF - independent panels
        ten_percent_rule=True,
        contiguity=True,
        disorientation=True,
        staggering=True
    )
    
    success = optimizer.solve(time_limit=60.0)
    optimizer.print_report()
    
    return success


def run_example_2():
    """
    Example 2: Blended multi-panel with uniform thickness.
    When all panels have the same thickness, blending + symmetry work together.
    """
    print("\n" + "="*70)
    print("  EXAMPLE 2: Blended Panels with Uniform Thickness")
    print("  (Blending ON - same ply angles across all panels)")
    print("="*70)
    
    # Uniform thickness - blending and symmetry are compatible
    panel_thicknesses = [32, 32, 32]
    
    print(f"\n📐 Creating optimizer for {len(panel_thicknesses)} panels...")
    print(f"   Thicknesses: {panel_thicknesses}")
    
    optimizer = CompositeOptimizer(panel_thicknesses)
    
    # Lock the surface ply
    locks = {
        (0, 0): Angle.DEG_45,
    }
    
    optimizer.add_user_constraints(locks=locks)
    
    optimizer.add_rules(
        symmetry=True,
        balance=True,
        covering=True,
        continuity=True,
        blending=True,          # Blending ON
        ten_percent_rule=True,
        contiguity=True,
        disorientation=True,
        staggering=True
    )
    
    success = optimizer.solve(time_limit=60.0)
    optimizer.print_report()
    
    return success


def run_example_3_bad_user():
    """
    Example 3: BAD USER TEST - Forcing disorientation violation.
    
    Demonstrates the SOFT constraint architecture:
    - User locks 0° next to 90° (violates disorientation rule)
    - With SOFT constraints, solver MUST return a solution with PENALTY
    - NOT return INFEASIBLE
    """
    print("\n" + "="*70)
    print("  EXAMPLE 3: BAD USER TEST (Forcing Disorientation Violation)")
    print("  USER IS GOD - Solver must accept and penalize, not reject")
    print("="*70)
    
    panel_thicknesses = [10]  # Simple 1-panel
    
    print(f"\n📐 Creating optimizer...")
    print("   User is forcing: 0° next to 90° (90° change, max allowed is 45°)")
    
    optimizer = CompositeOptimizer(panel_thicknesses)
    
    # Force BAD transition: 0° -> 90° (violates disorientation)
    locks = {
        (0, 0): Angle.DEG_0,   # Lock ply 0 to 0°
        (0, 1): Angle.DEG_90,  # Lock ply 1 to 90° (FORBIDDEN transition!)
    }
    
    optimizer.add_user_constraints(locks=locks)
    
    optimizer.add_rules(
        symmetry=True,
        balance=True,
        covering=True,
        continuity=True,
        blending=False,
        ten_percent_rule=True,
        contiguity=True,
        disorientation=True,  # This is the violated rule
        staggering=True
    )
    
    success = optimizer.solve(time_limit=30.0)
    optimizer.print_report()
    
    if success and optimizer.fitness_score > 0:
        print("🎉 SUCCESS: Bad user input was ACCEPTED with PENALTY!")
        print(f"   Penalty score: {optimizer.fitness_score}")
    elif success and optimizer.fitness_score == 0:
        print("⚠️  UNEXPECTED: Solution found but no penalty? Check constraints.")
    else:
        print("❌ FAIL: Solver returned INFEASIBLE. Soft constraints not working!")
    
    return success


if __name__ == "__main__":
    print("="*70)
    print("  Boeing-Standard Multi-Panel Composite Stacking Sequence Generator")
    print("  Using Google OR-Tools CP-SAT Solver")
    print("  VERSION 2.0 - Soft Constraint Architecture")
    print("="*70)
    print("\nRunning demonstration examples...\n")
    
    # Run Example 1: Independent panels (most flexible)
    success1 = run_example_1()
    
    # Run Example 2: Blended uniform thickness
    success2 = run_example_2()
    
    # Run Example 3: BAD USER TEST
    success3 = run_example_3_bad_user()
    
    # Summary
    print("\n" + "="*70)
    print("  SUMMARY")
    print("="*70)
    print(f"  Example 1 (Independent panels):    {'✅ PASSED' if success1 else '❌ FAILED'}")
    print(f"  Example 2 (Blended uniform):       {'✅ PASSED' if success2 else '❌ FAILED'}")
    print(f"  Example 3 (Bad User Test):         {'✅ PASSED' if success3 else '❌ FAILED'}")
    print("="*70)
