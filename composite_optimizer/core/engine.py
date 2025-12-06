"""
Boeing-Standard Multi-Panel Composite Stacking Sequence Generator
Using Google OR-Tools CP-SAT Solver

═══════════════════════════════════════════════════════════════════════════════
                        THE GOLDEN FILE - v6.0.0
═══════════════════════════════════════════════════════════════════════════════

ARCHITECTURE: Soft Constraint System with Selectable Ply Drop Strategies
================================================================================

This module implements a production-ready constraint satisfaction problem solver
for aerospace composite laminate design following industry best practices.

KEY FEATURES:
1. SOFT CONSTRAINT ARCHITECTURE - "USER IS GOD"
   - Engineering rules (disorientation, contiguity, balance) are SOFT constraints
   - Physical rules (floating plies, re-birth, user locks) are HARD constraints
   - If a user manually locks invalid transitions, solver returns solution with 
     PENALTIES, not INFEASIBLE

2. IDENTITY CONSTRAINT (Physics Fix)
   - Continuous plies MUST have identical angles across all panels
   - Enforced in `_add_continuity_constraint()`

3. SELECTABLE PLY DROP STRATEGIES (v4.2 - Symmetric Distributed)
   - INTERNAL_SYMMETRIC: Preserve outer surfaces, drop internal plies (default)
   - DISTRIBUTED: Industry-standard homogenized drops with 1-in-4 Rule + HARD Symmetric Pairs

4. v4.0 FEATURE: DISTRIBUTED DROP STRATEGY (Master-Ply Blending)
   - Implements the "1-in-4 Rule": Drops MUST NOT be clustered
   - In any window of 5 plies, at most 1 drop is allowed
   - Preserves Bending Stiffness (D*) ratios and prevents warpage
   - Surface protection: Always protects outermost 2 plies

5. v4.1 FEATURE: PHYSICS-AWARE SELECTION LOGIC (Lamination Parameter Preservation)
   - Priority Hierarchy: PROTECT 0° (D11/Buckling) > Sacrifice 90° (Least Impact)
   - Angle-Based Material Cost: High penalty for 0° drops, low for 90° drops
   - ±45° Balance Preservation: Boosted balance weight forces paired drops
   - Position Weighting: Center drops preferred (preserves outer ply D*)

6. v4.2 FEATURE: SYMMETRIC PAIR DROPPING (HARD CONSTRAINT)
   - HARD CONSTRAINT: E[p, i] == E[p, max_plies - 1 - i] when symmetry=True
   - If ply at index i is dropped, mirror ply MUST also be dropped
   - BALANCE_IMBALANCE penalty boosted to 1,000,000 (ASTRONOMICAL)
   - Ensures DISTRIBUTED strategy passes CHECK_SYMMETRY_ROBUST and CHECK_BALANCE

Author: CompositeOptimizer Team
Version: 6.0.0 - Dynamic Rule Configuration + Validator
"""

import time
import warnings
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd
from ortools.sat.python import cp_model

from .constants import ALL_ANGLES, ANGLE_DISPLAY, ANGLE_VALUES, VALID_ANGLES, Angle
from .config import LockConstraint, PenaltyWeights, RuleConfig, SolverConfig, TargetConstraint
from .strategies import DropStrategy
from ..io.excel_export import export_to_excel as export_solution_to_excel
from ..validation.validator import SSTValidator


# =============================================================================
# MAIN OPTIMIZER CLASS
# =============================================================================

