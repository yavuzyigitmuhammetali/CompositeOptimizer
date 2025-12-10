"""Skeleton Stacking Sequence Table (SST) engine built on OR-Tools CP-SAT.

This module implements the guide-based blending approach with a master sequence,
per-panel activation grid, and optional hard symmetry through variable aliasing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil
from typing import Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

# Allowed angle values mapped by index. IntVars hold the index 0..3.
ANGLE_VALUES = [0, 90, 45, -45]
ANGLE_TO_INDEX = {deg: idx for idx, deg in enumerate(ANGLE_VALUES)}
DROP_VAL = len(ANGLE_VALUES)  # 4 marks an inactive ply position


@dataclass
class SSTInputData:
    """Container for SST input configuration."""

    panel_thicknesses: List[int]
    fixed_cells: Dict[Tuple[int, int], int] = field(default_factory=dict)
    target_counts: Dict[int, Dict[int, int]] = field(default_factory=dict)
    rules_config: Dict[str, bool] = field(default_factory=dict)

    @property
    def master_length(self) -> int:
        return max(self.panel_thicknesses) if self.panel_thicknesses else 0

    @property
    def num_panels(self) -> int:
        return len(self.panel_thicknesses)


class SSTModelBuilder:
    def __init__(self, input_data: SSTInputData) -> None:
        self.data = input_data
        self.model = cp_model.CpModel()
        self.master_angles: List[cp_model.IntVar] = []
        self.is_active: List[List[cp_model.IntVar]] = []
        self.ply_angle_in_panel: List[List[cp_model.IntVar]] = []
        self._angle_is_cache: Dict[Tuple[int, int, int], cp_model.BoolVar] = {}
        self._master_is_cache: Dict[int, cp_model.BoolVar] = {}
        self.cost_terms: List[cp_model.LinearExpr] = []
        self.drop_flags: List[List[cp_model.BoolVar]] = []
        self.last_status: Optional[int] = None
        self.symmetry_hard: bool = False
        self.total_cost_expr: Optional[cp_model.LinearExpr] = None

    def create_variables(self) -> None:
        """Create master sequence, activation grid, and mapped ply angles."""
        master_len = self.data.master_length
        self.symmetry_hard = self.data.rules_config.get("symmetry_is_hard", False)

        # Master sequence with optional hard symmetry aliasing.
        self.master_angles = [None] * master_len  # type: ignore[list-item]
        for k in range(master_len):
            mirror = master_len - 1 - k
            if self.symmetry_hard and k > mirror:
                self.master_angles[k] = self.master_angles[mirror]
                continue

            var = self.model.NewIntVar(0, len(ANGLE_VALUES) - 1, f"master_angle_{k}")
            self.master_angles[k] = var

        # Activation grid and per-panel ply angles.
        self.is_active = []
        self.ply_angle_in_panel = []
        for p_idx, thickness in enumerate(self.data.panel_thicknesses):
            panel_active = []
            panel_angles = []
            for k in range(master_len):
                active = self.model.NewBoolVar(f"is_active_p{p_idx}_k{k}")
                panel_active.append(active)

                angle_var = self.model.NewIntVar(
                    0, DROP_VAL, f"ply_angle_p{p_idx}_k{k}"
                )
                panel_angles.append(angle_var)

                # If active, ply angle mirrors master; otherwise set to DROP_VAL.
                self.model.Add(angle_var == self.master_angles[k]).OnlyEnforceIf(active)
                self.model.Add(angle_var == DROP_VAL).OnlyEnforceIf(active.Not())

            self.is_active.append(panel_active)
            self.ply_angle_in_panel.append(panel_angles)

        # Each panel must activate exactly its thickness worth of positions.
        for p_idx, thickness in enumerate(self.data.panel_thicknesses):
            self.model.Add(sum(self.is_active[p_idx]) == thickness)

    def add_continuity_constraints(self) -> None:
        """Enforce continuity (subset) between adjacent panels."""
        master_len = self.data.master_length
        num_panels = self.data.num_panels

        # Symmetric drop rule: activation must mirror about the mid-plane.
        if self.symmetry_hard:
            for p in range(num_panels):
                for k in range(master_len // 2):
                    mirror = master_len - 1 - k
                    self.model.Add(self.is_active[p][k] == self.is_active[p][mirror])

        for k in range(master_len):
            for p in range(num_panels - 1):
                # If a ply is active in a thinner (downstream) panel, it must be active in the thicker neighbor.
                self.model.AddImplication(self.is_active[p + 1][k], self.is_active[p][k])

    def add_user_constraints(self) -> None:
        """Apply fixed cell constraints from input_data."""
        for (panel_idx, ply_idx), angle_deg in self.data.fixed_cells.items():
            if panel_idx >= self.data.num_panels or ply_idx >= self.data.master_length:
                raise ValueError(f"Fixed cell ({panel_idx}, {ply_idx}) is out of bounds.")
            if angle_deg not in ANGLE_TO_INDEX:
                raise ValueError(f"Angle {angle_deg} is not supported.")

            angle_idx = ANGLE_TO_INDEX[angle_deg]
            self.model.Add(self.is_active[panel_idx][ply_idx] == 1)
            # Forces mapped angle, which in turn pins the shared master angle.
            self.model.Add(self.ply_angle_in_panel[panel_idx][ply_idx] == angle_idx)

    def _angle_is(self, panel: int, ply: int, angle_idx: int) -> cp_model.BoolVar:
        """Return a BoolVar that is true iff ply_angle_in_panel == angle_idx."""
        key = (panel, ply, angle_idx)
        if key in self._angle_is_cache:
            return self._angle_is_cache[key]

        var = self.model.NewBoolVar(f"is_angle{angle_idx}_p{panel}_k{ply}")
        self.model.Add(self.ply_angle_in_panel[panel][ply] == angle_idx).OnlyEnforceIf(var)
        self.model.Add(self.ply_angle_in_panel[panel][ply] != angle_idx).OnlyEnforceIf(var.Not())
        self._angle_is_cache[key] = var
        return var

    def _master_angle_is(self, ply: int, angle_idx: int) -> cp_model.BoolVar:
        """Return BoolVar indicating master angle equals angle_idx."""
        key = (ply, angle_idx)
        if key in self._master_is_cache:
            return self._master_is_cache[key]

        var = self.model.NewBoolVar(f"master_is_angle{angle_idx}_k{ply}")
        self.model.Add(self.master_angles[ply] == angle_idx).OnlyEnforceIf(var)
        self.model.Add(self.master_angles[ply] != angle_idx).OnlyEnforceIf(var.Not())
        self._master_is_cache[key] = var
        return var

    def add_design_rules(self) -> None:
        """Add Balance (Rule 2), Orientation percentages (Rule 3), Grouping (Rule 6)."""
        rc = self.data.rules_config
        master_len = self.data.master_length

        # Rule 3: Orientation percentages (10% rule).
        orientation_hard = rc.get("orientation_is_hard", True)
        orientation_weight = rc.get("orientation_weight")
        for p_idx, thickness in enumerate(self.data.panel_thicknesses):
            min_target = ceil(0.10 * thickness)
            max_target = ceil(0.70 * thickness)
            for angle_idx in range(len(ANGLE_VALUES)):
                count = sum(self._angle_is(p_idx, k, angle_idx) for k in range(master_len))
                if orientation_hard:
                    self.model.Add(count >= min_target)
                    self.model.Add(count <= max_target)
                elif orientation_weight is not None:
                    # Penalize shortfall below min_target.
                    deficit = self.model.NewIntVar(
                        0, master_len, f"orient_deficit_p{p_idx}_a{angle_idx}"
                    )
                    self.model.Add(count + deficit >= min_target)
                    self.cost_terms.append(orientation_weight * deficit)

        # Rule 2: Balance (45 vs -45).
        balance_hard = rc.get("balance_is_hard", False)
        balance_weight = rc.get("balance_weight")
        for p_idx in range(self.data.num_panels):
            count_45 = sum(self._angle_is(p_idx, k, ANGLE_TO_INDEX[45]) for k in range(master_len))
            count_m45 = sum(self._angle_is(p_idx, k, ANGLE_TO_INDEX[-45]) for k in range(master_len))
            if balance_hard:
                self.model.Add(count_45 == count_m45)
            elif balance_weight is not None:
                delta = self.model.NewIntVar(
                    -master_len, master_len, f"balance_delta_p{p_idx}"
                )
                abs_delta = self.model.NewIntVar(0, master_len, f"balance_abs_p{p_idx}")
                self.model.Add(delta == count_45 - count_m45)
                self.model.AddAbsEquality(abs_delta, delta)
                self.cost_terms.append(balance_weight * abs_delta)

        # Rule 6: Grouping (contiguity).
        grouping_limit = rc.get("grouping_limit", 3)
        grouping_hard = rc.get("grouping_is_hard", True)
        grouping_weight = rc.get("grouping_weight")
        window = grouping_limit + 1

        if window <= master_len:
            for p_idx in range(self.data.num_panels):
                for start in range(0, master_len - window + 1):
                    indices = range(start, start + window)
                    for angle_idx in range(len(ANGLE_VALUES)):  # ignore DROP_VAL
                        count = sum(self._angle_is(p_idx, k, angle_idx) for k in indices)
                        if grouping_hard:
                            self.model.Add(count <= grouping_limit)
                        elif grouping_weight is not None:
                            exceed = self.model.NewIntVar(
                                0, window, f"group_exceed_p{p_idx}_s{start}_a{angle_idx}"
                            )
                            self.model.Add(count - grouping_limit <= exceed)
                            self.model.Add(exceed >= 0)
                            self.cost_terms.append(grouping_weight * exceed)

        # Target counts per panel (exact targets).
        targets_are_hard = rc.get("targets_are_hard", True)
        targets_weight = rc.get("targets_weight")
        for p_idx, angle_targets in self.data.target_counts.items():
            if p_idx >= self.data.num_panels:
                raise ValueError(f"Target counts specify panel {p_idx} beyond available panels.")
            for angle_deg, target in angle_targets.items():
                if angle_deg not in ANGLE_TO_INDEX:
                    raise ValueError(f"Angle {angle_deg} is not supported in target counts.")
                angle_idx = ANGLE_TO_INDEX[angle_deg]
                count = sum(self._angle_is(p_idx, k, angle_idx) for k in range(master_len))
                if targets_are_hard:
                    self.model.Add(count == target)
                elif targets_weight is not None:
                    delta = self.model.NewIntVar(
                        -master_len, master_len, f"target_delta_p{p_idx}_a{angle_idx}"
                    )
                    abs_delta = self.model.NewIntVar(0, master_len, f"target_abs_p{p_idx}_a{angle_idx}")
                    self.model.Add(delta == count - target)
                    self.model.AddAbsEquality(abs_delta, delta)
                    self.cost_terms.append(targets_weight * abs_delta)

    def add_advanced_rules(self) -> None:
        """Add External plies (Rule 4) and Distribution (Rule 5)."""
        rc = self.data.rules_config
        master_len = self.data.master_length

        # Rule 4: External ply must be +/-45.
        external_hard = rc.get("external_is_hard", False)
        external_weight = rc.get("external_weight")
        if master_len > 0:
            is_45 = self._master_angle_is(0, ANGLE_TO_INDEX[45])
            is_m45 = self._master_angle_is(0, ANGLE_TO_INDEX[-45])
            if external_hard:
                self.model.AddBoolOr([is_45, is_m45])
            elif external_weight is not None:
                violation = self.model.NewBoolVar("external_violation")
                # violation == 1 when neither 45 nor -45.
                self.model.AddBoolOr([is_45, is_m45, violation])
                self.model.AddImplication(violation, is_45.Not())
                self.model.AddImplication(violation, is_m45.Not())
                self.cost_terms.append(external_weight * violation)

        # Rule 5: Distribution (homogeneity) on master sequence.
        distribution_hard = rc.get("distribution_is_hard", False)
        d_max = rc.get("distribution_d_max")
        if distribution_hard and d_max and d_max > 0 and d_max <= master_len:
            window = d_max
            for angle_idx in range(len(ANGLE_VALUES)):
                for start in range(0, master_len - window + 1):
                    indices = range(start, start + window)
                    count = sum(self._master_angle_is(k, angle_idx) for k in indices)
                    self.model.Add(count >= 1)

    def add_drop_rules(self) -> None:
        """Enforce drop-off staggering: no adjacent drops at same panel step."""
        master_len = self.data.master_length
        num_panels = self.data.num_panels
        if num_panels < 2 or master_len < 2:
            return

        # Build drop flags between panel p and p+1.
        self.drop_flags = []
        for p in range(num_panels - 1):
            row = []
            for k in range(master_len):
                drop = self.model.NewBoolVar(f"drop_p{p}_k{k}")
                # drop == is_active[p][k] * (1 - is_active[p+1][k])
                self.model.Add(drop <= self.is_active[p][k])
                self.model.Add(drop + self.is_active[p + 1][k] <= 1)
                self.model.Add(drop >= self.is_active[p][k] - self.is_active[p + 1][k])
                row.append(drop)
            self.drop_flags.append(row)

        # Adjacent drops at the same step are disallowed (staggering).
        for p in range(num_panels - 1):
            for k in range(master_len - 1):
                mirror = master_len - 1 - k
                if self.symmetry_hard and k + 1 == mirror:
                    # Allow center symmetric pair to drop together.
                    continue
                self.model.Add(self.drop_flags[p][k] + self.drop_flags[p][k + 1] <= 1)

    def solve(self) -> cp_model.CpSolver:
        """Solve the CP-SAT model and return the solver with the solution."""
        if self.cost_terms:
            self.total_cost_expr = cp_model.LinearExpr.Sum(self.cost_terms)
            self.model.Minimize(self.total_cost_expr)

        solver = cp_model.CpSolver()
        status = solver.Solve(self.model)
        self.last_status = status

        status_name = solver.StatusName(status)
        print(f"SST solve status: {status_name}")
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            print("No feasible solution found.")
            return solver

        return solver

    def format_solution_grid(self, solver: cp_model.CpSolver) -> List[List[str]]:
        """Return a human-readable grid of angles per panel."""
        grid: List[List[str]] = []
        for p_idx in range(self.data.num_panels):
            row: List[str] = []
            for k in range(self.data.master_length):
                val = solver.Value(self.ply_angle_in_panel[p_idx][k])
                if val == DROP_VAL:
                    row.append("-")
                else:
                    row.append(str(ANGLE_VALUES[val]))
            grid.append(row)
        return grid
