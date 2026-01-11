"""Core SST module combining data model, CP-SAT builder, and validator.

Usage highlights:
- `fixed_cells`: dict mapping (panel_idx, ply_idx) -> angle_deg (0, 90, 45, -45) to pin specific plies.
- `target_counts`: dict mapping panel_idx -> {angle_deg: count} to enforce desired counts per panel
   (hard or soft via rules_config['targets_are_hard'] and optional 'targets_weight').
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil, floor, radians, sin
from typing import Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

# Allowed angle values mapped by index. IntVars hold the index 0..3.
ANGLE_VALUES = [0, 90, 45, -45]
ANGLE_TO_INDEX = {deg: idx for idx, deg in enumerate(ANGLE_VALUES)}
DROP_VAL = len(ANGLE_VALUES)  # 4 marks an inactive ply position


@dataclass
class SSTInputData:
    """Container for SST input configuration.

    Attributes:
        panel_thicknesses: list of ply counts per panel, thickest first.
        fixed_cells: {(panel_idx, ply_idx): angle_deg} to pin specific plies.
        target_counts: {panel_idx: {angle_deg: count}} exact counts per panel (hard/soft configurable).
        rules_config: dict of rule toggles/weights, e.g.:
            symmetry_is_hard: bool
            symmetry_weight: int
            balance_is_hard: bool, balance_weight: int
            grouping_is_hard: bool, grouping_limit: int, grouping_weight: int
            orientation_is_hard: bool, orientation_weight: int
            orientation_min_fraction: float, orientation_max_fraction: float
            external_is_hard: bool, external_weight: int
            distribution_is_hard: bool, distribution_d_max: int, distribution_weight: int
            targets_are_hard: bool, targets_weight: int
            drop_staggering_is_hard: bool
            buckling_priority: float, lateral_bending_priority: float
            disorientation_is_hard: bool, disorientation_weight: int
            coupling_is_hard: bool, coupling_weight: int
            covering_is_hard: bool, covering_weight: int
            surface_block_size: int, surface_block_pair_weight: int
            drop_min_spacing: int
            coupling_window_size: int
            dynamic_weighting: bool
            drop_balance_weight: int
    """

    panel_thicknesses: List[int]
    fixed_cells: Dict[Tuple[int, int], int] = field(default_factory=dict)
    target_counts: Dict[int, Dict[int, int]] = field(default_factory=dict)
    rules_config: Dict[str, object] = field(default_factory=dict)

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
        self._master_is_cache: Dict[Tuple[int, int], cp_model.BoolVar] = {}
        self.cost_components: List[Dict[str, object]] = []
        self.drop_flags: List[List[cp_model.BoolVar]] = []
        self.last_status: Optional[int] = None
        self.symmetry_hard: bool = False
        self.total_cost_expr: Optional[cp_model.LinearExpr] = None
        self.performance_rules_added: bool = False
        self.assumption_vars: List[cp_model.BoolVar] = []
        self.assumption_labels: Dict[int, str] = {}
        self.symmetry_assumption: Optional[cp_model.BoolVar] = None
        self.balance_assumptions: List[cp_model.BoolVar] = []
        self.target_assumptions: List[cp_model.BoolVar] = []
        self.user_assumptions: List[cp_model.BoolVar] = []
        # Zonal symmetry topology (computed from targets).
        self.core_size: int = 0
        self.core_start: int = 0
        self.core_end: int = 0
        self.core_indices: set[int] = set()
        self.top_skin_indices: List[int] = []
        self.bottom_skin_indices: List[int] = []

    def _compute_zonal_symmetry_topology(self) -> None:
        """Infer a 'skin/core' topology for zonal symmetry based on target-count parity.

        Motivation:
        - Some panels can have odd target counts (e.g., 7 plies of +45) while others require even
          totals in the thickest panel (master). Full laminate symmetry would make such requests
          infeasible.
        - Zonal symmetry enforces perfect mirroring in the skins while allowing controlled
          asymmetry in a small center core zone (either through angle mismatches or unpaired drops).

        Core sizing heuristic:
        - For each angle, look at the set of parities (count % 2) across all panels with targets.
        - If an angle is ever odd:
            - If parity varies across panels (some even, some odd), allocate 2 core slots for that
              angle (to allow a +1/-1 change via unpaired inclusion/exclusion).
            - If parity is consistently odd, allocate 1 core slot for that angle.
        """
        master_len = self.data.master_length
        if master_len <= 0:
            self.core_size = 0
            self.core_start = 0
            self.core_end = 0
            self.core_indices = set()
            self.top_skin_indices = []
            self.bottom_skin_indices = []
            return

        parities_by_angle: Dict[int, set[int]] = {deg: set() for deg in ANGLE_VALUES}
        for _, angle_targets in self.data.target_counts.items():
            for angle_deg, count in angle_targets.items():
                if angle_deg not in ANGLE_TO_INDEX:
                    continue
                parities_by_angle[angle_deg].add(int(count) & 1)

        raw_core_size = 0
        for angle_deg, parities in parities_by_angle.items():
            if not parities or 1 not in parities:
                continue
            raw_core_size += 2 if len(parities) > 1 else 1

        core_size = min(raw_core_size, master_len)
        if master_len % 2 == 0 and core_size % 2 == 1:
            core_size = min(core_size + 1, master_len)

        self.core_size = int(core_size)
        if self.core_size <= 0:
            self.core_start = 0
            self.core_end = 0
            self.core_indices = set()
            self.top_skin_indices = list(range(master_len))
            self.bottom_skin_indices = []
            return

        self.core_start = (master_len - self.core_size) // 2
        self.core_end = self.core_start + self.core_size
        self.core_indices = set(range(self.core_start, self.core_end))
        self.top_skin_indices = list(range(0, self.core_start))
        self.bottom_skin_indices = list(range(self.core_end, master_len))

    def _register_assumption(self, name: str, label: Optional[str] = None) -> cp_model.BoolVar:
        """Create and track an assumption literal that is enforced by default."""
        var = self.model.NewBoolVar(name)
        self.model.AddAssumption(var)
        self.assumption_vars.append(var)
        self.assumption_labels[var.Index()] = label or name
        return var

    def _apply_dynamic_weight(self, weight: int | float, panel_idx: Optional[int]) -> int:
        if panel_idx is None or not self.data.rules_config.get("dynamic_weighting", False):
            return int(weight)
        max_t = max(self.data.panel_thicknesses) if self.data.panel_thicknesses else 1
        panel_t = self.data.panel_thicknesses[panel_idx]
        if panel_t <= 0:
            return int(weight)
        scale = (max_t / panel_t) ** 3
        scaled = int(round(float(weight) * scale))
        return max(scaled, 0) if weight >= 0 else min(scaled, 0)

    def _add_cost(
        self,
        category: str,
        var: cp_model.IntVar | cp_model.BoolVar,
        weight: int | float,
        info: str,
        panel_idx: Optional[int] = None,
    ) -> None:
        scaled_weight = self._apply_dynamic_weight(weight, panel_idx)
        self.cost_components.append(
            {"category": category, "var": var, "weight": scaled_weight, "info": info, "panel": panel_idx}
        )

    def create_variables(self) -> None:
        """Create master sequence, activation grid, and mapped ply angles."""
        master_len = self.data.master_length
        self.symmetry_hard = bool(self.data.rules_config.get("symmetry_is_hard", False))
        self.symmetry_assumption = (
            self._register_assumption("rule_symmetry", "Symmetry Rule") if self.symmetry_hard else None
        )
        self._compute_zonal_symmetry_topology()

        # Master sequence with optional hard symmetry aliasing.
        self.master_angles = [None] * master_len  # type: ignore[list-item]
        for k in range(master_len):
            var = self.model.NewIntVar(0, len(ANGLE_VALUES) - 1, f"master_angle_{k}")
            self.master_angles[k] = var

        if self.symmetry_assumption is not None:
            for k in range(master_len // 2):
                mirror = master_len - 1 - k
                if k in self.core_indices or mirror in self.core_indices:
                    continue
                self.model.Add(self.master_angles[k] == self.master_angles[mirror]).OnlyEnforceIf(self.symmetry_assumption)

        # Activation grid and per-panel ply angles.
        self.is_active = []
        self.ply_angle_in_panel = []
        for p_idx, thickness in enumerate(self.data.panel_thicknesses):
            panel_active = []
            panel_angles = []
            for k in range(master_len):
                active = self.model.NewBoolVar(f"is_active_p{p_idx}_k{k}")
                panel_active.append(active)

                angle_var = self.model.NewIntVar(0, DROP_VAL, f"ply_angle_p{p_idx}_k{k}")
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
        if self.symmetry_assumption is not None:
            for p in range(num_panels):
                for k in range(master_len // 2):
                    mirror = master_len - 1 - k
                    if k in self.core_indices or mirror in self.core_indices:
                        continue
                    self.model.Add(self.is_active[p][k] == self.is_active[p][mirror]).OnlyEnforceIf(
                        self.symmetry_assumption
                    )

        for k in range(master_len):
            for p in range(num_panels - 1):
                self.model.AddImplication(self.is_active[p + 1][k], self.is_active[p][k])

    def add_user_constraints(self) -> None:
        """Apply fixed cell constraints from input_data."""
        for (panel_idx, ply_idx), angle_deg in self.data.fixed_cells.items():
            if panel_idx >= self.data.num_panels or ply_idx >= self.data.master_length:
                raise ValueError(f"Fixed cell ({panel_idx}, {ply_idx}) is out of bounds.")
            if angle_deg not in ANGLE_TO_INDEX:
                raise ValueError(f"Angle {angle_deg} is not supported.")

            angle_idx = ANGLE_TO_INDEX[angle_deg]
            lock_assumption = self._register_assumption(
                f"user_lock_p{panel_idx}_k{ply_idx}", f"User Lock @ ({panel_idx},{ply_idx})"
            )
            self.user_assumptions.append(lock_assumption)
            self.model.Add(self.is_active[panel_idx][ply_idx] == 1).OnlyEnforceIf(lock_assumption)
            self.model.Add(self.ply_angle_in_panel[panel_idx][ply_idx] == angle_idx).OnlyEnforceIf(lock_assumption)

    def _angle_is(self, panel: int, ply: int, angle_idx: int) -> cp_model.BoolVar:
        key = (panel, ply, angle_idx)
        if key in self._angle_is_cache:
            return self._angle_is_cache[key]

        var = self.model.NewBoolVar(f"is_angle{angle_idx}_p{panel}_k{ply}")
        self.model.Add(self.ply_angle_in_panel[panel][ply] == angle_idx).OnlyEnforceIf(var)
        self.model.Add(self.ply_angle_in_panel[panel][ply] != angle_idx).OnlyEnforceIf(var.Not())
        self._angle_is_cache[key] = var
        return var

    def _master_angle_is(self, ply: int, angle_idx: int) -> cp_model.BoolVar:
        key = (ply, angle_idx)
        if key in self._master_is_cache:
            return self._master_is_cache[key]

        var = self.model.NewBoolVar(f"master_is_angle{angle_idx}_k{ply}")
        self.model.Add(self.master_angles[ply] == angle_idx).OnlyEnforceIf(var)
        self.model.Add(self.master_angles[ply] != angle_idx).OnlyEnforceIf(var.Not())
        self._master_is_cache[key] = var
        return var

    def add_design_rules(self) -> None:
        """Add Balance (Rule 2), Orientation percentages (Rule 3), Grouping (Rule 6), Target counts."""
        rc = self.data.rules_config
        master_len = self.data.master_length

        # Rule 3: Orientation percentages (8% / 67% rule by default).
        orientation_hard = rc.get("orientation_is_hard", True)
        orientation_weight = rc.get("orientation_weight")
        min_frac = float(rc.get("orientation_min_fraction", 0.08))
        max_frac = float(rc.get("orientation_max_fraction", 0.67))
        for p_idx, thickness in enumerate(self.data.panel_thicknesses):
            min_target = ceil(min_frac * thickness)
            max_target = floor(max_frac * thickness)
            for angle_idx in range(len(ANGLE_VALUES)):
                count = sum(self._angle_is(p_idx, k, angle_idx) for k in range(master_len))
                if orientation_hard:
                    self.model.Add(count >= min_target)
                    self.model.Add(count <= max_target)
                elif orientation_weight is not None:
                    deficit = self.model.NewIntVar(0, master_len, f"orient_deficit_p{p_idx}_a{angle_idx}")
                    self.model.Add(count + deficit >= min_target)
                    self._add_cost(
                        "orientation",
                        deficit,
                        int(orientation_weight),
                        f"panel {p_idx} angle {angle_idx}",
                        panel_idx=p_idx,
                    )

        # Rule 2: Balance (45 vs -45).
        balance_hard = rc.get("balance_is_hard", False)
        balance_weight = rc.get("balance_weight")
        pos_flags: List[cp_model.BoolVar] = []
        neg_flags: List[cp_model.BoolVar] = []
        unbalanced_flags: List[cp_model.BoolVar] = []
        balance_assumptions: List[cp_model.BoolVar] = []
        for p_idx in range(self.data.num_panels):
            bal_lit = self._register_assumption(f"rule_balance_p{p_idx}", f"Balance Rule (panel {p_idx})")
            self.balance_assumptions.append(bal_lit)
            balance_assumptions.append(bal_lit)

            count_45 = sum(self._angle_is(p_idx, k, ANGLE_TO_INDEX[45]) for k in range(master_len))
            count_m45 = sum(self._angle_is(p_idx, k, ANGLE_TO_INDEX[-45]) for k in range(master_len))
            delta = self.model.NewIntVar(-master_len, master_len, f"balance_delta_p{p_idx}")
            abs_delta = self.model.NewIntVar(0, master_len, f"balance_abs_p{p_idx}")
            self.model.Add(delta == count_45 - count_m45)
            self.model.AddAbsEquality(abs_delta, delta)

            pos = self.model.NewBoolVar(f"balance_pos_p{p_idx}")
            neg = self.model.NewBoolVar(f"balance_neg_p{p_idx}")
            self.model.Add(delta >= 1).OnlyEnforceIf(pos)
            self.model.Add(delta <= 0).OnlyEnforceIf(pos.Not())
            self.model.Add(delta <= -1).OnlyEnforceIf(neg)
            self.model.Add(delta >= 0).OnlyEnforceIf(neg.Not())
            self.model.Add(pos + neg <= 1)
            pos_flags.append(pos)
            neg_flags.append(neg)

            unbalanced = self.model.NewBoolVar(f"is_unbalanced_p{p_idx}")
            self.model.Add(abs_delta >= 1).OnlyEnforceIf(unbalanced)
            self.model.Add(abs_delta <= 0).OnlyEnforceIf(unbalanced.Not())
            unbalanced_flags.append(unbalanced)

            if balance_hard:
                cons = self.model.Add(delta == 0)
                cons.OnlyEnforceIf(bal_lit)
            else:
                cons = self.model.Add(abs_delta <= 2)
                cons.OnlyEnforceIf(bal_lit)
                if balance_weight is not None:
                    self._add_cost(
                        "balance",
                        abs_delta,
                        int(balance_weight),
                        f"panel {p_idx}",
                        panel_idx=p_idx,
                    )

        if not balance_hard and self.data.num_panels > 1:
            for p_idx in range(self.data.num_panels - 1):
                # Immediate rectification: balance next panel or flip sign.
                lit = balance_assumptions[p_idx]
                self.model.AddBoolOr(
                    [neg_flags[p_idx + 1], unbalanced_flags[p_idx + 1].Not()]
                ).OnlyEnforceIf([pos_flags[p_idx], lit])
                self.model.AddBoolOr(
                    [pos_flags[p_idx + 1], unbalanced_flags[p_idx + 1].Not()]
                ).OnlyEnforceIf([neg_flags[p_idx], lit])

        # Rule 6: Grouping (contiguity).
        grouping_limit = rc.get("grouping_limit", 3)
        grouping_hard = rc.get("grouping_is_hard", True)
        grouping_weight = rc.get("grouping_weight")
        window = grouping_limit + 1 if grouping_limit is not None else None

        if grouping_hard and grouping_limit is not None and grouping_limit > 0:
            # Automaton that counts consecutive angles, skipping drops (DROP_VAL self-loop).
            num_angles = len(ANGLE_VALUES)
            start_state = 0

            def state(angle_idx: int, count: int) -> int:
                return 1 + angle_idx * grouping_limit + (count - 1)

            accept_states = [start_state]
            transitions: List[Tuple[int, int, int]] = []

            # Start state transitions.
            transitions.append((start_state, DROP_VAL, start_state))
            for a in range(num_angles):
                s1 = state(a, 1)
                accept_states.append(s1)
                transitions.append((start_state, a, s1))

            # Build transitions for each angle/count.
            for a in range(num_angles):
                for c in range(1, grouping_limit + 1):
                    s_curr = state(a, c)
                    if s_curr not in accept_states:
                        accept_states.append(s_curr)
                    # Drop keeps the same state (drop is invisible physically).
                    transitions.append((s_curr, DROP_VAL, s_curr))
                    # Same angle increments count until limit.
                    if c < grouping_limit:
                        transitions.append((s_curr, a, state(a, c + 1)))
                    # Different angle resets count for new angle.
                    for b in range(num_angles):
                        if b == a:
                            continue
                        transitions.append((s_curr, b, state(b, 1)))

            for p_idx in range(self.data.num_panels):
                self.model.AddAutomaton(
                    self.ply_angle_in_panel[p_idx],
                    start_state,
                    accept_states,
                    transitions,
                )

        elif window and window <= master_len:
            # Soft mode approximation: sliding windows.
            for p_idx in range(self.data.num_panels):
                for start in range(0, master_len - window + 1):
                    indices = range(start, start + window)
                    for angle_idx in range(len(ANGLE_VALUES)):
                        count = sum(self._angle_is(p_idx, k, angle_idx) for k in indices)
                        if grouping_weight is not None:
                            exceed = self.model.NewIntVar(0, window, f"group_exceed_p{p_idx}_s{start}_a{angle_idx}")
                            self.model.Add(count - grouping_limit <= exceed)
                            self.model.Add(exceed >= 0)
                            self._add_cost(
                                "grouping",
                                exceed,
                                int(grouping_weight),
                                f"panel {p_idx} window {start} angle {angle_idx}",
                                    panel_idx=p_idx,
                                )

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
                target_assumption: Optional[cp_model.BoolVar] = None
                if targets_are_hard:
                    target_assumption = self._register_assumption(
                        f"rule_target_p{p_idx}_a{angle_deg}", f"Target Rule (panel {p_idx}, angle {angle_deg})"
                    )
                    self.target_assumptions.append(target_assumption)
                if targets_are_hard:
                    cons = self.model.Add(count == target)
                    if target_assumption is not None:
                        cons.OnlyEnforceIf(target_assumption)
                elif targets_weight is not None:
                    delta = self.model.NewIntVar(-master_len, master_len, f"target_delta_p{p_idx}_a{angle_idx}")
                    abs_delta = self.model.NewIntVar(0, master_len, f"target_abs_p{p_idx}_a{angle_idx}")
                    self.model.Add(delta == count - target)
                    self.model.AddAbsEquality(abs_delta, delta)
                    self._add_cost(
                        "targets",
                        abs_delta,
                        int(targets_weight),
                        f"panel {p_idx} angle {angle_deg}",
                        panel_idx=p_idx,
                    )

    def add_advanced_rules(self) -> None:
        """Add External plies (Rule 4) and Distribution (Rule 5)."""
        rc = self.data.rules_config
        master_len = self.data.master_length

        # Rule 4: External plies must form a 45/-45 pair.
        external_hard = rc.get("external_is_hard", False)
        external_weight = rc.get("external_weight")
        if master_len >= 2:
            allowed_pairs = [
                [ANGLE_TO_INDEX[45], ANGLE_TO_INDEX[-45]],
                [ANGLE_TO_INDEX[-45], ANGLE_TO_INDEX[45]],
            ]
            if external_hard:
                self.model.AddAllowedAssignments([self.master_angles[0], self.master_angles[1]], allowed_pairs)
                self.model.AddAllowedAssignments(
                    [self.master_angles[master_len - 2], self.master_angles[master_len - 1]], allowed_pairs
                )
            elif external_weight is not None:
                violation_top = self.model.NewBoolVar("external_pair_violation_top")
                self.model.AddAllowedAssignments(
                    [self.master_angles[0], self.master_angles[1]], allowed_pairs
                ).OnlyEnforceIf(violation_top.Not())
                self._add_cost("external", violation_top, int(external_weight), "top surface ply pair")

                violation_bottom = self.model.NewBoolVar("external_pair_violation_bottom")
                self.model.AddAllowedAssignments(
                    [self.master_angles[master_len - 2], self.master_angles[master_len - 1]], allowed_pairs
                ).OnlyEnforceIf(violation_bottom.Not())
                self._add_cost("external", violation_bottom, int(external_weight), "bottom surface ply pair")
        elif master_len == 1:
            is_45 = self._master_angle_is(0, ANGLE_TO_INDEX[45])
            is_m45 = self._master_angle_is(0, ANGLE_TO_INDEX[-45])
            if external_hard:
                self.model.AddBoolOr([is_45, is_m45])
            elif external_weight is not None:
                violation = self.model.NewBoolVar("external_violation")
                self.model.AddBoolOr([is_45, is_m45, violation])
                self.model.AddImplication(violation, is_45.Not())
                self.model.AddImplication(violation, is_m45.Not())
                self._add_cost("external", violation, int(external_weight), "surface ply")

        # Rule 5: Distribution (homogeneity) on master sequence.
        distribution_hard = rc.get("distribution_is_hard", False)
        d_max = rc.get("distribution_d_max")
        if distribution_hard and d_max and d_max > 0 and d_max <= master_len:
            window = int(d_max)
            for start in range(0, master_len - window + 1):
                indices = range(start, start + window)
                for angle_idx in range(len(ANGLE_VALUES)):
                    count = sum(self._master_angle_is(k, angle_idx) for k in indices)
                    # Prevent a window from being fully occupied by a single angle.
                    self.model.Add(count <= window - 1)

        # CDI distribution penalty (soft): Cumulative Deviation from Ideal.
        #
        # For each angle θ and prefix k:
        #   Ideal(k)   = (k+1) * (Total_θ / N)
        #   Actual(k)  = cumulative count of θ in positions [0..k]
        #   Dev(k)     = |Actual(k) - Ideal(k)|
        #
        # We avoid fractions by scaling by N:
        #   Dev_scaled(k) = |Actual(k) * N - (k+1) * Total_θ|
        distribution_weight = rc.get("distribution_weight")
        distribution_enabled = bool(distribution_hard or distribution_weight is not None)
        if distribution_enabled and master_len > 0:
            weight = int(distribution_weight) if distribution_weight is not None else 1
            if weight != 0:
                n = master_len
                max_dev = n * n
                max_penalty = len(ANGLE_VALUES) * n * max_dev

                total_by_angle: List[cp_model.IntVar] = []
                for angle_idx in range(len(ANGLE_VALUES)):
                    total = self.model.NewIntVar(0, n, f"dist_total_a{angle_idx}")
                    self.model.Add(total == sum(self._master_angle_is(k, angle_idx) for k in range(n)))
                    total_by_angle.append(total)

                deviations: List[cp_model.IntVar] = []
                for angle_idx, total in enumerate(total_by_angle):
                    cumulative_prev: Optional[cp_model.IntVar] = None
                    for k in range(n):
                        is_theta = self._master_angle_is(k, angle_idx)
                        cumulative = self.model.NewIntVar(0, n, f"dist_cum_a{angle_idx}_k{k}")
                        if cumulative_prev is None:
                            self.model.Add(cumulative == is_theta)
                        else:
                            self.model.Add(cumulative == cumulative_prev + is_theta)
                        cumulative_prev = cumulative

                        dev = self.model.NewIntVar(0, max_dev, f"dist_dev_a{angle_idx}_k{k}")
                        self.model.AddAbsEquality(dev, cumulative * n - total * (k + 1))
                        deviations.append(dev)

                penalty = self.model.NewIntVar(0, max_penalty, "distribution_cdi_penalty")
                self.model.Add(penalty == sum(deviations))

                panel_for_scale = self.data.num_panels - 1 if self.data.num_panels > 0 else None
                self._add_cost(
                    "distribution_cdi",
                    penalty,
                    weight,
                    "CDI distribution penalty (scaled by N)",
                    panel_idx=panel_for_scale,
                )

    def add_performance_rules(self) -> None:
        """Add buckling, lateral bending, disorientation, and coupling rules."""
        if self.performance_rules_added:
            return

        rc = self.data.rules_config
        master_len = self.data.master_length
        if master_len == 0:
            self.performance_rules_added = True
            return

        thin_panel_idx: Optional[int] = self.data.num_panels - 1 if self.data.num_panels > 0 else None
        mid = master_len / 2.0

        def cubic_weight(idx: int) -> int:
            if mid == 0:
                return 0
            dist = abs(idx - mid + 0.5) / mid
            return int(1000 * (dist**3))

        # Soft symmetry (moment-weighted asymmetry penalty).
        symmetry_weight = rc.get("symmetry_weight")
        if not self.symmetry_hard and symmetry_weight:
            center = (master_len - 1) / 2.0
            for k in range(master_len // 2):
                mirror = master_len - 1 - k
                diff = self.model.NewBoolVar(f"asym_diff_k{k}")
                self.model.Add(self.master_angles[k] != self.master_angles[mirror]).OnlyEnforceIf(diff)
                self.model.Add(self.master_angles[k] == self.master_angles[mirror]).OnlyEnforceIf(diff.Not())
                dist_sq = (abs(k - center)) ** 2
                weight = int(round(float(symmetry_weight) * dist_sq))
                if weight != 0:
                    self._add_cost("soft_symmetry", diff, weight, f"ply {k} vs {mirror}")

        # Rule 7: Buckling performance (reward +/-45 near surfaces).
        buckling_priority = rc.get("buckling_priority", 0.0)
        if buckling_priority and buckling_priority > 0:
            for k in range(master_len):
                base_w = cubic_weight(k)
                scaled = int(round(buckling_priority * base_w))
                if scaled == 0:
                    continue
                is_45 = self._master_angle_is(k, ANGLE_TO_INDEX[45])
                is_m45 = self._master_angle_is(k, ANGLE_TO_INDEX[-45])
                self._add_cost("buckling", is_45, -scaled, f"ply {k} +45", panel_idx=thin_panel_idx)
                self._add_cost("buckling", is_m45, -scaled, f"ply {k} -45", panel_idx=thin_panel_idx)

        # Rule 8: Lateral bending performance (reward 90 near surfaces).
        lateral_priority = rc.get("lateral_bending_priority", 0.0)
        if lateral_priority and lateral_priority > 0:
            for k in range(master_len):
                base_w = cubic_weight(k)
                scaled = int(round(lateral_priority * base_w))
                if scaled == 0:
                    continue
                is_90 = self._master_angle_is(k, ANGLE_TO_INDEX[90])
                self._add_cost("lateral_bending", is_90, -scaled, f"ply {k} 90deg", panel_idx=thin_panel_idx)

        # Zero-degree distribution: lightly reward 0-degree plies away from the neutral axis.
        #
        # This counters the tendency to "squeeze" 0° plies toward the center when +/-45 and 90
        # are rewarded near surfaces (buckling / lateral bending). If the user does not specify
        # `zero_distribution_priority`, a small fraction of `buckling_priority` is used as a
        # conservative default so the effect activates primarily in performance-optimized runs.
        zero_priority = rc.get("zero_distribution_priority", None)
        if zero_priority is None:
            zero_priority = float(buckling_priority or 0.0) * 0.1
        zero_priority = float(zero_priority or 0.0)
        if zero_priority > 0:
            idx_0 = ANGLE_TO_INDEX[0]
            for k in range(master_len):
                base_w = cubic_weight(k)
                scaled = int(round(zero_priority * base_w))
                if scaled == 0:
                    continue
                is_0 = self._master_angle_is(k, idx_0)
                self._add_cost("zero_distribution", is_0, -scaled, f"ply {k} 0deg", panel_idx=thin_panel_idx)

        # Rule 4 (Disorientation): zonal (skin hard / core soft) 0/90 adjacency control.
        #
        # - Skins: forbid 0/90 adjacency (hard).
        # - Core: allow, but penalize the number of bad transitions.
        disorientation_hard = rc.get("disorientation_is_hard", False)
        disorientation_weight = rc.get("disorientation_weight")
        disorientation_enabled = bool(disorientation_hard or disorientation_weight is not None)
        if disorientation_enabled and master_len >= 2:
            idx_0 = ANGLE_TO_INDEX[0]
            idx_90 = ANGLE_TO_INDEX[90]

            core_bad_transitions: List[cp_model.BoolVar] = []
            for k in range(master_len - 1):
                is_0 = self._master_angle_is(k, idx_0)
                is_90 = self._master_angle_is(k, idx_90)
                is_0_next = self._master_angle_is(k + 1, idx_0)
                is_90_next = self._master_angle_is(k + 1, idx_90)

                trans_0_90 = self.model.NewBoolVar(f"disor_0_90_k{k}")
                self.model.Add(trans_0_90 <= is_0)
                self.model.Add(trans_0_90 <= is_90_next)
                self.model.Add(trans_0_90 >= is_0 + is_90_next - 1)

                trans_90_0 = self.model.NewBoolVar(f"disor_90_0_k{k}")
                self.model.Add(trans_90_0 <= is_90)
                self.model.Add(trans_90_0 <= is_0_next)
                self.model.Add(trans_90_0 >= is_90 + is_0_next - 1)

                bad = self.model.NewBoolVar(f"disor_bad_k{k}")
                self.model.Add(bad >= trans_0_90)
                self.model.Add(bad >= trans_90_0)
                self.model.Add(bad <= trans_0_90 + trans_90_0)

                in_skin = (k not in self.core_indices) and ((k + 1) not in self.core_indices)
                if in_skin:
                    self.model.Add(bad == 0)
                else:
                    core_bad_transitions.append(bad)

            if core_bad_transitions:
                core_penalty = self.model.NewIntVar(0, len(core_bad_transitions), "core_disorientation_penalty")
                self.model.Add(core_penalty == sum(core_bad_transitions))
                weight = int(disorientation_weight) if disorientation_weight is not None else 1
                if weight != 0:
                    self._add_cost(
                        "core_disorientation",
                        core_penalty,
                        weight,
                        "core 0/90 transitions",
                        panel_idx=thin_panel_idx,
                    )

        self.add_coupling_rules()

        self.performance_rules_added = True

    def add_coupling_rules(self) -> None:
        """Enforce widow prevention with hard automaton + soft proximity cost."""
        rc = self.data.rules_config
        master_len = self.data.master_length
        if master_len == 0:
            return

        coupling_hard = rc.get("coupling_is_hard", False)
        coupling_weight = rc.get("coupling_weight")
        window = int(rc.get("coupling_window_size", 3) or 3)
        window = max(1, window)

        idx_45 = ANGLE_TO_INDEX[45]
        idx_m45 = ANGLE_TO_INDEX[-45]

        if coupling_hard:
            # Automaton: after a +45, any non -45 consumes budget; exceed window => reject.
            neutral = 0
            pending_start = 1
            pending_end = pending_start + window - 1
            error_state = pending_end + 1
            start_state = neutral
            accept_states = [neutral]
            transitions: List[Tuple[int, int, int]] = []

            symbols = [DROP_VAL, idx_45, idx_m45, ANGLE_TO_INDEX[0], ANGLE_TO_INDEX[90]]

            # Neutral transitions.
            for sym in symbols:
                if sym == idx_45:
                    transitions.append((neutral, sym, pending_start))
                else:
                    transitions.append((neutral, sym, neutral))

            # Pending states pending_start..pending_end: -45 resolves, others advance.
            for pending in range(pending_start, pending_end + 1):
                next_state = pending + 1 if pending < pending_end else error_state
                for sym in symbols:
                    if sym == idx_m45:
                        transitions.append((pending, sym, neutral))
                    else:
                        transitions.append((pending, sym, next_state))

            # Error self-loops.
            for sym in symbols:
                transitions.append((error_state, sym, error_state))

            for p_idx in range(self.data.num_panels):
                self.model.AddAutomaton(
                    self.ply_angle_in_panel[p_idx],
                    start_state,
                    accept_states,
                    transitions,
                )

        if coupling_weight is not None:
            for k in range(master_len):
                is_plus = self._master_angle_is(k, idx_45)
                distance_choices: List[Tuple[int, cp_model.BoolVar]] = []

                for d in range(1, master_len):
                    neighbors: List[cp_model.BoolVar] = []
                    if k + d < master_len:
                        neighbors.append(self._master_angle_is(k + d, idx_m45))
                    if k - d >= 0:
                        neighbors.append(self._master_angle_is(k - d, idx_m45))
                    if not neighbors:
                        continue

                    has_neighbor = self.model.NewBoolVar(f"master_has_m45_k{k}_d{d}")
                    for cand in neighbors:
                        self.model.Add(has_neighbor >= cand)
                    self.model.Add(has_neighbor <= sum(neighbors))

                    choice = self.model.NewBoolVar(f"master_pair_choice_k{k}_d{d}")
                    self.model.Add(choice <= is_plus)
                    self.model.Add(choice <= has_neighbor)
                    self.model.Add(choice >= is_plus + has_neighbor - 1)
                    distance_choices.append((d, choice))

                widow = self.model.NewBoolVar(f"master_widow_k{k}")
                if distance_choices:
                    self.model.Add(sum(choice for _, choice in distance_choices) + widow == is_plus)
                else:
                    self.model.Add(widow == is_plus)

                for d, choice in distance_choices:
                    weight = int(coupling_weight) * (d**2)
                    if weight != 0:
                        self._add_cost("coupling", choice, weight, f"master ply {k} dist {d}")

                widow_penalty = int(coupling_weight) * (master_len**2)
                if widow_penalty != 0:
                    self._add_cost("coupling", widow, widow_penalty, f"master ply {k} widow")

    def _ensure_drop_flags(self) -> None:
        """Create drop flag grid capturing drops between successive panels."""
        if self.drop_flags:
            return
        master_len = self.data.master_length
        num_panels = self.data.num_panels
        if num_panels < 2 or master_len == 0:
            return

        for p in range(num_panels - 1):
            row: List[cp_model.BoolVar] = []
            for k in range(master_len):
                drop = self.model.NewBoolVar(f"drop_p{p}_k{k}")
                self.model.Add(drop <= self.is_active[p][k])
                self.model.Add(drop + self.is_active[p + 1][k] <= 1)
                self.model.Add(drop >= self.is_active[p][k] - self.is_active[p + 1][k])
                row.append(drop)
            self.drop_flags.append(row)

    def add_drop_rules(self) -> None:
        """Enforce drop-off staggering: no adjacent drops at same panel step."""
        master_len = self.data.master_length
        num_panels = self.data.num_panels
        if num_panels < 2 or master_len < 2:
            return

        self._ensure_drop_flags()

        if not self.data.rules_config.get("drop_staggering_is_hard", True):
            self.add_drop_balance_rules()
            return

        min_spacing = int(self.data.rules_config.get("drop_min_spacing", 1))
        window = min_spacing + 1

        for p in range(num_panels - 1):
            for start in range(0, master_len - window + 1):
                indices = list(range(start, start + window))
                window_vars = [self.drop_flags[p][idx] for idx in indices]
                self.model.Add(sum(window_vars) <= 1)

        self.add_drop_balance_rules()

    def add_drop_balance_rules(self) -> None:
        """Minimize dipole moment of imbalance created by dropped plies."""
        master_len = self.data.master_length
        if master_len == 0:
            return
        if not self.drop_flags:
            self._ensure_drop_flags()
        if not self.drop_flags:
            return

        weight = self.data.rules_config.get("drop_balance_weight", 0)
        sin_scale = 1000
        sin_45 = sin(radians(45.0))
        coeff = int(round(sin_45 * sin_scale))
        max_dist = master_len - 1
        max_per_ply = coeff * max_dist
        max_moment = max_per_ply * master_len if max_per_ply > 0 else master_len

        for t_idx, drops in enumerate(self.drop_flags):
            terms: List[cp_model.LinearExpr] = []
            for k in range(master_len):
                drop = drops[k]
                dist2 = 2 * k - (master_len - 1)  # signed distance *2 keeps integers
                if dist2 == 0:
                    continue

                is_plus = self._master_angle_is(k, ANGLE_TO_INDEX[45])
                is_minus = self._master_angle_is(k, ANGLE_TO_INDEX[-45])

                drop_plus = self.model.NewBoolVar(f"drop_plus45_t{t_idx}_k{k}")
                self.model.Add(drop_plus <= drop)
                self.model.Add(drop_plus <= is_plus)
                self.model.Add(drop_plus >= drop + is_plus - 1)

                drop_minus = self.model.NewBoolVar(f"drop_minus45_t{t_idx}_k{k}")
                self.model.Add(drop_minus <= drop)
                self.model.Add(drop_minus <= is_minus)
                self.model.Add(drop_minus >= drop + is_minus - 1)

                terms.append(drop_plus * (coeff * dist2))
                terms.append(drop_minus * (-coeff * dist2))

            if not terms:
                continue

            moment = self.model.NewIntVar(-max_moment, max_moment, f"drop_moment_t{t_idx}")
            self.model.Add(moment == sum(terms))
            abs_moment = self.model.NewIntVar(0, max_moment, f"drop_moment_abs_t{t_idx}")
            self.model.AddAbsEquality(abs_moment, moment)
            if weight:
                panel_for_scale = min(t_idx + 1, self.data.num_panels - 1)
                self._add_cost(
                    "drop_balance",
                    abs_moment,
                    int(weight),
                    f"transition {t_idx}",
                    panel_idx=panel_for_scale,
                )

    def add_covering_ply_rule(self) -> None:
        """Ensure outermost ply exists in all panels (Rule 9: Covering Ply)."""
        rc = self.data.rules_config
        hard = rc.get("covering_is_hard", True)
        weight = rc.get("covering_weight")
        block_size = int(rc.get("surface_block_size", 1) or 1)
        if self.data.master_length == 0:
            return
        master_len = self.data.master_length

        if block_size < 0:
            block_size = 0
        block_size = min(block_size, master_len)
        block_indices = list(range(block_size)) + list(range(max(0, master_len - block_size), master_len))
        # Remove duplicates while preserving order.
        unique_indices: List[int] = []
        seen: set[int] = set()
        for idx in block_indices:
            if idx in seen:
                continue
            seen.add(idx)
            unique_indices.append(idx)
        block_indices = unique_indices

        for p in range(self.data.num_panels):
            for idx in block_indices:
                if hard:
                    self.model.Add(self.is_active[p][idx] == 1)
                elif weight is not None:
                    viol = self.model.NewBoolVar(f"covering_violation_p{p}_k{idx}")
                    self.model.Add(self.is_active[p][idx] + viol == 1)
                    self._add_cost("covering", viol, int(weight), f"panel {p} surface block ply {idx}", panel_idx=p)

        # Internal pairing for the surface block under hard symmetry.
        if self.symmetry_assumption is not None and block_size > 1:
            plus_count = sum(self._master_angle_is(k, ANGLE_TO_INDEX[45]) for k in range(block_size))
            minus_count = sum(self._master_angle_is(k, ANGLE_TO_INDEX[-45]) for k in range(block_size))
            delta = self.model.NewIntVar(-block_size, block_size, "surface_block_balance_delta")
            abs_delta = self.model.NewIntVar(0, block_size, "surface_block_balance_abs")
            self.model.Add(delta == plus_count - minus_count)
            self.model.AddAbsEquality(abs_delta, delta)
            self.model.Add(delta == 0).OnlyEnforceIf(self.symmetry_assumption)
            pair_weight = rc.get("surface_block_pair_weight", rc.get("balance_weight", 0))
            if pair_weight:
                self._add_cost(
                    "surface_block_pairing",
                    abs_delta,
                    int(pair_weight),
                    "surface block pairing",
                    panel_idx=0,
                )

    def solve(self, time_limit: float = 60.0, num_workers: int = 8) -> Tuple[cp_model.CpSolver, List[List[str]]]:
        """Solve the CP-SAT model, validate, and print a summary."""
        # Critical physics-based rules that must always be present.
        self.add_covering_ply_rule()
        # Performance rules are appended here to make sure they are considered in the objective.
        self.add_performance_rules()

        if self.cost_components:
            penalty_terms: List[cp_model.LinearExpr] = []
            reward_terms: List[cp_model.LinearExpr] = []
            max_reward: int = 0

            def var_max(var: cp_model.IntVar | cp_model.BoolVar) -> int:
                dom = list(var.Proto().domain)
                if not dom:
                    return 1
                return int(max(dom[1::2]))

            for comp in self.cost_components:
                weight = int(comp["weight"])  # type: ignore[index]
                var = comp["var"]  # type: ignore[index]
                if weight >= 0:
                    penalty_terms.append(weight * var)
                else:
                    reward_terms.append((-weight) * var)
                    max_reward += (-weight) * var_max(var)

            penalty_expr = cp_model.LinearExpr.Sum(penalty_terms)
            reward_expr = cp_model.LinearExpr.Sum(reward_terms)

            if penalty_terms and reward_terms:
                # Rigorous scalarization (lexicographic in disguise): any improvement in the
                # penalty term dominates the best-possible reward improvement.
                omega_cfg = int(self.data.rules_config.get("scalarization_omega", 1_000_000) or 1_000_000)
                omega = max(omega_cfg, max_reward + 1)
                total_expr = omega * penalty_expr - reward_expr
            elif penalty_terms:
                total_expr = penalty_expr
            else:
                total_expr = -reward_expr

            self.total_cost_expr = total_expr
            self.model.Minimize(total_expr)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = float(time_limit)
        solver.parameters.num_search_workers = int(num_workers)
        status = solver.Solve(self.model)
        self.last_status = status
        status_name = solver.StatusName(status)
        if status == cp_model.INFEASIBLE and self.assumption_vars:
            core = solver.SufficientAssumptionsForInfeasibility()
            if core:
                labels: List[str] = []
                for lit in core:
                    idx = lit.Index() if hasattr(lit, "Index") else int(lit)
                    name = lit.Name() if hasattr(lit, "Name") else str(lit)
                    labels.append(self.assumption_labels.get(idx, name))
                print(f"Conflict detected between: {', '.join(labels)}")
            else:
                print("Conflict detected but no minimal explanation was found.")
            return solver, []

        print(f"SST solve status: {status_name}")

        grid: List[List[str]] = []
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            print("No feasible solution found.")
            return solver, grid

        grid = self.format_solution_grid(solver)

        # Validator run
        validator = SSTValidator(grid)
        full_sym_ok, full_sym_viol = validator.check_symmetry()
        cont_ok, cont_viol = validator.check_continuity()
        grouping_limit = int(self.data.rules_config.get("grouping_limit", 3))
        grp_ok, grp_viol = validator.check_grouping(limit=grouping_limit)
        balance_diffs = validator.check_balance()
        drop_ok, drop_viol = validator.check_drop_staggering(symmetry=self.symmetry_hard)
        tgt_ok, tgt_viol = validator.check_target_counts(self.data.target_counts)
        dis_ok, dis_viol = validator.check_disorientation()
        buckling_score_raw, buckling_norm = validator.check_buckling_score()
        widow_ok, widow_viol = validator.check_widows(
            window_size=int(self.data.rules_config.get("coupling_window_size", 3) or 3)
        )
        asym_score, asym_details = validator.check_weighted_asymmetry()

        # Determine which checks are mandatory.
        sym_required = bool(self.data.rules_config.get("symmetry_is_hard", False))
        grouping_required = bool(self.data.rules_config.get("grouping_is_hard", True))
        drop_required = bool(self.data.rules_config.get("drop_staggering_is_hard", True))
        dis_required = bool(self.data.rules_config.get("disorientation_is_hard", False))
        coupling_required = bool(self.data.rules_config.get("coupling_is_hard", False))

        skin_sym_ok = full_sym_ok
        skin_sym_viol = full_sym_viol
        if sym_required and self.core_size > 0 and grid:
            master_len = self.data.master_length
            zonal_viol: List[Tuple[int, int, int]] = []
            for p_idx, row in enumerate(grid):
                for k in range(master_len // 2):
                    mirror = master_len - 1 - k
                    if k in self.core_indices or mirror in self.core_indices:
                        continue
                    if row[k] != row[mirror]:
                        zonal_viol.append((p_idx, k, mirror))
            skin_sym_ok = len(zonal_viol) == 0
            skin_sym_viol = zonal_viol

        # Cost breakdown
        bucket_totals: Dict[str, int] = {}
        for comp in self.cost_components:
            cat = comp["category"]  # type: ignore[index]
            val = solver.Value(comp["var"])  # type: ignore[index]
            weight = int(comp["weight"])  # type: ignore[index]
            bucket_totals[cat] = bucket_totals.get(cat, 0) + weight * val
        total_penalty = sum(bucket_totals.values()) if bucket_totals else 0

        print("\n=== SST Summary ===")
        print(f"Status: {status_name}")
        print(f"Panel thicknesses: {self.data.panel_thicknesses}")
        if bucket_totals:
            print("Soft penalty breakdown:")
            for cat, val in bucket_totals.items():
                print(f"  - {cat}: {val}")
            print(f"Total soft penalty: {total_penalty}")
        else:
            print("Soft penalty breakdown: none (pure feasibility).")

        print(f"Target counts: {'OK' if tgt_ok else 'FAIL'}")
        if not tgt_ok:
            print(f"  Violations: {tgt_viol}")

        print("Validator checks:")
        if sym_required:
            if self.core_size > 0:
                print(f"  - Skin symmetry (zonal): {'OK' if skin_sym_ok else 'FAIL'}")
                print(f"  - Full symmetry: {'OK' if full_sym_ok else 'FAIL'}")
            else:
                print(f"  - Symmetry: {'OK' if full_sym_ok else 'FAIL'}")
        else:
            print(f"  - Symmetry: {'(not enforced)'} result={'OK' if full_sym_ok else 'FAIL'}")
        print(f"  - Continuity: {'OK' if cont_ok else 'FAIL'} ({len(cont_viol)} issues)")
        print(
            f"  - Grouping(limit={grouping_limit}): "
            f"{'OK' if grp_ok else 'FAIL'} ({len(grp_viol)} issues)"
        )
        print(
            f"  - Drop staggering: {'OK' if drop_ok else 'FAIL'} ({len(drop_viol)} issues)"
        )
        print(f"  - Balance deltas: {balance_diffs}")
        if dis_required:
            print(f"  - Disorientation: {'OK' if dis_ok else 'FAIL'} ({len(dis_viol)} issues)")
        else:
            print(f"  - Disorientation: {'(not enforced)'} result={'OK' if dis_ok else 'FAIL'}")
        print(
            f"  - Coupling widows(window={int(self.data.rules_config.get('coupling_window_size', 3) or 3)}): "
            f"{'OK' if widow_ok else 'FAIL'} ({len(widow_viol)} issues)"
        )
        print(
            f"  - Buckling score (higher is better): {buckling_score_raw} "
            f"(norm={buckling_norm:.3f})"
        )
        print(f"  - Weighted asymmetry score: {asym_score}")

        warnings: List[str] = []
        if sym_required and not skin_sym_ok:
            warnings.append("Skin symmetry violated")
        if not cont_ok:
            warnings.append("Continuity violated")
        if grouping_required and not grp_ok:
            warnings.append("Grouping violated")
        if drop_required and not drop_ok:
            warnings.append("Drop staggering violated")
        if not tgt_ok:
            warnings.append("Target counts violated")
        if dis_required and not dis_ok:
            warnings.append("Disorientation violated")
        if coupling_required and not widow_ok:
            warnings.append("Coupling widow prevention violated")

        if warnings:
            print("WARNING: Validator found issues in a solved model.")
            for w in warnings:
                print(f"  - {w}")

        return solver, grid

    def format_solution_grid(self, solver: cp_model.CpSolver) -> List[List[str]]:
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


class SSTValidator:
    """Post-solve validator for SST solutions."""

    def __init__(self, grid: List[List[str]]) -> None:
        self.grid = grid
        self.num_panels = len(grid)
        self.master_len = len(grid[0]) if grid else 0

    def check_symmetry(self) -> Tuple[bool, List[Tuple[int, int, int]]]:
        violations: List[Tuple[int, int, int]] = []
        for p_idx, row in enumerate(self.grid):
            for k in range(self.master_len // 2):
                mirror = self.master_len - 1 - k
                if row[k] != row[mirror]:
                    violations.append((p_idx, k, mirror))
        return len(violations) == 0, violations

    def check_continuity(self) -> Tuple[bool, List[Tuple[int, int]]]:
        violations: List[Tuple[int, int]] = []
        for p in range(1, self.num_panels):
            for k in range(self.master_len):
                if self.grid[p][k] != "-" and self.grid[p - 1][k] == "-":
                    violations.append((p, k))
        return len(violations) == 0, violations

    def check_grouping(self, limit: int) -> Tuple[bool, List[Tuple[int, int, int, str]]]:
        """Check grouping on the physical stack (drops removed)."""
        violations: List[Tuple[int, int, int, str]] = []
        for p_idx, row in enumerate(self.grid):
            effective = [v for v in row if v != "-"]
            current = None
            run_len = 0
            run_start = 0
            for idx, val in enumerate(effective):
                if val == current:
                    run_len += 1
                else:
                    current = val
                    run_len = 1
                    run_start = idx
                if run_len > limit:
                    violations.append((p_idx, run_start, run_len, current))
        return len(violations) == 0, violations

    def check_balance(self) -> List[Tuple[int, int]]:
        diffs: List[Tuple[int, int]] = []
        for p_idx, row in enumerate(self.grid):
            count_45 = sum(1 for v in row if v == "45")
            count_m45 = sum(1 for v in row if v == "-45")
            diffs.append((p_idx, count_45 - count_m45))
        return diffs

    def check_disorientation(self) -> Tuple[bool, List[Tuple[int, int, str, str]]]:
        """Return False if any 0/90 or 90/0 adjacency exists in physical stacks (drops removed)."""
        violations: List[Tuple[int, int, str, str]] = []
        for p_idx, row in enumerate(self.grid):
            effective = [v for v in row if v != "-"]
            for idx in range(len(effective) - 1):
                a, b = effective[idx], effective[idx + 1]
                if (a == "0" and b == "90") or (a == "90" and b == "0"):
                    violations.append((p_idx, idx, a, b))
        return len(violations) == 0, violations

    def check_buckling_score(self) -> Tuple[int, float]:
        """Compute cubic-weighted buckling score and normalized fraction 0..1."""
        if not self.grid or self.master_len == 0:
            return 0, 0.0

        def cubic_weight(idx: int) -> int:
            mid = self.master_len / 2.0
            if mid == 0:
                return 0
            dist = abs(idx - mid + 0.5) / mid
            return int(1000 * (dist**3))

        ref_row = max(self.grid, key=lambda r: sum(1 for v in r if v != "-"))
        score = 0
        for k in range(self.master_len):
            if k >= len(ref_row):
                continue
            if ref_row[k] not in {"45", "-45"}:
                continue
            score += cubic_weight(k)

        max_score = sum(cubic_weight(k) for k in range(self.master_len))
        normalized = score / max_score if max_score > 0 else 0.0
        return score, normalized

    def check_drop_staggering(self, symmetry: bool = True) -> Tuple[bool, List[Tuple[int, int]]]:
        violations: List[Tuple[int, int]] = []
        if self.num_panels < 2:
            return True, violations
        for p in range(self.num_panels - 1):
            drops = [self.grid[p][k] != "-" and self.grid[p + 1][k] == "-" for k in range(self.master_len)]
            for k in range(self.master_len - 1):
                mirror = self.master_len - 1 - k
                if symmetry and k + 1 == mirror:
                    continue
                if drops[k] and drops[k + 1]:
                    violations.append((p, k))
        return len(violations) == 0, violations

    def check_widows(self, window_size: int = 3) -> Tuple[bool, List[Tuple[int, int]]]:
        """Identify +45 plies not followed by a -45 within the given window."""
        widows: List[Tuple[int, int]] = []
        for p_idx, row in enumerate(self.grid):
            for k, val in enumerate(row):
                if val != "45":
                    continue
                found = False
                for offset in range(1, window_size + 1):
                    idx = k + offset
                    if idx < self.master_len and row[idx] == "-45":
                        found = True
                        break
                if not found:
                    widows.append((p_idx, k))
        return len(widows) == 0, widows

    def check_weighted_asymmetry(self) -> Tuple[int, List[Tuple[int, int, int, int]]]:
        """Return total moment-weighted asymmetry score and details."""
        total = 0
        details: List[Tuple[int, int, int, int]] = []
        if self.master_len == 0:
            return total, details
        center = (self.master_len - 1) / 2.0
        for p_idx, row in enumerate(self.grid):
            for k in range(self.master_len // 2):
                mirror = self.master_len - 1 - k
                if row[k] == row[mirror]:
                    continue
                weight = int(round((abs(k - center)) ** 2))
                total += weight
                details.append((p_idx, k, mirror, weight))
        return total, details

    def check_surface_block(self, size: int) -> Tuple[bool, List[Tuple[int, int]]]:
        """Verify that a continuous surface block of the given size never drops."""
        if size <= 0 or self.master_len == 0:
            return True, []
        size = min(size, self.master_len)
        indices = list(range(size)) + list(range(max(0, self.master_len - size), self.master_len))
        seen: set[int] = set()
        ordered: List[int] = []
        for idx in indices:
            if idx in seen:
                continue
            seen.add(idx)
            ordered.append(idx)

        violations: List[Tuple[int, int]] = []
        for p_idx, row in enumerate(self.grid):
            for idx in ordered:
                if row[idx] == "-":
                    violations.append((p_idx, idx))
        return len(violations) == 0, violations

    def check_drop_balance(
        self, tolerance: float = 1e-6
    ) -> Tuple[bool, List[float], List[List[Tuple[int, int, int, float]]]]:
        """Compute drop imbalance moments across panel transitions."""
        if self.num_panels < 2 or self.master_len == 0:
            return True, [], []

        moments: List[float] = []
        details: List[List[Tuple[int, int, int, float]]] = []

        for t_idx in range(self.num_panels - 1):
            moment = 0.0
            t_details: List[Tuple[int, int, int, float]] = []
            for k in range(self.master_len):
                top_val = self.grid[t_idx][k]
                bottom_val = self.grid[t_idx + 1][k]
                if top_val == "-" or bottom_val != "-":
                    continue
                try:
                    angle = int(top_val)
                except ValueError:
                    continue
                if angle not in (45, -45, 0, 90):
                    continue
                dist2 = 2 * k - (self.master_len - 1)
                contribution = sin(radians(angle)) * dist2
                if abs(angle) == 45:
                    moment += contribution
                    t_details.append((t_idx, k, angle, contribution))
            moments.append(moment)
            details.append(t_details)

        ok = all(abs(m) <= tolerance for m in moments) if moments else True
        return ok, moments, details

    def check_target_counts(self, targets: Dict[int, Dict[int, int]]) -> Tuple[bool, List[Tuple[int, int, int, int, int]]]:
        mismatches: List[Tuple[int, int, int, int, int]] = []
        for p_idx, angle_targets in targets.items():
            if p_idx >= self.num_panels:
                mismatches.append((p_idx, -999, 0, 0, 0))
                continue
            row = self.grid[p_idx]
            counts: Dict[int, int] = {deg: 0 for deg in ANGLE_VALUES}
            for v in row:
                if v == "-":
                    continue
                deg = int(v)
                counts[deg] = counts.get(deg, 0) + 1
            for angle_deg, target in angle_targets.items():
                actual = counts.get(angle_deg, 0)
                if actual != target:
                    mismatches.append((p_idx, angle_deg, target, actual, actual - target))
        return len(mismatches) == 0, mismatches