class CompositeOptimizer:
    """
    Boeing-Standard Multi-Panel Composite Stacking Sequence Generator.
    
    Uses Google OR-Tools CP-SAT Solver to find optimal ply stacking sequences
    that satisfy aerospace industry composite design constraints.
    
    ═══════════════════════════════════════════════════════════════════════════
    GOLDEN FILE v4.0 FEATURES:
    ═══════════════════════════════════════════════════════════════════════════
    
    1. SOFT CONSTRAINT ARCHITECTURE:
       - Engineering rules (disorientation, contiguity, balance, symmetry) are SOFT
       - They add penalty costs to the objective, not hard failures
       - Physical rules (floating plies, re-birth, user locks) are HARD
    
    2. IDENTITY CONSTRAINT (Physics Fix):
       - Continuous plies MUST have identical angles across all panels
       - Prevents "angle mutation" bugs
    
    3. SELECTABLE DROP STRATEGIES (v5.0 - Symmetric Pair Dropping):
       - INTERNAL_SYMMETRIC (default): Drop center plies, preserve surfaces
       - DISTRIBUTED: 1-in-4 Rule + Symmetric Pair Drops (Master-Ply Blending)
    
    4. v4.0 DISTRIBUTED STRATEGY:
       - Implements the "1-in-4 Rule": No clustered drops
       - In any 5-ply window, at most 1 drop allowed
       - Preserves Bending Stiffness (D*) ratios
       - Protects outer 2 surface plies
    
    Example:
        >>> from composite_optimizer import CompositeOptimizer, DropStrategy, Angle
        >>> optimizer = CompositeOptimizer([40, 32, 24], strategy=DropStrategy.DISTRIBUTED)
        >>> optimizer.add_rules(symmetry=True)
        >>> optimizer.solve()
        >>> optimizer.export_to_excel("sst_distributed.xlsx")
    """
    
    def __init__(self, 
                 panel_thicknesses: List[int],
                 strategy: DropStrategy = DropStrategy.INTERNAL_SYMMETRIC):
        """
        Initialize the optimizer with panel thicknesses and drop strategy.
        
        Args:
            panel_thicknesses: List of ply counts per panel. Will be sorted
                              in descending order (thickest first).
                              E.g., [40, 32, 24]
            
            strategy: Ply drop strategy (default: INTERNAL_SYMMETRIC)
                     - INTERNAL_SYMMETRIC: Preserve surfaces, drop center
                     - DISTRIBUTED: 1-in-4 Rule + Symmetric Pair Drops (v5.0)
        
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
        
        # Store the drop strategy
        self.strategy: DropStrategy = strategy
        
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
        self.damtol_penalties: List[Any] = []
        self.center_drop_penalties: List[Any] = []  # Boeing/Airbus: Prefer center drops
        self.stagger_penalties: List[Any] = []      # Boeing/Airbus: Stagger drop locations
        self.strategy_penalties: List[Any] = []     # Drop strategy specific penalties
        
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
        self._symmetry_auto_disabled: bool = False  # Track if symmetry was auto-disabled
        
        # Solution storage
        self.solution_matrix: Optional[np.ndarray] = None
        self.solve_status: str = "NOT_STARTED"
        self.fitness_score: int = 0
        self.solve_time: float = 0.0
        self.violations: List[str] = []
        self.penalty_breakdown: Dict[str, int] = {}
        
        # Create all variables
        self._create_variables()
        
        # Print strategy notice
        self._print_strategy_notice()
    
    def _print_strategy_notice(self) -> None:
        """Print strategy selection notice and any automatic adjustments."""
        print(f"\n📐 CompositeOptimizer v6.0 - Golden File (Dynamic Rules)")
        print(f"   Strategy: {self.strategy.name}")
        
        if self.strategy == DropStrategy.DISTRIBUTED:
            print(f"   📊 NOTE: DISTRIBUTED strategy with 1-in-4 Rule (Master-Ply Blending)")
            print(f"   📊 NOTE: Drops will be interspersed throughout thickness (no clustering)")
            print(f"   📊 NOTE: Surface plies (outer 2) are always protected")
            print(f"   🔬 v4.1: Physics-Aware Selection: PROTECT 0° > Sacrifice 90°")
            print(f"   🔬 v4.1: Lamination Parameter Preservation (D11 protection, A16 balance)")
            print(f"   🔬 v4.2: HARD Symmetric Pair Drops (E[i] == E[mirror_i])")
            print(f"   🔬 v4.2: ASTRONOMICAL Balance (1,000,000) - Effectively HARD")
        else:  # INTERNAL_SYMMETRIC
            print(f"   📊 NOTE: INTERNAL_SYMMETRIC will prefer center drops (Boeing/Airbus default)")
    
    # =========================================================================
    # VARIABLE CREATION
    # =========================================================================
    
    def _create_variables(self) -> None:
        """
        Create all decision and channeling variables.
        
        v3.1 ARCHITECTURE FIX:
        ======================
        The solver now CHOOSES which plies exist in each panel, rather than
        forcing drops at specific index positions. This enables:
        - INTERNAL_SYMMETRIC: Drops can occur at CENTER indices (e.g., 16-23)
        - DISTRIBUTED: Drops can occur at distributed locations with proper spacing
        
        Constraints:
        1. Cardinality: Each panel has exactly thickness[p] existing plies
        2. Continuity: E[p+1, i] => E[p, i] (no re-birth)
        3. Strategy penalties guide WHERE drops occur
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
            
            # =================================================================
            # CARDINALITY CONSTRAINT: Panel has exactly thickness[p] plies
            # =================================================================
            # v3.1 FIX: Instead of forcing indices 0..thickness-1 to exist,
            # we let the solver CHOOSE which `thickness` plies exist.
            # This enables center-biased drops for INTERNAL_SYMMETRIC.
            self.model.Add(
                sum(self.E[p, i] for i in range(self.max_plies)) == thickness
            )
        
        # Guide Laminate (Panel 0) must be fully populated at indices 0..max_plies-1
        # (All plies exist in the thickest panel)
        for i in range(self.max_plies):
            self.model.Add(self.E[0, i] == 1)
    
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
        
        Returns:
            self for method chaining.
        """
        if locks:
            for (panel, ply_idx), angle in locks.items():
                if panel < 0 or panel >= self.n_panels:
                    raise ValueError(
                        f"Lock panel {panel} out of bounds (valid: 0..{self.n_panels-1})"
                    )
                max_idx = self.panel_thicknesses[panel] - 1
                if ply_idx < 0 or ply_idx > max_idx:
                    raise ValueError(
                        f"Lock ply {ply_idx} out of bounds for panel {panel} "
                        f"(valid rows: 0..{max_idx})"
                    )
                if angle not in ALL_ANGLES:
                    raise ValueError(f"Invalid angle code {angle} for lock {(panel, ply_idx)}")
                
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
        
        TARGET COUNT SEMANTICS:
        - count == None: Algorithm is FREE to choose any count (no constraint)
        - count == 0: Algorithm MUST enforce Count == 0 (FORBIDDEN)
        - count > 0: Algorithm MUST have EXACTLY this many plies
        
        Returns:
            self for method chaining.
        """
        if count is None:
            print(f"ℹ Info: Target[Panel {panel}, {ANGLE_DISPLAY.get(angle, '?')}] = None (FREE)")
            return self
        
        if panel < 0 or panel >= self.n_panels:
            raise ValueError(f"Target panel {panel} out of bounds (valid: 0..{self.n_panels-1})")
        if angle not in VALID_ANGLES:
            raise ValueError(f"Invalid target angle {angle}")
        
        thickness = self.panel_thicknesses[panel]
        if count > thickness:
            raise ValueError(f"Target count {count} exceeds panel thickness {thickness}")
        if count < 0:
            raise ValueError(f"Target count cannot be negative ({count})")
        
        target = TargetConstraint(panel, angle, count)
        self.targets.append(target)
        
        angle_sum = sum(self.B[panel, i, angle] for i in range(self.max_plies))
        self.model.Add(angle_sum == count)
        
        if count == 0:
            print(f"✓ Added (HARD): {target} ← Angle FORBIDDEN")
        else:
            print(f"✓ Added (HARD): {target}")
        
        return self
    
    def _coerce_rule_config(
        self,
        incoming: Optional[Any],
        current: RuleConfig,
        default_weight: int,
    ) -> RuleConfig:
        """
        Normalize various inputs (bool/RuleConfig/None) into a RuleConfig instance.
        """
        if isinstance(incoming, RuleConfig):
            return incoming
        if incoming is None:
            return current
        if isinstance(incoming, bool):
            return RuleConfig(enabled=incoming, is_hard=False, weight=current.weight or default_weight)
        raise ValueError(f"Unsupported rule config type: {type(incoming)}")
    
    def add_rules(self,
                  symmetry: Optional[Any] = None,
                  balance: Optional[Any] = None,
                  covering: bool = True,
                  continuity: bool = True,
                  blending: bool = True,
                  ten_percent_rule: Optional[Any] = None,
                  contiguity: Optional[Any] = None,
                  disorientation: Optional[Any] = None,
                  damtol: Optional[Any] = None,
                  staggering: Optional[Any] = None,
                  center_drop: bool = True) -> 'CompositeOptimizer':
        """
        Configure which design rules to enforce.
        
        Args:
            symmetry: RuleConfig or bool. Controls symmetric layup enforcement.
            balance: RuleConfig or bool. Controls +45/-45 balance rule.
            covering: (HARD) No drops on surface plies
            continuity: (HARD) Global ply continuity (no re-birth + identity)
            blending: (HARD) Shared ply model - same angle across panels
            ten_percent_rule: RuleConfig or bool. Minimum 10% of each angle.
            contiguity: RuleConfig or bool. Limit consecutive identical angles.
            disorientation: RuleConfig or bool. Limit angle changes between plies.
            damtol: RuleConfig or bool. Damage tolerance: forbid 0° on outer surfaces.
            staggering: RuleConfig or bool. Stagger drop locations (1-in-4 preference).
            center_drop: (SOFT) Boeing/Airbus - Prefer drops near mid-plane
        
        Returns:
            self for method chaining.
        """
        self.config.symmetry = self._coerce_rule_config(symmetry, self.config.symmetry, PenaltyWeights.SYMMETRY)
        self.config.balance = self._coerce_rule_config(balance, self.config.balance, PenaltyWeights.BALANCE_IMBALANCE)
        self.config.ten_percent_rule = self._coerce_rule_config(ten_percent_rule, self.config.ten_percent_rule, PenaltyWeights.TEN_PERCENT_SHORTFALL)
        self.config.contiguity = self._coerce_rule_config(contiguity, self.config.contiguity, PenaltyWeights.CONTIGUITY)
        self.config.disorientation = self._coerce_rule_config(disorientation, self.config.disorientation, PenaltyWeights.DISORIENTATION)
        self.config.damtol = self._coerce_rule_config(damtol, self.config.damtol, PenaltyWeights.SURFACE_PROTECTION)
        self.config.staggering = self._coerce_rule_config(staggering, self.config.staggering, PenaltyWeights.DROP_STAGGER_PENALTY)
        
        self.config.covering = covering
        self.config.continuity = continuity
        self.config.blending = blending
        self.config.center_drop_enabled = center_drop
        
        return self
    
    # =========================================================================
    # HARD CONSTRAINT IMPLEMENTATIONS (Physical Rules)
    # =========================================================================
    
    def _add_covering_constraint(self) -> None:
        """
        (HARD) Enforce covering rules: No drops on surface plies.
        
        v5.0 UPDATE: Use panel-specific surface indices so user-defined
        thickness (t) owns its own top/bottom surfaces at [0] and [t-1].
        This prevents automatic locks on grid-row max_plies-1 for thinner
        panels, which previously conflicted with fully-defined thin overlays.
        """
        for p in range(self.n_panels):
            # Top surface (index 0) must always exist
            self.model.Add(self.X[p, 0] != Angle.DROP)
            bottom_idx = max(0, self.panel_thicknesses[p] - 1)
            # Bottom surface (panel-local) must always exist
            self.model.Add(self.X[p, bottom_idx] != Angle.DROP)
    
    def _add_damtol_constraint(self) -> None:
        """
        Damage tolerance: forbid 0° plies on outer surfaces.
        """
        cfg = self.config.damtol
        if not cfg.enabled:
            return
        
        for p in range(self.n_panels):
            bottom_idx = max(0, self.panel_thicknesses[p] - 1)
            surface_indices = {0, bottom_idx}
            
            for idx in surface_indices:
                if cfg.is_hard:
                    self.model.Add(self.X[p, idx] != Angle.DEG_0)
                else:
                    is_violated = self.model.NewBoolVar(f'damtol_violation_p{p}_i{idx}')
                    self.model.Add(self.X[p, idx] == Angle.DEG_0).OnlyEnforceIf(is_violated)
                    self.model.Add(self.X[p, idx] != Angle.DEG_0).OnlyEnforceIf(is_violated.Not())
                    
                    penalty = self.model.NewIntVar(0, cfg.weight, f'damtol_pen_p{p}_i{idx}')
                    self.model.Add(penalty == cfg.weight).OnlyEnforceIf(is_violated)
                    self.model.Add(penalty == 0).OnlyEnforceIf(is_violated.Not())
                    
                    self.damtol_penalties.append(penalty)
                    self.total_penalty_terms.append(penalty)
    
    def _add_continuity_constraint(self) -> None:
        """
        (HARD) Global ply continuity: No re-birth AND no angle mutation.
        
        THE IDENTITY CONSTRAINT FIX:
        When a ply exists in both panels, its angle MUST be identical.
        
        v3.1 FIX: Iterate over ALL indices (0 to max_plies-1), not just thinner_thickness.
        In the flexible drop model, a ply at ANY index could exist in the thinner panel.
        
        Constraints:
        1. Topological: E[thinner_panel, i] => E[thicker_panel, i]
           (If ply exists in thinner panel, it must exist in thicker panel)
        2. Identity: E[thinner_panel, i] => X[thicker_panel, i] == X[thinner_panel, i]
           (If ply exists in both, angles must match)
        """
        for p in range(self.n_panels - 1):
            # v3.1 FIX: Iterate over ALL ply indices, not just thinner_thickness
            for i in range(self.max_plies):
                # TOPOLOGICAL CONTINUITY: If ply exists in thinner panel, must exist in thicker
                self.model.AddImplication(self.E[p + 1, i], self.E[p, i])
                
                # IDENTITY CONSTRAINT: If ply exists in thinner panel, angles must match
                self.model.Add(
                    self.X[p, i] == self.X[p + 1, i]
                ).OnlyEnforceIf(self.E[p + 1, i])
    
    def _add_blending_constraint(self) -> None:
        """
        (HARD) Ply blending (shared ply model): Same angle across panels.
        """
        for p in range(self.n_panels - 1):
            min_thickness = min(self.panel_thicknesses[p], self.panel_thicknesses[p + 1])
            
            for i in range(min_thickness):
                self.model.Add(self.X[p, i] == self.X[p + 1, i])
    
    # =========================================================================
    # SOFT CONSTRAINT IMPLEMENTATIONS (Engineering Rules with Penalties)
    # =========================================================================
    
    def _add_symmetry_constraint_soft(self) -> None:
        """
        Symmetric layup constraint governed by RuleConfig (soft mode only).
        """
        cfg = self.config.symmetry
        if not cfg.enabled or cfg.is_hard:
            return
        
        for p in range(self.n_panels):
            mid = self.max_plies // 2
            
            for i in range(mid):
                mirror_idx = self.max_plies - 1 - i
                
                is_violated = self.model.NewBoolVar(f'sym_violation_p{p}_i{i}')
                
                self.model.Add(self.X[p, i] == self.X[p, mirror_idx]).OnlyEnforceIf(is_violated.Not())
                self.model.Add(self.X[p, i] != self.X[p, mirror_idx]).OnlyEnforceIf(is_violated)
                
                penalty = self.model.NewIntVar(0, cfg.weight, f'sym_pen_p{p}_i{i}')
                self.model.Add(penalty == 0).OnlyEnforceIf(is_violated.Not())
                self.model.Add(penalty == cfg.weight).OnlyEnforceIf(is_violated)
                
                self.symmetry_penalties.append(penalty)
                self.total_penalty_terms.append(penalty)

    def _add_strict_symmetry_constraint(self) -> None:
        """
        HARD geometric symmetry: enforce palindrome on the full ply grid.
        """
        cfg = self.config.symmetry
        if not (cfg.enabled and cfg.is_hard):
            return
        
        for p in range(self.n_panels):
            mid = self.max_plies // 2
            for i in range(mid):
                mirror_idx = self.max_plies - 1 - i
                if i == mirror_idx:
                    continue
                self.model.Add(self.X[p, i] == self.X[p, mirror_idx])
    
    def _add_balance_constraint_soft(self) -> None:
        """
        +45/-45 balance constraint with RuleConfig control.
        """
        cfg = self.config.balance
        if not cfg.enabled:
            return
        
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            
            plus45_count = sum(self.B[p, i, Angle.DEG_45] for i in range(thickness))
            minus45_count = sum(self.B[p, i, Angle.DEG_M45] for i in range(thickness))
            
            diff = self.model.NewIntVar(-thickness, thickness, f'bal_diff_p{p}')
            self.model.Add(diff == plus45_count - minus45_count)
            
            abs_diff = self.model.NewIntVar(0, thickness, f'bal_abs_p{p}')
            self.model.AddAbsEquality(abs_diff, diff)
            
            if cfg.is_hard:
                self.model.Add(diff == 0)
            else:
                is_violated = self.model.NewBoolVar(f'bal_violation_p{p}')
                self.model.Add(diff == 0).OnlyEnforceIf(is_violated.Not())
                self.model.Add(diff != 0).OnlyEnforceIf(is_violated)
                
                penalty = self.model.NewIntVar(0, thickness * cfg.weight, f'bal_pen_p{p}')
                self.model.Add(penalty == 0).OnlyEnforceIf(is_violated.Not())
                self.model.Add(penalty == abs_diff * cfg.weight).OnlyEnforceIf(is_violated)
                
                self.balance_penalties.append(penalty)
                self.total_penalty_terms.append(penalty)
    
    def _add_ten_percent_rule_soft(self) -> None:
        """
        Minimum 10% rule with RuleConfig control.
        """
        cfg = self.config.ten_percent_rule
        if not cfg.enabled:
            return
        
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            min_count = (thickness + 9) // 10
            
            for angle in VALID_ANGLES:
                count = sum(self.B[p, i, angle] for i in range(thickness))
                
                if cfg.is_hard:
                    self.model.Add(count >= min_count)
                else:
                    is_violated = self.model.NewBoolVar(f'ten_violation_p{p}_a{angle}')
                    self.model.Add(count >= min_count).OnlyEnforceIf(is_violated.Not())
                    self.model.Add(count < min_count).OnlyEnforceIf(is_violated)
                    
                    shortfall = self.model.NewIntVar(0, min_count, f'ten_short_p{p}_a{angle}')
                    diff_var = self.model.NewIntVar(-thickness, thickness, f'ten_diff_p{p}_a{angle}')
                    self.model.Add(diff_var == min_count - count)
                    self.model.AddMaxEquality(shortfall, [diff_var, 0])
                    self.model.Add(shortfall == 0).OnlyEnforceIf(is_violated.Not())
                    self.model.Add(shortfall >= 1).OnlyEnforceIf(is_violated)
                    
                    penalty = self.model.NewIntVar(0, min_count * cfg.weight, 
                                                   f'ten_pen_p{p}_a{angle}')
                    self.model.Add(penalty == 0).OnlyEnforceIf(is_violated.Not())
                    self.model.Add(penalty == shortfall * cfg.weight).OnlyEnforceIf(is_violated)
                    
                    self.ten_percent_penalties.append(penalty)
                    self.total_penalty_terms.append(penalty)
    
    def _add_contiguity_constraint_hard(self) -> None:
        """
        HARD contiguity using a linear automaton for O(N) propagation.
        """
        cfg = self.config.contiguity
        if not cfg.enabled or not cfg.is_hard:
            return
        
        max_consecutive = self.config.contiguity_max
        if max_consecutive <= 0:
            return
        
        angle_list = list(VALID_ANGLES)
        angle_index = {angle: idx for idx, angle in enumerate(angle_list)}
        start_state = 0
        
        def state_id(angle: int, count: int) -> int:
            return 1 + angle_index[angle] * max_consecutive + (count - 1)
        
        final_states = [start_state]
        transitions = []
        
        # Transitions from the start state
        transitions.append((start_state, Angle.DROP, start_state))
        for angle in angle_list:
            first_state = state_id(angle, 1)
            transitions.append((start_state, angle, first_state))
            final_states.append(first_state)
        
        # Transitions for each tracked state (angle, count)
        for angle in angle_list:
            for count in range(1, max_consecutive + 1):
                current_state = state_id(angle, count)
                if current_state not in final_states:
                    final_states.append(current_state)
                
                # Drop resets the counter
                transitions.append((current_state, Angle.DROP, start_state))
                
                # Same angle: increment until max; no transition beyond max enforces limit
                if count < max_consecutive:
                    transitions.append((current_state, angle, state_id(angle, count + 1)))
                
                # Angle change: reset count for new angle
                for other in angle_list:
                    if other == angle:
                        continue
                    transitions.append((current_state, other, state_id(other, 1)))
        
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            if thickness <= 1:
                continue
            sequence = [self.X[p, i] for i in range(thickness)]
            self.model.AddAutomaton(sequence, start_state, final_states, transitions)
    
    def _add_contiguity_constraint_soft(self) -> None:
        """
        Sliding window contiguity constraint with RuleConfig control.
        """
        cfg = self.config.contiguity
        if not cfg.enabled or cfg.is_hard:
            return
        
        max_consecutive = self.config.contiguity_max
        window_size = max_consecutive + 1
        
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            
            if thickness < window_size:
                continue
            
            for i in range(thickness - max_consecutive):
                for angle in VALID_ANGLES:
                    window_sum = sum(self.B[p, i + j, angle] for j in range(window_size))
                    
                    is_violated = self.model.NewBoolVar(f'contig_violation_p{p}_i{i}_a{angle}')
                    self.model.Add(window_sum <= max_consecutive).OnlyEnforceIf(is_violated.Not())
                    self.model.Add(window_sum >= max_consecutive + 1).OnlyEnforceIf(is_violated)
                    
                    penalty = self.model.NewIntVar(0, cfg.weight, 
                                                   f'contig_pen_p{p}_i{i}_a{angle}')
                    self.model.Add(penalty == cfg.weight).OnlyEnforceIf(is_violated)
                    self.model.Add(penalty == 0).OnlyEnforceIf(is_violated.Not())
                    
                    self.contiguity_penalties.append(penalty)
                    self.total_penalty_terms.append(penalty)
    
    def _add_contiguity_constraint(self) -> None:
        """Select contiguity engine based on hardness."""
        if self.config.contiguity.is_hard:
            self._add_contiguity_constraint_hard()
        else:
            self._add_contiguity_constraint_soft()
    
    def _add_disorientation_constraint_hard(self) -> None:
        """
        HARD disorientation using an allowed-pairs table for domain pruning.
        """
        cfg = self.config.disorientation
        if not cfg.enabled or not cfg.is_hard:
            return
        
        allowed_pairs: List[Tuple[int, int]] = []
        for a1 in ALL_ANGLES:
            for a2 in ALL_ANGLES:
                if a1 == Angle.DROP or a2 == Angle.DROP:
                    allowed_pairs.append((a1, a2))
                    continue
                v1, v2 = ANGLE_VALUES[a1], ANGLE_VALUES[a2]
                if abs(v1 - v2) <= self.config.disorientation_max:
                    allowed_pairs.append((a1, a2))
        
        for p in range(self.n_panels):
            thickness = self.panel_thicknesses[p]
            if thickness < 2:
                continue
            for i in range(thickness - 1):
                self.model.AddAllowedAssignments(
                    [self.X[p, i], self.X[p, i + 1]],
                    allowed_pairs,
                )
    
    def _add_disorientation_constraint_soft(self) -> None:
        """
        Disorientation constraint for bad angle transitions with RuleConfig control.
        """
        cfg = self.config.disorientation
        if not cfg.enabled or cfg.is_hard:
            return
        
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
                for (a1, a2) in bad_transitions:
                    is_bad = self.model.NewBoolVar(f'disor_p{p}_i{i}_{a1}_{a2}')
                    
                    self.model.AddBoolOr([
                        self.B[p, i, a1].Not(),
                        self.B[p, i + 1, a2].Not()
                    ]).OnlyEnforceIf(is_bad.Not())
                    self.model.AddBoolAnd([
                        self.B[p, i, a1],
                        self.B[p, i + 1, a2]
                    ]).OnlyEnforceIf(is_bad)
                    
                    penalty = self.model.NewIntVar(0, cfg.weight,
                                                   f'disor_pen_p{p}_i{i}_{a1}_{a2}')
                    self.model.Add(penalty == cfg.weight).OnlyEnforceIf(is_bad)
                    self.model.Add(penalty == 0).OnlyEnforceIf(is_bad.Not())
                    
                    self.disorientation_penalties.append(penalty)
                    self.total_penalty_terms.append(penalty)
    
    def _add_disorientation_constraint(self) -> None:
        """Select disorientation engine based on hardness."""
        if self.config.disorientation.is_hard:
            self._add_disorientation_constraint_hard()
        else:
            self._add_disorientation_constraint_soft()
    
    def _add_center_biased_drop_constraint(self) -> None:
        """
        (SOFT) Boeing/Airbus Standard: Center-Biased Ply Drops.
        
        v3.1 NOTE: This constraint is now handled by the drop strategy itself.
        For INTERNAL_SYMMETRIC, surface protection and center bias are built
        into _add_internal_symmetric_strategy() with much higher weights.
        
        This method is kept for backward compatibility but does nothing
        when a strategy is active (all strategies handle their own biasing).
        """
        # All drop strategies now handle their own location biasing
        # with much stronger weights than this legacy constraint
        pass
    
    def _add_staggering_preference(self) -> None:
        """
        (SOFT) Boeing/Airbus Standard: Drop Staggering (Slope Control).
        
        v3.1 FIX: Now works with flexible drop locations.
        Penalizes consecutive dropped plies (adjacent indices both dropped).
        
        NOTE: This is a WEAK preference (weight reduced) to not override
        the drop strategy. The strategy should primarily control WHERE drops go.
        """
        cfg = self.config.staggering
        if not cfg.enabled:
            return
        
        for p in range(1, self.n_panels):  # Skip Panel 0
            # For each adjacent pair of plies, penalize if BOTH are dropped
            for i in range(self.max_plies - 1):
                # Check if both ply i and ply i+1 are dropped in this panel
                dropped_i = self.model.NewBoolVar(f'stag_drop_p{p}_i{i}')
                dropped_i1 = self.model.NewBoolVar(f'stag_drop_p{p}_i{i+1}')
                
                self.model.Add(dropped_i == 1).OnlyEnforceIf(self.E[p, i].Not())
                self.model.Add(dropped_i == 0).OnlyEnforceIf(self.E[p, i])
                
                self.model.Add(dropped_i1 == 1).OnlyEnforceIf(self.E[p, i + 1].Not())
                self.model.Add(dropped_i1 == 0).OnlyEnforceIf(self.E[p, i + 1])
                
                # both_dropped = dropped_i AND dropped_i1
                both_dropped = self.model.NewBoolVar(f'stagger_both_p{p}_i{i}')
                self.model.AddBoolAnd([dropped_i, dropped_i1]).OnlyEnforceIf(both_dropped)
                self.model.AddBoolOr([dropped_i.Not(), dropped_i1.Not()]).OnlyEnforceIf(both_dropped.Not())
                
                if cfg.is_hard:
                    self.model.Add(both_dropped == 0)
                else:
                    # Apply staggering penalty (REDUCED to not override strategy)
                    penalty = self.model.NewIntVar(0, cfg.weight,
                                                   f'stagger_pen_p{p}_i{i}')
                    self.model.Add(penalty == cfg.weight).OnlyEnforceIf(both_dropped)
                    self.model.Add(penalty == 0).OnlyEnforceIf(both_dropped.Not())
                    
                    self.stagger_penalties.append(penalty)
                    self.total_penalty_terms.append(penalty)
    
    # =========================================================================
    # DROP STRATEGY IMPLEMENTATIONS
    # =========================================================================
    
    def _add_drop_strategy_constraints(self) -> None:
        """
        Add penalty constraints based on the selected drop strategy.
        
        This method implements the mathematical objectives for each strategy:
        
        1. INTERNAL_SYMMETRIC: Penalty += Weight * Distance_From_MidPlane
           - Center drops are cheap, surface drops are expensive
        
        2. DISTRIBUTED (v4.2 - Physics-Aware Master-Ply Blending with HARD Symmetric Pairs):
           - 1-in-4 Rule: Max 1 drop in any 5-ply window
           - Surface Protection: Outer 2 plies always protected
           - HARD Symmetric Pair Constraint: E[p, i] == E[p, mirror_i] (when symmetry=True)
           - Homogenized drops throughout thickness
        """
        if self.strategy == DropStrategy.INTERNAL_SYMMETRIC:
            self._add_internal_symmetric_strategy()
        elif self.strategy == DropStrategy.DISTRIBUTED:
            self._add_distributed_strategy_constraints()
    
    def _add_internal_symmetric_strategy(self) -> None:
        """
        INTERNAL_SYMMETRIC Strategy Implementation (v4.2 - HARD Symmetric Pairs).
        
        GOAL: Preserve outer surfaces by dropping internal (center) plies.
        
        v3.1 FIX: Two-part strategy:
        1. HARD SURFACE PROTECTION: Plies in surface zone (outer 15%) CANNOT be dropped
           - Uses extreme penalty (500,000) to make surface drops effectively forbidden
        2. CENTER BIAS: Drops near mid-plane have LOW penalty, away from mid-plane HIGH
        
        v4.2 FIX: Third part added:
        3. HARD SYMMETRIC PAIR DROPS: E[p, i] == E[p, mirror_i] when symmetry=True
           - Ensures active laminate remains symmetric after drops
           - CP-SAT finds drop locations satisfying symmetry requirement
        
        MATH for Center Bias:
          Penalty = Weight * |ply_index - mid_plane|
          → ply near center: low penalty (preferred drop location)
          → ply near surface: high penalty (avoid dropping)
        """
        mid_index = self.max_plies // 2
        weight = PenaltyWeights.STRATEGY_INTERNAL_CENTER
        surface_protection_weight = PenaltyWeights.SURFACE_PROTECTION
        
        # Calculate surface protection zone (outer ~15% on each side)
        surface_zone_size = max(2, self.max_plies // 5)  # At least 2 plies, ~20%
        
        for p in range(1, self.n_panels):  # Skip Panel 0 (Guide Laminate - all plies exist)
            # For each ply position, check if it's dropped in this panel
            for i in range(self.max_plies):
                # Create variable: is_dropped_here[p, i] = True if ply i is dropped at panel p
                # A ply is "dropped at panel p" if it existed in Panel 0 but not in Panel p
                is_dropped = self.model.NewBoolVar(f'dropped_p{p}_i{i}')
                
                # is_dropped = E[0, i] AND NOT E[p, i]
                # Since Panel 0 always has all plies (E[0,i]=1), this simplifies to NOT E[p, i]
                self.model.Add(is_dropped == 1).OnlyEnforceIf(self.E[p, i].Not())
                self.model.Add(is_dropped == 0).OnlyEnforceIf(self.E[p, i])
                
                # Calculate distance from mid-plane
                dist_from_mid = abs(i - mid_index)
                
                # =============================================================
                # PART 1: SURFACE PROTECTION (Effectively HARD constraint)
                # =============================================================
                # If ply is in surface zone, apply EXTREME penalty if dropped
                dist_from_surface = min(i, self.max_plies - 1 - i)
                
                if dist_from_surface < surface_zone_size:
                    # This ply is in the surface zone - FORBID dropping it
                    surface_penalty = self.model.NewIntVar(
                        0, surface_protection_weight, f'surface_prot_p{p}_i{i}'
                    )
                    self.model.Add(surface_penalty == surface_protection_weight).OnlyEnforceIf(is_dropped)
                    self.model.Add(surface_penalty == 0).OnlyEnforceIf(is_dropped.Not())
                    
                    self.strategy_penalties.append(surface_penalty)
                    self.total_penalty_terms.append(surface_penalty)
                
                # =============================================================
                # PART 2: CENTER BIAS (Soft preference)
                # =============================================================
                # Penalty proportional to distance from center
                # Plies near center: LOW penalty when dropped (good)
                # Plies far from center: HIGH penalty when dropped (avoid)
                # Quadratic growth pushes drops aggressively toward the mid-plane.
                center_penalty_amount = (
                    dist_from_mid * dist_from_mid * weight // max(1, mid_index)
                )
                
                if center_penalty_amount > 0:
                    center_penalty = self.model.NewIntVar(
                        0, center_penalty_amount, f'center_bias_p{p}_i{i}'
                    )
                    self.model.Add(center_penalty == center_penalty_amount).OnlyEnforceIf(is_dropped)
                    self.model.Add(center_penalty == 0).OnlyEnforceIf(is_dropped.Not())
                    
                    self.strategy_penalties.append(center_penalty)
                    self.total_penalty_terms.append(center_penalty)
            
            # =================================================================
            # PART 3: SYMMETRIC PAIR DROPPING (v4.2 - HARD CONSTRAINT)
            # =================================================================
            # v4.2 FIX: Add HARD constraint for symmetric pair drops.
            # If config.symmetry is True, enforce: E[p, i] == E[p, max_plies - 1 - i]
            # This ensures the active laminate remains symmetric after drops.
            
            if self.config.symmetry.enabled and self.config.symmetry.is_hard:
                for i in range(self.max_plies // 2):
                    mirror_i = self.max_plies - 1 - i
                    
                    # Skip if i == mirror_i (center ply in odd-sized laminate)
                    if i == mirror_i:
                        continue
                    
                    # HARD CONSTRAINT: E[p, i] == E[p, mirror_i]
                    self.model.Add(self.E[p, i] == self.E[p, mirror_i])
    
    def _add_distributed_strategy_constraints(self) -> None:
        """
        DISTRIBUTED Strategy Implementation (v4.2 - HARD Symmetric Pair Dropping).
        
        GOAL: Distribute drops throughout thickness to preserve Bending Stiffness (D*)
              ratios and prevent warpage, with PHYSICS-AWARE angle selection and
              HARD SYMMETRIC PAIR DROPPING to maintain laminate symmetry.
        
        v4.2 SYMMETRIC PAIR DROPPING (HARD CONSTRAINT!):
        ================================================
        ROOT CAUSE OF PREVIOUS BUG:
          Soft penalties (v5.0) allowed solver to violate symmetry if penalty was
          acceptable. This caused CHECK_SYMMETRY_ROBUST and CHECK_BALANCE to fail.
        
        FIX (v4.2):
          When config.symmetry=True, enforce HARD CONSTRAINT:
            model.Add(E[p, i] == E[p, max_plies - 1 - i])
          
          This means: If ply i exists, its mirror MUST also exist.
                      If ply i is dropped, its mirror MUST also be dropped.
          
          TRUST THE SOLVER: CP-SAT will find drop locations that satisfy BOTH
          the 1-in-4 spacing rule AND symmetric pair constraints.
        
        v4.1 PHYSICS-AWARE SELECTION LOGIC (Lamination Parameter Preservation):
        =======================================================================
        Based on Deep Research into Aerospace Composite Physics:
        
        1. PRIORITY HIERARCHY (Material Cost):
           - PROTECT 0°: Dropping 0° reduces Buckling Load (D11) most drastically → HIGH Cost
           - SACRIFICE 90°: Dropping 90° has least impact on primary load → LOW Cost
           - ±45° PAIRS: +45 and -45 handled by ASTRONOMICAL BALANCE constraint (1M)
        
        2. POSITION WEIGHTING:
           - Drops biased towards CENTER (Mid-plane) to preserve outer ply D*
        
        KEY CONSTRAINT - "1-in-4 Rule":
          At each panel INTERFACE (transition), drops must not be clustered.
          If Ply i is dropped at a panel interface, Plies i-2, i-1, i+1, i+2
          MUST NOT be dropped at the SAME interface.
        
        SURFACE PROTECTION:
          Outermost 2 plies on each surface are protected (cannot be dropped).
        
        IMPLEMENTATION STEPS:
        1. Create dropped_at_interface variables for each ply
        2. Apply Surface Protection (effectively HARD)
        3. Apply 1-in-4 Rule (Spacing Constraint)
        4. Apply Material Cost based on Guide Laminate angles
        5. Apply Position Weighting (Center Bias)
        6. v4.2 HARD CONSTRAINT: Enforce E[p, i] == E[p, mirror_i] if symmetry=True
        """
        spacing_penalty = PenaltyWeights.STRATEGY_DISTRIBUTED_SPACING
        surface_penalty = PenaltyWeights.STRATEGY_DISTRIBUTED_SURFACE
        gradient_penalty_weight = PenaltyWeights.STRATEGY_DISTRIBUTED_SURFACE_GRADIENT
        spacing_hard = self.config.staggering.is_hard
        
        # v4.1: Physics-aware material costs
        material_costs = {
            Angle.DEG_0: PenaltyWeights.MATERIAL_COST_0DEG,
            Angle.DEG_45: PenaltyWeights.MATERIAL_COST_45DEG,
            Angle.DEG_M45: PenaltyWeights.MATERIAL_COST_M45DEG,
            Angle.DEG_90: PenaltyWeights.MATERIAL_COST_90DEG,
        }
        position_bias = PenaltyWeights.POSITION_CENTER_BIAS
        
        # Surface protection zone: outer 2 plies on each side
        surface_zone_size = 2
        mid_index = self.max_plies // 2
        
        for p in range(1, self.n_panels):  # Skip Panel 0 (Guide Laminate - all plies exist)
            # =================================================================
            # STEP 1: Create "dropped_at_this_interface" variable for each ply
            # =================================================================
            # A ply is "dropped at interface p" if it exists in panel p-1 but not in panel p
            # This is DIFFERENT from "cumulative drops" - we only care about drops at THIS transition
            dropped_at_interface = {}
            
            for i in range(self.max_plies):
                # dropped_at_interface[i] = E[p-1, i] AND NOT E[p, i]
                dropped_here = self.model.NewBoolVar(f'dist_here_p{p}_i{i}')
                
                # Define: dropped_here = exists_in_prev AND NOT exists_in_current
                exists_prev = self.E[p - 1, i]
                exists_curr = self.E[p, i]
                
                # dropped_here = 1 iff exists_prev=1 AND exists_curr=0
                self.model.AddBoolAnd([exists_prev, exists_curr.Not()]).OnlyEnforceIf(dropped_here)
                self.model.AddBoolOr([exists_prev.Not(), exists_curr]).OnlyEnforceIf(dropped_here.Not())
                
                dropped_at_interface[i] = dropped_here
            
            # Also track cumulative drops for surface protection and material cost
            is_dropped_cumulative = {}
            for i in range(self.max_plies):
                is_dropped = self.model.NewBoolVar(f'dist_drop_p{p}_i{i}')
                self.model.Add(is_dropped == 1).OnlyEnforceIf(self.E[p, i].Not())
                self.model.Add(is_dropped == 0).OnlyEnforceIf(self.E[p, i])
                is_dropped_cumulative[i] = is_dropped
            
            # =================================================================
            # STEP 2: SURFACE PROTECTION (Effectively HARD constraint)
            # =================================================================
            # Outer 2 plies on each surface cannot be dropped (cumulative)
            for i in range(self.max_plies):
                dist_from_surface = min(i, self.max_plies - 1 - i)
                
                if dist_from_surface < surface_zone_size:
                    # This ply is in the surface zone - FORBID dropping it
                    surf_pen = self.model.NewIntVar(
                        0, surface_penalty, f'dist_surf_p{p}_i{i}'
                    )
                    self.model.Add(surf_pen == surface_penalty).OnlyEnforceIf(is_dropped_cumulative[i])
                    self.model.Add(surf_pen == 0).OnlyEnforceIf(is_dropped_cumulative[i].Not())
                    
                    self.strategy_penalties.append(surf_pen)
                    self.total_penalty_terms.append(surf_pen)
            
            # =================================================================
            # STEP 2B: SURFACE GRADIENT (Non-linear distance penalty)
            # =================================================================
            # Penalize drops more heavily as they approach the surface; quarter-depth
            # still carries high cost, center carries low/zero cost.
            gradient_span = max(1, mid_index)
            for i in range(self.max_plies):
                dist_from_surface = min(i, self.max_plies - 1 - i)
                scaled = gradient_span - dist_from_surface
                if scaled <= 0:
                    continue
                gradient_pen = (
                    gradient_penalty_weight * scaled * scaled // gradient_span
                )
                if gradient_pen > 0:
                    grad_var = self.model.NewIntVar(0, gradient_pen, f'dist_grad_p{p}_i{i}')
                    self.model.Add(grad_var == gradient_pen).OnlyEnforceIf(is_dropped_cumulative[i])
                    self.model.Add(grad_var == 0).OnlyEnforceIf(is_dropped_cumulative[i].Not())
                    self.strategy_penalties.append(grad_var)
                    self.total_penalty_terms.append(grad_var)
            
            # =================================================================
            # STEP 3: 1-IN-4 RULE (Spacing Constraint per Interface)
            # =================================================================
            # In any window of 5 consecutive plies, at most 1 drop AT THIS INTERFACE.
            # This is checked PER transition, not cumulative.
            #
            # For each center position i, check window [i-2, i-1, i, i+1, i+2]
            # Constraint: Sum(dropped_at_interface[j] for j in window) <= 1
            
            window_size = 5  # 1-in-4 rule means window of 5 plies
            half_window = window_size // 2  # 2
            
            # Process each valid window position (excluding edge cases)
            for center_i in range(half_window, self.max_plies - half_window):
                # Build the window of dropped_at_interface variables
                window_vars = []
                for offset in range(-half_window, half_window + 1):
                    j = center_i + offset
                    if 0 <= j < self.max_plies:
                        window_vars.append(dropped_at_interface[j])
                
                if len(window_vars) >= 3:  # Only add constraint if we have enough plies
                    # =========================================================
                    # CONSTRAINT: Limit to one drop in the window; hard or soft mode
                    # =========================================================
                    window_sum = self.model.NewIntVar(0, len(window_vars), f'dist_wsum_p{p}_c{center_i}')
                    self.model.Add(window_sum == sum(window_vars))
                    
                    if spacing_hard:
                        self.model.Add(window_sum <= 1)
                    else:
                        # Check if more than 1 drop (violation of 1-in-4 rule)
                        excess = self.model.NewIntVar(0, len(window_vars) - 1, f'dist_excess_p{p}_c{center_i}')
                        diff_var = self.model.NewIntVar(-1, len(window_vars), f'dist_diff_p{p}_c{center_i}')
                        self.model.Add(diff_var == window_sum - 1)
                        self.model.AddMaxEquality(excess, [diff_var, 0])
                        
                        # Apply penalty for each excess drop
                        # Use a scaled penalty to make 1-in-4 violations very expensive
                        pen = self.model.NewIntVar(0, spacing_penalty * (len(window_vars) - 1), 
                                                   f'dist_spacing_p{p}_c{center_i}')
                        self.model.Add(pen == excess * spacing_penalty)
                        
                        self.strategy_penalties.append(pen)
                        self.total_penalty_terms.append(pen)
            
            # Additional adjacency penalty: discourage back-to-back drops (spacing >= 2)
            for i in range(self.max_plies - 1):
                both_adjacent = self.model.NewBoolVar(f'adjacent_drop_p{p}_i{i}')
                self.model.AddBoolAnd([dropped_at_interface[i], dropped_at_interface[i + 1]]).OnlyEnforceIf(both_adjacent)
                self.model.AddBoolOr([dropped_at_interface[i].Not(), dropped_at_interface[i + 1].Not()]).OnlyEnforceIf(both_adjacent.Not())
                
                pen_adj = self.model.NewIntVar(0, spacing_penalty, f'adj_pen_p{p}_i{i}')
                self.model.Add(pen_adj == spacing_penalty).OnlyEnforceIf(both_adjacent)
                self.model.Add(pen_adj == 0).OnlyEnforceIf(both_adjacent.Not())
                self.strategy_penalties.append(pen_adj)
                self.total_penalty_terms.append(pen_adj)
            
            # =================================================================
            # STEP 4: MATERIAL COST (v4.1 Physics-Aware Selection)
            # =================================================================
            # Apply angle-based penalty: HIGH for 0° drops, LOW for 90° drops
            # This encourages the solver to sacrifice 90° first and protect 0°.
            #
            # MATH:
            #   Cost += MATERIAL_COST_θ * is_dropped[i] * is_angle_θ[i]
            #
            # Since we're using the Guide Laminate (Panel 0) angles, we use B[0, i, θ]
            # to detect the angle of each ply.
            
            for i in range(self.max_plies):
                for theta in VALID_ANGLES:
                    # Get material cost for this angle
                    mat_cost = material_costs.get(theta, 0)
                    
                    if mat_cost > 0:
                        # is_dropped_and_angle_θ = is_dropped_cumulative[i] AND B[0, i, θ]
                        is_dropped_theta = self.model.NewBoolVar(f'mat_p{p}_i{i}_a{theta}')
                        
                        # is_dropped_theta = 1 iff (ply is dropped) AND (angle in Guide is θ)
                        self.model.AddBoolAnd([
                            is_dropped_cumulative[i],
                            self.B[0, i, theta]
                        ]).OnlyEnforceIf(is_dropped_theta)
                        
                        self.model.AddBoolOr([
                            is_dropped_cumulative[i].Not(),
                            self.B[0, i, theta].Not()
                        ]).OnlyEnforceIf(is_dropped_theta.Not())
                        
                        # Apply material cost penalty
                        mat_pen = self.model.NewIntVar(0, mat_cost, f'mat_pen_p{p}_i{i}_a{theta}')
                        self.model.Add(mat_pen == mat_cost).OnlyEnforceIf(is_dropped_theta)
                        self.model.Add(mat_pen == 0).OnlyEnforceIf(is_dropped_theta.Not())
                        
                        self.strategy_penalties.append(mat_pen)
                        self.total_penalty_terms.append(mat_pen)
            
            # =================================================================
            # STEP 5: POSITION WEIGHTING (v4.1 Center Bias for D* Preservation)
            # =================================================================
            # Drops away from center have higher penalty to preserve outer ply
            # bending stiffness contribution.
            #
            # MATH:
            #   Cost += POSITION_BIAS * |ply_index - mid_plane| / max_dist * is_dropped
            #
            # Plies near surface (high distance from mid): HIGH position penalty
            # Plies near center (low distance from mid): LOW position penalty
            
            max_dist = mid_index  # Maximum distance from center
            
            for i in range(self.max_plies):
                dist_from_mid = abs(i - mid_index)
                
                # Scale position penalty: 0 at center, full at surface
                # Use integer math: penalty = position_bias * dist / max_dist
                if max_dist > 0:
                    scaled_position_cost = (position_bias * dist_from_mid) // max_dist
                else:
                    scaled_position_cost = 0
                
                if scaled_position_cost > 0:
                    pos_pen = self.model.NewIntVar(0, scaled_position_cost, f'pos_p{p}_i{i}')
                    self.model.Add(pos_pen == scaled_position_cost).OnlyEnforceIf(is_dropped_cumulative[i])
                    self.model.Add(pos_pen == 0).OnlyEnforceIf(is_dropped_cumulative[i].Not())
                    
                    self.strategy_penalties.append(pos_pen)
                    self.total_penalty_terms.append(pos_pen)
            
            # =================================================================
            # STEP 6: SYMMETRIC PAIR DROPPING (v4.2 - HARD CONSTRAINT)
            # =================================================================
            # v4.2 FIX: Changed from SOFT penalty to HARD constraint.
            # 
            # ROOT CAUSE OF PREVIOUS BUG:
            # Soft penalties allowed solver to violate symmetry if penalty was
            # acceptable relative to other costs. This caused CHECK_SYMMETRY_ROBUST
            # to fail because the active laminate was not symmetric.
            #
            # NEW LOGIC (HARD CONSTRAINT):
            # If config.symmetry is True, ENFORCE:
            #   E[p, i] == E[p, max_plies - 1 - i]
            # 
            # This means: If ply i exists, its mirror must also exist.
            #             If ply i is dropped, its mirror must also be dropped.
            #
            # TRUST THE SOLVER: If the 1-in-4 spacing rule makes it impossible
            # to drop symmetric pairs (e.g., they are too close), the solver
            # will find a different set of drops that satisfies both constraints.
            # CP-SAT is excellent at this kind of constraint satisfaction.
            
            if self.config.symmetry.enabled and self.config.symmetry.is_hard:
                for i in range(self.max_plies // 2):
                    mirror_i = self.max_plies - 1 - i
                    
                    if i == mirror_i:
                        continue
                    
                    self.model.Add(self.E[p, i] == self.E[p, mirror_i])
            
            # =================================================================
            # STEP 7: PRESERVE 0° COUNTS ACROSS TRANSITIONS (Physics bias)
            # =================================================================
            # Optional: can be disabled via config.preserve_zero_drops to allow
            # 0° drops in stress-test scenarios.
            if self.config.preserve_zero_drops:
                count_0_prev = sum(self.B[p - 1, i, Angle.DEG_0] for i in range(self.max_plies))
                count_0_curr = sum(self.B[p, i, Angle.DEG_0] for i in range(self.max_plies))
                diff_0 = self.model.NewIntVar(-self.max_plies, self.max_plies, f'diff0_p{p}')
                self.model.Add(diff_0 == count_0_prev - count_0_curr)
                self.model.Add(diff_0 == 0)
                
                # Additionally, do not allow dropping individual 0° plies (index-wise preservation)
                for i in range(self.max_plies):
                    self.model.Add(self.B[p - 1, i, Angle.DEG_0] <= self.B[p, i, Angle.DEG_0])
    
    # =========================================================================
    # OBJECTIVE FUNCTION
    # =========================================================================
    
    def _build_objective(self) -> None:
        """
        Build the weighted objective function.
        
        Minimize total penalty from soft constraint violations.
        """
        if self.total_penalty_terms:
            self.model.Minimize(sum(self.total_penalty_terms))
    
    # =========================================================================
    # CONSTRAINT AGGREGATION
    # =========================================================================
    
    def _add_all_constraints(self) -> None:
        """Add all configured constraints to the model."""
        
        if self._constraints_added:
            return
        
        self._auto_disable_symmetry_if_conflict()
        
        print("\n📋 Adding constraints...")
        print(f"   Strategy: {self.strategy.name}")
        print("   [HARD = Physical/User, SOFT = Engineering with Penalty]")
        
        # ----- HARD CONSTRAINTS (Physical Rules) -----
        if self.config.covering:
            self._add_covering_constraint()
            print("  ✓ [HARD] Covering constraint (no surface drops)")
        
        if self.config.damtol.enabled:
            self._add_damtol_constraint()
            mode = "HARD" if self.config.damtol.is_hard else "SOFT"
            print(f"  ✓ [{mode}] Damtol constraint (no 0° on surfaces, weight: {self.config.damtol.weight})")
        
        if self.config.continuity:
            self._add_continuity_constraint()
            print("  ✓ [HARD] Global continuity constraint (no re-birth + angle identity)")
        
        if self.config.blending:
            self._add_blending_constraint()
            print("  ✓ [HARD] Blending constraint (shared ply angles)")
        
        # ----- SOFT CONSTRAINTS (Engineering Rules with Penalties) -----
        if self.config.symmetry.enabled:
            if self.config.symmetry.is_hard:
                self._add_strict_symmetry_constraint()
            else:
                self._add_symmetry_constraint_soft()
            mode = "HARD" if self.config.symmetry.is_hard else "SOFT"
            print(f"  ✓ [{mode}] Symmetry constraint (weight: {self.config.symmetry.weight})")
        
        if self.config.balance.enabled:
            self._add_balance_constraint_soft()
            mode = "HARD" if self.config.balance.is_hard else "SOFT"
            print(f"  ✓ [{mode}] Balance constraint (weight: {self.config.balance.weight})")
        
        if self.config.ten_percent_rule.enabled:
            self._add_ten_percent_rule_soft()
            mode = "HARD" if self.config.ten_percent_rule.is_hard else "SOFT"
            print(f"  ✓ [{mode}] 10% rule constraint (weight: {self.config.ten_percent_rule.weight})")
        
        if self.config.contiguity.enabled:
            self._add_contiguity_constraint()
            mode = "HARD" if self.config.contiguity.is_hard else "SOFT"
            print(f"  ✓ [{mode}] Contiguity constraint (max {self.config.contiguity_max}, "
                  f"weight: {self.config.contiguity.weight})")
        
        if self.config.disorientation.enabled:
            self._add_disorientation_constraint()
            mode = "HARD" if self.config.disorientation.is_hard else "SOFT"
            print(f"  ✓ [{mode}] Disorientation constraint (max {self.config.disorientation_max}°, "
                  f"weight: {self.config.disorientation.weight})")
        
        if self.config.staggering.enabled:
            self._add_staggering_preference()
            mode = "HARD" if self.config.staggering.is_hard else "SOFT"
            print(f"  ✓ [{mode}] Staggering preference (weight: {self.config.staggering.weight})")
        
        if self.config.center_drop_enabled:
            self._add_center_biased_drop_constraint()
            if self.strategy == DropStrategy.INTERNAL_SYMMETRIC:
                print(f"  ✓ [SOFT] Center-biased drops (penalty: {self.config.center_drop_weight})")
        
        # ----- DROP STRATEGY CONSTRAINTS -----
        self._add_drop_strategy_constraints()
        print(f"  ✓ [SOFT] Drop Strategy: {self.strategy.name}")
        
        # Build the objective function
        self._build_objective()
        
        self._constraints_added = True

    def _auto_disable_symmetry_if_conflict(self) -> None:
        """Automatically disable symmetry if user locks + targets make it impossible."""
        if not self.config.symmetry.enabled:
            return
        
        # Build lock map per panel/angle
        lock_map: Dict[int, Dict[int, Set[int]]] = {}
        for lock in self.locks:
            panels_to_apply = range(lock.panel + 1) if self.config.continuity else [lock.panel]
            for p in panels_to_apply:
                lock_map.setdefault(p, {}).setdefault(lock.angle, set()).add(lock.ply_index)
        
        # Build exact target map per panel/angle
        target_map: Dict[int, Dict[int, int]] = {}
        for tgt in self.targets:
            if tgt.is_exact:
                target_map.setdefault(tgt.panel, {})[tgt.angle] = tgt.count
        
        for p in range(self.n_panels):
            if p not in target_map:
                continue
            thickness = self.panel_thicknesses[p]
            panel_targets = target_map[p]
            panel_locks = lock_map.get(p, {})
            
            for angle, count in panel_targets.items():
                locked_positions = panel_locks.get(angle, set())
                if len(locked_positions) != count:
                    continue  # still room to place symmetric partners
                
                # If all required plies of this angle are already locked and the
                # locks themselves are not symmetric, symmetry cannot be satisfied.
                symmetric_ok = True
                for idx in locked_positions:
                    mirror = thickness - 1 - idx
                    if mirror not in locked_positions:
                        symmetric_ok = False
                        break
                
                if not symmetric_ok:
                    self.config.symmetry.enabled = False
                    self._symmetry_auto_disabled = True
                    print(f"⚠ Symmetry auto-disabled for feasibility on panel {p} (locks exhaust target {ANGLE_DISPLAY.get(angle, angle)})")
                    return
    
    # =========================================================================
    # SOLVER
    # =========================================================================
    
    def solve(self, time_limit: Optional[float] = None) -> bool:
        """
        Solve the constraint satisfaction problem.
        
        Returns:
            True if a solution was found (OPTIMAL or FEASIBLE), False otherwise.
        """
        self._add_all_constraints()
        
        solver = cp_model.CpSolver()
        
        if time_limit is not None:
            solver.parameters.max_time_in_seconds = time_limit
        else:
            solver.parameters.max_time_in_seconds = self.config.time_limit_seconds
        
        solver.parameters.num_search_workers = self.config.num_workers
        
        if self.config.log_search_progress:
            solver.parameters.log_search_progress = True
        
        print(f"\n🔄 Starting CP-SAT solver (timeout: {solver.parameters.max_time_in_seconds}s)...")
        start_time = time.time()
        status = solver.Solve(self.model)
        self.solve_time = time.time() - start_time
        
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
            self.solution_matrix = np.full((self.n_panels, self.max_plies), Angle.DROP, dtype=int)
            
            # v3.1 FIX: Read ALL indices (0 to max_plies-1), not just 0 to thickness-1
            # In the flexible drop model, plies can exist at ANY index position
            for p in range(self.n_panels):
                for i in range(self.max_plies):  # Changed from panel_thicknesses[p]
                    self.solution_matrix[p, i] = solver.Value(self.X[p, i])
            
            try:
                self.fitness_score = int(solver.ObjectiveValue())
            except:
                self.fitness_score = 0
            
            print(f"   Total Penalty: {self.fitness_score}")
            
            self._calculate_penalty_breakdown(solver)
            self._validate_solution()
            
            return True
        else:
            self._diagnose_infeasibility()
            return False
    
    def _calculate_penalty_breakdown(self, solver: cp_model.CpSolver) -> None:
        """Calculate the breakdown of penalties by constraint type."""
        self.penalty_breakdown = {}
        
        self.penalty_breakdown['Disorientation'] = sum(solver.Value(p) for p in self.disorientation_penalties)
        self.penalty_breakdown['Contiguity'] = sum(solver.Value(p) for p in self.contiguity_penalties)
        self.penalty_breakdown['Balance'] = sum(solver.Value(p) for p in self.balance_penalties)
        self.penalty_breakdown['Symmetry'] = sum(solver.Value(p) for p in self.symmetry_penalties)
        self.penalty_breakdown['TenPercent'] = sum(solver.Value(p) for p in self.ten_percent_penalties)
        self.penalty_breakdown['Damtol'] = sum(solver.Value(p) for p in self.damtol_penalties)
        self.penalty_breakdown['CenterDrop'] = sum(solver.Value(p) for p in self.center_drop_penalties)
        self.penalty_breakdown['Stagger'] = sum(solver.Value(p) for p in self.stagger_penalties)
        self.penalty_breakdown['DropStrategy'] = sum(solver.Value(p) for p in self.strategy_penalties)
    
    # =========================================================================
    # SOLUTION VALIDATION
    # =========================================================================
    
    def _validate_solution(self) -> None:
        """Validate the solution against all constraints and report violations."""
        self.violations = []
        
        if self.solution_matrix is None:
            self.violations.append("No solution matrix available")
            return
        
        # Check symmetry (SOFT)
        if self.config.symmetry.enabled:
            for p in range(self.n_panels):
                for i in range(self.max_plies // 2):
                    mirror = self.max_plies - 1 - i
                    if self.solution_matrix[p, i] != self.solution_matrix[p, mirror]:
                        self.violations.append(
                            f"[SOFT] Symmetry violation: Panel {p}, Ply {i} ({ANGLE_DISPLAY[self.solution_matrix[p,i]]}) "
                            f"!= Ply {mirror} ({ANGLE_DISPLAY[self.solution_matrix[p,mirror]]})"
                        )
        
        # Check balance (SOFT)
        if self.config.balance.enabled:
            for p in range(self.n_panels):
                thickness = self.panel_thicknesses[p]
                row = self.solution_matrix[p, :thickness]
                plus45 = np.sum(row == Angle.DEG_45)
                minus45 = np.sum(row == Angle.DEG_M45)
                if plus45 != minus45:
                    self.violations.append(
                        f"[SOFT] Balance violation: Panel {p} has {plus45} +45° and {minus45} -45°"
                    )
        
        # Check covering (HARD)
        if self.config.covering:
            for p in range(self.n_panels):
                thickness = self.panel_thicknesses[p]
                if self.solution_matrix[p, 0] == Angle.DROP:
                    self.violations.append(f"[HARD] Covering violation: Panel {p}, Ply 0 is DROP")
                if self.solution_matrix[p, thickness - 1] == Angle.DROP:
                    self.violations.append(f"[HARD] Covering violation: Panel {p}, Ply {thickness-1} is DROP")
        
        # Check damtol (0° on surfaces)
        if self.config.damtol.enabled:
            for p in range(self.n_panels):
                thickness = self.panel_thicknesses[p]
                bottom_idx = max(0, thickness - 1)
                for idx in {0, bottom_idx}:
                    if self.solution_matrix[p, idx] == Angle.DEG_0:
                        label = "HARD" if self.config.damtol.is_hard else "SOFT"
                        self.violations.append(
                            f"[{label}] Damtol violation: Panel {p}, Ply {idx} is 0° on surface"
                        )
        
        # Check contiguity (SOFT)
        if self.config.contiguity.enabled:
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
        
        # Check disorientation (SOFT)
        if self.config.disorientation.enabled:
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
        
        # Check continuity (HARD)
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
    
    def _diagnose_infeasibility(self) -> None:
        """Provide diagnostic information when the model is infeasible."""
        print("\n" + "="*60)
        print("⚠️  INFEASIBILITY DIAGNOSIS")
        print("="*60)
        print("\nThe constraints appear to be conflicting. Common causes:")
        print()
        print("1. USER LOCKS + PHYSICAL CONFLICT")
        print("2. TARGETS + BLENDING CONFLICT")
        print("3. CONTINUITY CONFLICT (Re-birth)")
        print("4. IMPOSSIBLE TARGET COUNTS")
    
    # =========================================================================
    # OUTPUT METHODS
    # =========================================================================
    
    def get_solution_dataframe(self) -> pd.DataFrame:
        """Get the solution as a pandas DataFrame."""
        if self.solution_matrix is None:
            return pd.DataFrame()
        
        display_matrix = np.empty((self.n_panels, self.max_plies), dtype=object)
        for p in range(self.n_panels):
            for i in range(self.max_plies):
                display_matrix[p, i] = ANGLE_DISPLAY.get(
                    self.solution_matrix[p, i], 'ERR'
                )
        
        row_labels = [
            f"Panel {p} (t={self.panel_thicknesses[p]})" 
            for p in range(self.n_panels)
        ]
        col_labels = [f"Ply {i}" for i in range(self.max_plies)]
        
        return pd.DataFrame(display_matrix, index=row_labels, columns=col_labels)
    
    def get_angle_statistics(self) -> Dict[int, Dict[str, int]]:
        """Get angle distribution statistics for each panel."""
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
    
    def get_drop_indices(self, panel: int) -> List[int]:
        """
        Get the ply indices that are dropped in a specific panel.
        
        v3.1 FIX: Now dynamically detects dropped plies from solution matrix
        rather than assuming fixed index ranges.
        
        Args:
            panel: Panel index (0 = thickest/Guide Laminate)
        
        Returns:
            List of ply indices that are DROP in this panel but exist
            in the Guide Laminate (Panel 0). For Panel 0, returns empty list.
        """
        if self.solution_matrix is None or panel == 0:
            return []
        
        if panel >= self.n_panels:
            return []
        
        # v3.1: Dynamically find dropped plies
        # A ply is "dropped" if it exists in Panel 0 but is DROP in this panel
        dropped_indices = []
        for i in range(self.max_plies):
            # Check if ply exists in Guide Laminate (Panel 0)
            if self.solution_matrix[0, i] != Angle.DROP:
                # Check if ply is dropped in this panel
                if self.solution_matrix[panel, i] == Angle.DROP:
                    dropped_indices.append(i)
        
        return sorted(dropped_indices)
    
    def get_dropped_angles(self, panel: int) -> Dict[int, int]:
        """
        Get the angles of dropped plies for a specific panel transition.
        
        Args:
            panel: Target panel index (drops are from panel-1 to panel)
        
        Returns:
            Dictionary mapping ply index to angle code (from Guide Laminate)
        """
        if self.solution_matrix is None or panel <= 0:
            return {}
        
        drop_indices = self.get_drop_indices(panel)
        dropped_angles = {}
        
        guide_panel = 0  # Guide Laminate
        for i in drop_indices:
            if i < self.panel_thicknesses[guide_panel]:
                dropped_angles[i] = self.solution_matrix[guide_panel, i]
        
        return dropped_angles
    
    def export_to_excel(
        self,
        filename: str = "sst_solution.xlsx",
        scenario_description: Optional[List[str]] = None,
    ) -> bool:
        """
        Export the solution to a color-coded Excel file for visualization.
        
        Color Coding (Industry Standard):
        - 0°   = GREEN   (fiber direction along load path)
        - 90°  = BLUE    (transverse fibers)
        - +45° = YELLOW  (positive shear)
        - -45° = RED     (negative shear)  
        - DROP = GRAY    (ply dropped)

        Args:
            filename: Destination Excel filename.
            scenario_description: Optional list of strings describing the scenario
                                  expectations to embed in a dedicated sheet.
        """
        return export_solution_to_excel(
            self, filename=filename, scenario_description=scenario_description
        )
    
    def get_drop_locations(self) -> Dict[int, List[int]]:
        """
        Get the ply indices where drops occur for each panel.
        
        v3.1 FIX: Now uses dynamic detection from solution matrix.
        """
        if self.solution_matrix is None:
            return {}
        
        drops = {}
        for p in range(1, self.n_panels):
            drops[p] = self.get_drop_indices(p)
        
        return drops
    
    def get_drops_at_interface(self, panel: int) -> List[int]:
        """
        Get ply indices dropped at a specific panel interface (transition).
        
        v4.0: This returns plies dropped at the transition from panel-1 to panel,
        NOT cumulative drops from the Guide Laminate.
        
        A ply is "dropped at interface" if it exists in panel-1 but not in panel.
        
        Args:
            panel: Target panel index (interface is from panel-1 to panel)
        
        Returns:
            List of ply indices dropped at THIS interface only.
            For Panel 1, this is equivalent to get_drop_indices(1).
        """
        if self.solution_matrix is None or panel <= 0:
            return []
        
        if panel >= self.n_panels:
            return []
        
        dropped_at_interface = []
        for i in range(self.max_plies):
            # Check if ply exists in previous panel but not in current
            exists_in_prev = self.solution_matrix[panel - 1, i] != Angle.DROP
            exists_in_curr = self.solution_matrix[panel, i] != Angle.DROP
            
            if exists_in_prev and not exists_in_curr:
                dropped_at_interface.append(i)
        
        return sorted(dropped_at_interface)
    
    def print_report(self) -> None:
        """Print a comprehensive solution report to stdout."""
        
        print("\n" + "="*70)
        print("       COMPOSITE STACKING SEQUENCE - SOLUTION REPORT")
        print(f"       [Golden File v4.1 - {self.strategy.name} Strategy]")
        print("="*70)
        
        # Status section
        print(f"\n{'─'*70}")
        print("│ SOLVER STATUS")
        print(f"{'─'*70}")
        print(f"│ Strategy:      {self.strategy.name}")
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
        
        # Drop indices for each panel
        print(f"\n{'─'*70}")
        print("│ DROP ANALYSIS")
        print(f"{'─'*70}")
        for p in range(1, self.n_panels):
            drops = self.get_drop_indices(p)
            dropped_angles = self.get_dropped_angles(p)
            angle_summary = {}
            for idx, angle in dropped_angles.items():
                angle_name = ANGLE_DISPLAY.get(angle, '?')
                angle_summary[angle_name] = angle_summary.get(angle_name, 0) + 1
            
            print(f"│ Panel {p} drops: {drops}")
            if angle_summary:
                summary_str = ", ".join([f"{k}: {v}" for k, v in angle_summary.items()])
                print(f"│   Dropped angles: {summary_str}")
        
        # Solution matrix
        if self.solution_matrix is not None:
            print(f"\n{'─'*70}")
            print("│ SOLUTION MATRIX (first 20 plies)")
            print(f"{'─'*70}")
            df = self.get_solution_dataframe()
            # Show first 20 columns for readability
            display_cols = min(20, self.max_plies)
            print(df.iloc[:, :display_cols].to_string())
            
            if self.max_plies > 20:
                print(f"│ ... ({self.max_plies - 20} more plies)")
        
        print(f"\n{'='*70}\n")

    # =========================================================================
    # VALIDATION ENTRY POINT
    # =========================================================================
    def validate(self, verbose: bool = False, enforce_disorientation: bool = True):
        """
        Run the consolidated SSTValidator against the current solution.
        
        Args:
            verbose: Print a human-readable validation report.
            enforce_disorientation: Whether to flag disorientation transitions.
        
        Returns:
            ValidationReport instance.
        """
        validator = SSTValidator(verbose=verbose, enforce_disorientation=enforce_disorientation)
        return validator.validate(self)


# =============================================================================
# CONVENIENCE FUNCTIONS FOR MAIN DEMO
# =============================================================================

def run_strategy_demo(
    panel_thicknesses: List[int],
    strategy: DropStrategy,
    output_filename: str,
    time_limit: float = 120.0
) -> Optional[CompositeOptimizer]:
    """
    Run a complete optimization demo with a specific strategy.
    
    Args:
        panel_thicknesses: List of ply counts per panel
        strategy: Drop strategy to use
        output_filename: Excel output filename
        time_limit: Solver time limit in seconds
    
    Returns:
        The optimizer instance (or None if failed)
    """
    print("\n" + "█" * 75)
    print(f"█  STRATEGY: {strategy.name}")
    print("█" * 75)
    
    optimizer = CompositeOptimizer(panel_thicknesses, strategy=strategy)
    
    optimizer.add_rules(
        symmetry=True,
        balance=True,
        covering=True,
        continuity=True,
        blending=False,     # OFF for variable thickness
        ten_percent_rule=True,
        contiguity=True,
        disorientation=True,
        staggering=True,
        center_drop=True
    )
    
    success = optimizer.solve(time_limit=time_limit)
    
    if success:
        optimizer.export_to_excel(output_filename)
        optimizer.print_report()
        return optimizer
    else:
        print(f"\n❌ Optimization failed for {strategy.name}")
        return None


# =============================================================================
# MAIN EXECUTION BLOCK
# =============================================================================

if __name__ == "__main__":
    print("="*70)
    print("  Boeing-Standard Multi-Panel Composite Stacking Sequence Generator")
    print("  THE GOLDEN FILE - v6.0.0")
    print("  Symmetric Distributed (HARD Symmetric Pair Drops + Integrated Validator)")
    print("="*70)
    
    # Demo: 3-panel setup
    panel_thicknesses = [40, 32, 24]
    
    print(f"\nDemo Configuration:")
    print(f"  Panels: {len(panel_thicknesses)}")
    print(f"  Thicknesses: {panel_thicknesses}")
    
    # Run INTERNAL_SYMMETRIC strategy
    optimizer = run_strategy_demo(
        panel_thicknesses,
        DropStrategy.INTERNAL_SYMMETRIC,
        "sst_internal_symmetric.xlsx"
    )
    
    if optimizer:
        print("\n📊 Demo completed successfully!")
        print("   Run main_demo.py for full strategy comparison.")


# Backwards compatibility alias
CompositeStackingGenerator = CompositeOptimizer
