"""Skeleton Stacking Sequence Table (SST) engine built on OR-Tools CP-SAT.

This module implements the guide-based blending approach with a master sequence,
per-panel activation grid, and optional hard symmetry through variable aliasing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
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
        self.last_status: Optional[int] = None
        self.symmetry_hard: bool = False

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

    def solve(self) -> cp_model.CpSolver:
        """Solve the CP-SAT model and return the solver with the solution."""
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
