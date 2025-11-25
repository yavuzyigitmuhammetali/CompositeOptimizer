"""
Audit Engine for Composite Laminate Stacking Sequence Table (SST) Validation
==============================================================================

DO-178C Safety-Critical Implementation
Independent Quality Assurance Inspector for Boeing Certification

Author: Senior Aerospace Software Engineer
Purpose: Double Validation System - Independent verification of SST against Gold Standard rules

This module operates independently of the optimization software's internal logic.
It validates final SST output against 15 aerospace industry standard rules.

Grid Format:
    - Rows (i): Ply indices (0 = Top/OML surface)
    - Columns (j): Panel/Zone indices
    - Values: 0(0°), 1(90°), 2(+45°), 3(-45°), -2(DROP), -1(FREE/ERROR)
"""

import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
from enum import Enum


class Severity(Enum):
    """Validation severity levels for DO-178C compliance"""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass
class ValidationResult:
    """
    Structured validation result for a single rule check.

    Attributes:
        rule_name: Human-readable name of the validation rule
        passed: Boolean indicating if rule validation passed
        score: Numeric score from 0.0 (complete failure) to 100.0 (perfect)
        severity: Criticality level of any violations found
        details: List of human-readable error messages with specific locations
    """
    rule_name: str
    passed: bool
    score: float
    severity: str
    details: List[str] = field(default_factory=list)

    def __post_init__(self):
        """Ensure score is clamped to valid range"""
        self.score = max(0.0, min(100.0, self.score))


class SSTAuditor:
    """
    Independent Quality Assurance Inspector for Stacking Sequence Tables.

    This class implements 15 aerospace industry standard validation rules
    for composite laminate design. Each rule is implemented as an independent
    method with detailed error reporting.

    Design Philosophy:
        - Accuracy over speed
        - Detailed error reporting
        - Complete independence from optimization logic
        - Defensive programming with extensive edge case handling
    """

    # Angle mappings for human-readable output
    ANGLE_MAP = {0: "0°", 1: "90°", 2: "+45°", 3: "-45°", -2: "DROP", -1: "FREE"}
    ANGLE_VALUES = {0: 0, 1: 90, 2: 45, 3: -45}

    def __init__(self, grid: np.ndarray, config: Optional[Dict] = None):
        """
        Initialize the auditor with SST grid and configuration.

        Args:
            grid: 2D NumPy array (plies x panels) with int8 values
            config: Optional configuration dictionary for thresholds
        """
        self.grid = grid.astype(np.int8)
        self.num_plies, self.num_panels = grid.shape

        # Default configuration (Boeing/Airbus standard values)
        self.config = {
            'max_contiguous': 3,
            'max_angle_jump': 45,
            'min_percentage_per_angle': 10.0,
            'grouping_proximity': 2,
            'max_drops_per_boundary': 2,
            'max_delta_n': 4,
            'outer_zone_percentage': 10.0,
            'max_bridge_gap': 5
        }

        if config:
            self.config.update(config)

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _get_physical_stack(self, panel_idx: int) -> Tuple[List[int], List[int]]:
        """
        Extract physical ply stack for a panel (excluding drops).

        Args:
            panel_idx: Panel column index

        Returns:
            Tuple of (physical_plies, original_indices)
        """
        column = self.grid[:, panel_idx]
        physical_plies = []
        original_indices = []

        for i, ply in enumerate(column):
            if ply >= 0:  # Not a drop (-2) or free (-1)
                physical_plies.append(int(ply))
                original_indices.append(i)

        return physical_plies, original_indices

    def _get_panel_thickness(self, panel_idx: int) -> int:
        """Get number of physical plies in a panel"""
        physical_stack, _ = self._get_physical_stack(panel_idx)
        return len(physical_stack)

    def _find_thickest_panel(self) -> int:
        """Find the index of the thickest panel (Master panel)"""
        thicknesses = [self._get_panel_thickness(j) for j in range(self.num_panels)]
        return int(np.argmax(thicknesses))

    def _get_angle_difference(self, angle1: int, angle2: int) -> int:
        """
        Calculate minimum angle difference between two ply orientations.

        Args:
            angle1, angle2: Ply type codes (0, 1, 2, 3)

        Returns:
            Minimum angle difference in degrees
        """
        if angle1 < 0 or angle2 < 0:  # Drops or free
            return 0

        deg1 = self.ANGLE_VALUES.get(angle1, 0)
        deg2 = self.ANGLE_VALUES.get(angle2, 0)

        # Handle 45° plies specially
        if angle1 == 2 or angle1 == 3:  # +45 or -45
            deg1 = 45
        if angle2 == 2 or angle2 == 3:
            deg2 = 45

        diff = abs(deg1 - deg2)
        return min(diff, 180 - diff)

    # =========================================================================
    # RULE 1: SYMMETRY
    # =========================================================================

    def _check_symmetry(self) -> ValidationResult:
        """
        Validate mirror symmetry around mid-plane for each panel.

        For each panel's active stack (excluding drops), verify that plies
        mirror around the centerline. Handles both even and odd ply counts.

        Scoring: 100 if perfect, -20 per asymmetric pair
        """
        details = []
        total_violations = 0

        for panel_idx in range(self.num_panels):
            physical_stack, original_indices = self._get_physical_stack(panel_idx)

            if len(physical_stack) == 0:
                details.append(f"Panel {panel_idx + 1}: Empty stack (no physical plies)")
                continue

            n = len(physical_stack)
            violations_this_panel = 0

            # Check pairs from outside to center
            for i in range(n // 2):
                top_ply = physical_stack[i]
                bottom_ply = physical_stack[n - 1 - i]

                if top_ply != bottom_ply:
                    violations_this_panel += 1
                    total_violations += 1
                    details.append(
                        f"Panel {panel_idx + 1}: Asymmetry at physical position {i} "
                        f"(grid row {original_indices[i]}) = {self.ANGLE_MAP[top_ply]} vs "
                        f"position {n-1-i} (grid row {original_indices[n-1-i]}) = "
                        f"{self.ANGLE_MAP[bottom_ply]}"
                    )

            # For odd counts, middle ply can be anything (no pair to check)
            if n % 2 == 1 and violations_this_panel == 0:
                mid_idx = n // 2
                details.append(
                    f"Panel {panel_idx + 1}: Symmetric (odd count, middle ply at "
                    f"grid row {original_indices[mid_idx]})"
                )

        score = max(0.0, 100.0 - (total_violations * 20.0))
        passed = score >= 95.0
        severity = Severity.CRITICAL.value if not passed else Severity.INFO.value

        if passed and not details:
            details.append("All panels are perfectly symmetric")

        return ValidationResult(
            rule_name="Symmetry",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 2: BALANCE
    # =========================================================================

    def _check_balance(self) -> ValidationResult:
        """
        Validate that +45° and -45° ply counts are equal in each panel.

        Scoring: 100 if diff <= 1, -10 per excess ply difference
        """
        details = []
        total_penalty = 0

        for panel_idx in range(self.num_panels):
            physical_stack, _ = self._get_physical_stack(panel_idx)

            count_plus45 = physical_stack.count(2)
            count_minus45 = physical_stack.count(3)
            diff = abs(count_plus45 - count_minus45)

            if diff > 1:
                total_penalty += (diff - 1) * 10
                details.append(
                    f"Panel {panel_idx + 1}: Imbalance of {diff} plies "
                    f"(+45°: {count_plus45}, -45°: {count_minus45})"
                )
            elif diff == 1:
                details.append(
                    f"Panel {panel_idx + 1}: Minor imbalance of 1 ply (acceptable) "
                    f"(+45°: {count_plus45}, -45°: {count_minus45})"
                )

        score = max(0.0, 100.0 - total_penalty)
        passed = score >= 90.0
        severity = Severity.WARNING.value if not passed else Severity.INFO.value

        if passed and not details:
            details.append("All panels are perfectly balanced")

        return ValidationResult(
            rule_name="Balance",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 3: CONTIGUITY
    # =========================================================================

    def _check_contiguity(self) -> ValidationResult:
        """
        Validate maximum consecutive identical plies <= 3.

        Drops break the sequence. Only physical plies are counted.

        Scoring: 100 if max <= 3, 0 if >= 5, gradient between
        """
        details = []
        max_streak_overall = 0

        for panel_idx in range(self.num_panels):
            physical_stack, original_indices = self._get_physical_stack(panel_idx)

            if len(physical_stack) == 0:
                continue

            max_streak_panel = 1
            current_streak = 1
            current_ply = physical_stack[0]
            streak_start_idx = 0

            for i in range(1, len(physical_stack)):
                if physical_stack[i] == current_ply:
                    current_streak += 1
                else:
                    if current_streak > max_streak_panel:
                        max_streak_panel = current_streak
                        if current_streak > self.config['max_contiguous']:
                            details.append(
                                f"Panel {panel_idx + 1}: {current_streak} consecutive "
                                f"{self.ANGLE_MAP[current_ply]} plies starting at "
                                f"physical position {streak_start_idx} "
                                f"(grid row {original_indices[streak_start_idx]})"
                            )
                    current_ply = physical_stack[i]
                    current_streak = 1
                    streak_start_idx = i

            # Check final streak
            if current_streak > max_streak_panel:
                max_streak_panel = current_streak
                if current_streak > self.config['max_contiguous']:
                    details.append(
                        f"Panel {panel_idx + 1}: {current_streak} consecutive "
                        f"{self.ANGLE_MAP[current_ply]} plies starting at "
                        f"physical position {streak_start_idx} "
                        f"(grid row {original_indices[streak_start_idx]})"
                    )

            max_streak_overall = max(max_streak_overall, max_streak_panel)

        # Scoring: 100 if <= 3, 0 if >= 5, gradient between
        if max_streak_overall <= self.config['max_contiguous']:
            score = 100.0
        elif max_streak_overall >= 5:
            score = 0.0
        else:
            # Linear interpolation between 3 and 5
            score = 100.0 - ((max_streak_overall - 3) * 50.0)

        passed = score >= 90.0
        severity = Severity.CRITICAL.value if score < 50.0 else Severity.WARNING.value

        if passed and not details:
            details.append(f"All contiguous sequences <= {self.config['max_contiguous']}")

        return ValidationResult(
            rule_name="Contiguity",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 4: DISORIENTATION
    # =========================================================================

    def _check_disorientation(self) -> ValidationResult:
        """
        Validate maximum angle jump between adjacent physical plies is 45°.

        A 90° jump (e.g., 0° -> 90°) is a critical failure.

        Scoring: 0 if any 90° jump, 100 otherwise
        """
        details = []
        has_90_jump = False

        for panel_idx in range(self.num_panels):
            physical_stack, original_indices = self._get_physical_stack(panel_idx)

            for i in range(len(physical_stack) - 1):
                ply1 = physical_stack[i]
                ply2 = physical_stack[i + 1]

                angle_diff = self._get_angle_difference(ply1, ply2)

                if angle_diff > self.config['max_angle_jump']:
                    has_90_jump = True
                    details.append(
                        f"Panel {panel_idx + 1}: {angle_diff}° jump from "
                        f"{self.ANGLE_MAP[ply1]} to {self.ANGLE_MAP[ply2]} "
                        f"between physical positions {i} and {i+1} "
                        f"(grid rows {original_indices[i]} to {original_indices[i+1]})"
                    )

        score = 0.0 if has_90_jump else 100.0
        passed = score == 100.0
        severity = Severity.CRITICAL.value if not passed else Severity.INFO.value

        if passed:
            details.append("All angle transitions <= 45°")

        return ValidationResult(
            rule_name="Disorientation",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 5: 10% RULE
    # =========================================================================

    def _check_10_percent_rule(self) -> ValidationResult:
        """
        Validate each angle (0°, 90°, +45°, -45°) is >= 10% of panel thickness.

        This is a hard constraint - binary pass/fail.
        """
        details = []
        all_passed = True

        for panel_idx in range(self.num_panels):
            physical_stack, _ = self._get_physical_stack(panel_idx)
            thickness = len(physical_stack)

            if thickness == 0:
                details.append(f"Panel {panel_idx + 1}: Empty stack, cannot validate")
                continue

            min_count = max(1, int(np.ceil(thickness * self.config['min_percentage_per_angle'] / 100.0)))

            angle_counts = {
                0: physical_stack.count(0),
                1: physical_stack.count(1),
                2: physical_stack.count(2),
                3: physical_stack.count(3)
            }

            for angle_code, count in angle_counts.items():
                percentage = (count / thickness) * 100.0

                if count < min_count:
                    all_passed = False
                    details.append(
                        f"Panel {panel_idx + 1}: {self.ANGLE_MAP[angle_code]} has only {count} plies "
                        f"({percentage:.1f}%), needs >= {min_count} "
                        f"({self.config['min_percentage_per_angle']}%)"
                    )

        score = 100.0 if all_passed else 0.0
        passed = all_passed
        severity = Severity.CRITICAL.value if not passed else Severity.INFO.value

        if passed:
            details.append("All panels meet 10% minimum for each angle")

        return ValidationResult(
            rule_name="10% Rule",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 6: DAMAGE TOLERANCE (DAMTOL)
    # =========================================================================

    def _check_damage_tolerance(self) -> ValidationResult:
        """
        Validate top and bottom physical plies are NOT 0°.

        0° surface plies are vulnerable to impact damage.
        """
        details = []
        all_passed = True

        for panel_idx in range(self.num_panels):
            physical_stack, original_indices = self._get_physical_stack(panel_idx)

            if len(physical_stack) == 0:
                details.append(f"Panel {panel_idx + 1}: Empty stack")
                continue

            # Check top surface (OML)
            if physical_stack[0] == 0:
                all_passed = False
                details.append(
                    f"Panel {panel_idx + 1}: Top surface (grid row {original_indices[0]}) "
                    f"is 0° - DAMTOL violation"
                )

            # Check bottom surface (IML)
            if physical_stack[-1] == 0:
                all_passed = False
                details.append(
                    f"Panel {panel_idx + 1}: Bottom surface (grid row {original_indices[-1]}) "
                    f"is 0° - DAMTOL violation"
                )

        score = 100.0 if all_passed else 0.0
        passed = all_passed
        severity = Severity.CRITICAL.value if not passed else Severity.INFO.value

        if passed:
            details.append("All surface plies meet damage tolerance requirements")

        return ValidationResult(
            rule_name="Damage Tolerance",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 7: GROUPING
    # =========================================================================

    def _check_grouping(self) -> ValidationResult:
        """
        Validate each +45° ply has a -45° ply within ±2 positions (and vice versa).

        Scoring: Percentage of 45° plies that are successfully paired
        """
        details = []
        total_45_plies = 0
        paired_45_plies = 0

        for panel_idx in range(self.num_panels):
            physical_stack, original_indices = self._get_physical_stack(panel_idx)

            for i, ply in enumerate(physical_stack):
                if ply == 2 or ply == 3:  # +45 or -45
                    total_45_plies += 1
                    target_ply = 3 if ply == 2 else 2  # Opposite 45

                    # Search within proximity window
                    proximity = self.config['grouping_proximity']
                    start = max(0, i - proximity)
                    end = min(len(physical_stack), i + proximity + 1)

                    found_pair = False
                    for j in range(start, end):
                        if j != i and physical_stack[j] == target_ply:
                            found_pair = True
                            paired_45_plies += 1
                            break

                    if not found_pair:
                        details.append(
                            f"Panel {panel_idx + 1}: {self.ANGLE_MAP[ply]} at physical position {i} "
                            f"(grid row {original_indices[i]}) has no {self.ANGLE_MAP[target_ply]} "
                            f"within ±{proximity} positions"
                        )

        if total_45_plies > 0:
            score = (paired_45_plies / total_45_plies) * 100.0
        else:
            score = 100.0
            details.append("No 45° plies to check")

        passed = score >= 80.0
        severity = Severity.WARNING.value if not passed else Severity.INFO.value

        if passed and total_45_plies > 0 and not details:
            details.append("All 45° plies are properly grouped")

        return ValidationResult(
            rule_name="Grouping",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 8: GUIDE-BASED DESIGN
    # =========================================================================

    def _check_guide_based_design(self) -> ValidationResult:
        """
        Validate all panels are proper subsets of the thickest (Master) panel.

        A child panel can only have the same angle or DROP at each grid index.
        Changing angle is forbidden (mutation).
        """
        details = []
        all_passed = True

        master_idx = self._find_thickest_panel()
        master_column = self.grid[:, master_idx]

        details.append(f"Master panel: {master_idx}")

        for panel_idx in range(self.num_panels):
            if panel_idx == master_idx:
                continue

            panel_column = self.grid[:, panel_idx]

            for row_idx in range(self.num_plies):
                master_ply = master_column[row_idx]
                panel_ply = panel_column[row_idx]

                # Valid transitions: same angle, or drop
                if panel_ply == master_ply:
                    continue  # Same angle - OK
                elif panel_ply == -2:
                    continue  # Drop - OK
                elif master_ply == -2 and panel_ply >= 0:
                    # Master has drop, child has ply - VIOLATION
                    all_passed = False
                    details.append(
                        f"Panel {panel_idx + 1}, Row {row_idx}: Has {self.ANGLE_MAP[panel_ply]} "
                        f"but master has DROP - ply addition not allowed"
                    )
                elif master_ply >= 0 and panel_ply >= 0 and panel_ply != master_ply:
                    # Angle mutation - VIOLATION
                    all_passed = False
                    details.append(
                        f"Panel {panel_idx + 1}, Row {row_idx}: Angle mutation from "
                        f"{self.ANGLE_MAP[master_ply]} (master) to "
                        f"{self.ANGLE_MAP[panel_ply]} - not allowed"
                    )

        score = 100.0 if all_passed else 0.0
        passed = all_passed
        severity = Severity.CRITICAL.value if not passed else Severity.INFO.value

        if passed:
            details.append("All panels are valid subsets of master panel")

        return ValidationResult(
            rule_name="Guide-Based Design",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 9: GLOBAL CONTINUITY
    # =========================================================================

    def _check_global_continuity(self) -> ValidationResult:
        """
        Validate if a ply exists in a thin panel, it MUST exist in all thicker panels.

        This ensures structural continuity from thin to thick regions.
        """
        details = []
        all_passed = True

        # Get thickness for each panel
        thicknesses = [(j, self._get_panel_thickness(j)) for j in range(self.num_panels)]
        thicknesses.sort(key=lambda x: x[1])  # Sort by thickness

        # For each row, track which panels have it as physical ply
        for row_idx in range(self.num_plies):
            panels_with_ply = []

            for panel_idx in range(self.num_panels):
                if self.grid[row_idx, panel_idx] >= 0:  # Physical ply
                    panels_with_ply.append(panel_idx)

            if len(panels_with_ply) <= 1:
                continue  # No continuity to check

            # Get thicknesses of panels with this ply
            panels_with_thickness = [(p, self._get_panel_thickness(p)) for p in panels_with_ply]
            panels_with_thickness.sort(key=lambda x: x[1])

            # Check if all thicker panels have the ply
            for i in range(len(panels_with_thickness) - 1):
                thin_panel, thin_thick = panels_with_thickness[i]

                # Check all thicker panels
                for panel_idx in range(self.num_panels):
                    if panel_idx in panels_with_ply:
                        continue  # Already has it

                    panel_thickness = self._get_panel_thickness(panel_idx)
                    if panel_thickness > thin_thick:
                        # This panel is thicker but doesn't have the ply
                        all_passed = False
                        details.append(
                            f"Row {row_idx}: Exists in panel {thin_panel} "
                            f"(thickness {thin_thick}) but missing in thicker panel "
                            f"{panel_idx} (thickness {panel_thickness})"
                        )

        score = 100.0 if all_passed else 0.0
        passed = all_passed
        severity = Severity.CRITICAL.value if not passed else Severity.INFO.value

        if passed:
            details.append("Global continuity maintained across all panels")

        return ValidationResult(
            rule_name="Global Continuity",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 10: STAGGERING
    # =========================================================================

    def _check_staggering(self) -> ValidationResult:
        """
        Validate drops are properly staggered.

        If ply i drops at panel j, then ply i±1 should not drop at panel j.
        Prevents "clumped" drops that create stress concentrations.
        """
        details = []
        violations = 0

        for panel_idx in range(self.num_panels):
            column = self.grid[:, panel_idx]

            for row_idx in range(self.num_plies):
                if column[row_idx] == -2:  # This ply is dropped
                    # Check adjacent rows
                    if row_idx > 0 and column[row_idx - 1] == -2:
                        violations += 1
                        details.append(
                            f"Panel {panel_idx + 1}: Rows {row_idx-1} and {row_idx} "
                            f"both dropped (vertical clumping)"
                        )

                    if row_idx < self.num_plies - 1 and column[row_idx + 1] == -2:
                        violations += 1
                        details.append(
                            f"Panel {panel_idx + 1}: Rows {row_idx} and {row_idx+1} "
                            f"both dropped (vertical clumping)"
                        )

        # Deduct 10 points per violation
        score = max(0.0, 100.0 - (violations * 10.0))
        passed = score >= 80.0
        severity = Severity.WARNING.value if not passed else Severity.INFO.value

        if passed and not details:
            details.append("Drops are properly staggered")

        return ValidationResult(
            rule_name="Staggering",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 11: LEAF-IN DROP STRATEGY
    # =========================================================================

    def _check_leaf_in_drop_strategy(self) -> ValidationResult:
        """
        Validate drops occur closer to mid-plane than surface.

        Penalize drops in outer 10% of laminate thickness.
        """
        details = []
        violations = 0

        for panel_idx in range(self.num_panels):
            thickness = self._get_panel_thickness(panel_idx)
            if thickness == 0:
                continue

            outer_zone_size = max(1, int(np.ceil(thickness * self.config['outer_zone_percentage'] / 100.0)))
            column = self.grid[:, panel_idx]

            # Find physical ply boundaries (first and last physical ply)
            physical_indices = [i for i in range(self.num_plies) if column[i] >= 0]
            if len(physical_indices) < 2:
                continue

            first_ply_idx = physical_indices[0]
            last_ply_idx = physical_indices[-1]

            # Check drops in outer zones
            for row_idx in range(self.num_plies):
                if column[row_idx] == -2:
                    # Calculate distance from surfaces
                    dist_from_top = row_idx - first_ply_idx
                    dist_from_bottom = last_ply_idx - row_idx

                    if dist_from_top < outer_zone_size or dist_from_bottom < outer_zone_size:
                        violations += 1
                        details.append(
                            f"Panel {panel_idx + 1}, Row {row_idx}: Drop in outer zone "
                            f"(distance from top: {dist_from_top}, "
                            f"from bottom: {dist_from_bottom})"
                        )

        score = max(0.0, 100.0 - (violations * 15.0))
        passed = score >= 70.0
        severity = Severity.WARNING.value if not passed else Severity.INFO.value

        if passed and not details:
            details.append("Drops follow leaf-in strategy (mid-plane bias)")

        return ValidationResult(
            rule_name="Leaf-In Drop Strategy",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 12: MAX STOPPING
    # =========================================================================

    def _check_max_stopping(self) -> ValidationResult:
        """
        Validate maximum 2 plies drop at any single panel boundary.

        Count new drops when moving from panel j to j+1.
        """
        details = []
        all_passed = True

        for panel_idx in range(self.num_panels - 1):
            current_panel = self.grid[:, panel_idx]
            next_panel = self.grid[:, panel_idx + 1]

            drops_at_boundary = 0
            dropped_rows = []

            for row_idx in range(self.num_plies):
                # Count as drop if current has ply and next has drop
                if current_panel[row_idx] >= 0 and next_panel[row_idx] == -2:
                    drops_at_boundary += 1
                    dropped_rows.append(row_idx)

            if drops_at_boundary > self.config['max_drops_per_boundary']:
                all_passed = False
                details.append(
                    f"Boundary Panel {panel_idx + 1}→{panel_idx + 2}: "
                    f"{drops_at_boundary} drops (max allowed: {self.config['max_drops_per_boundary']}) "
                    f"at rows {dropped_rows}"
                )

        score = 100.0 if all_passed else 0.0
        passed = all_passed
        severity = Severity.CRITICAL.value if not passed else Severity.INFO.value

        if passed:
            details.append(f"All boundaries respect max {self.config['max_drops_per_boundary']} drops")

        return ValidationResult(
            rule_name="Max Stopping",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 13: COVERING RULE
    # =========================================================================

    def _check_covering_rule(self) -> ValidationResult:
        """
        Validate row 0 (OML) and last row (IML) are NEVER dropped in any panel.

        Surface integrity is critical for structural and aerodynamic performance.
        """
        details = []
        all_passed = True

        # Check row 0 (top surface)
        for panel_idx in range(self.num_panels):
            if self.grid[0, panel_idx] == -2:
                all_passed = False
                details.append(
                    f"Panel {panel_idx}: Row 0 (OML/top surface) is dropped - CRITICAL"
                )

        # Check last row (bottom surface)
        last_row = self.num_plies - 1
        for panel_idx in range(self.num_panels):
            if self.grid[last_row, panel_idx] == -2:
                all_passed = False
                details.append(
                    f"Panel {panel_idx}: Row {last_row} (IML/bottom surface) is dropped - CRITICAL"
                )

        score = 100.0 if all_passed else 0.0
        passed = all_passed
        severity = Severity.CRITICAL.value if not passed else Severity.INFO.value

        if passed:
            details.append("Surface plies (OML/IML) are intact on all panels")

        return ValidationResult(
            rule_name="Covering Rule",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 14: DELTA-N RULE
    # =========================================================================

    def _check_delta_n_rule(self) -> ValidationResult:
        """
        Validate thickness difference between adjacent panels <= max_delta_n (default 4).

        Prevents abrupt thickness changes that create stress concentrations.
        """
        details = []
        max_violation = 0

        for panel_idx in range(self.num_panels - 1):
            thickness_current = self._get_panel_thickness(panel_idx)
            thickness_next = self._get_panel_thickness(panel_idx + 1)
            delta = abs(thickness_current - thickness_next)

            if delta > self.config['max_delta_n']:
                max_violation = max(max_violation, delta - self.config['max_delta_n'])
                details.append(
                    f"Panels {panel_idx + 1}→{panel_idx + 2}: Thickness change of {delta} plies "
                    f"({thickness_current} → {thickness_next}) exceeds limit "
                    f"of {self.config['max_delta_n']}"
                )

        # Gradient penalty: -25 points per excess ply
        score = max(0.0, 100.0 - (max_violation * 25.0))
        passed = score >= 80.0
        severity = Severity.CRITICAL.value if score < 50.0 else Severity.WARNING.value

        if passed and not details:
            details.append(f"All thickness transitions <= {self.config['max_delta_n']} plies")

        return ValidationResult(
            rule_name="Delta-N Rule",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # RULE 15: INTERNAL CONTINUITY (BRIDGE)
    # =========================================================================

    def _check_internal_continuity(self) -> ValidationResult:
        """
        Validate no excessive drop gaps without continuous plies.

        For each horizontal "slice" (row), ensure we don't drop 5+ consecutive
        panels without a continuous ply bridging the gap.
        """
        details = []
        violations = 0

        for row_idx in range(self.num_plies):
            row = self.grid[row_idx, :]

            consecutive_drops = 0
            drop_start = None

            for panel_idx in range(self.num_panels):
                if row[panel_idx] == -2:  # Drop
                    if drop_start is None:
                        drop_start = panel_idx
                    consecutive_drops += 1
                else:  # Physical ply
                    if consecutive_drops >= self.config['max_bridge_gap']:
                        violations += 1
                        details.append(
                            f"Row {row_idx}: {consecutive_drops} consecutive drops "
                            f"(panels {drop_start} to {panel_idx-1}) - exceeds bridge limit "
                            f"of {self.config['max_bridge_gap']-1}"
                        )
                    consecutive_drops = 0
                    drop_start = None

            # Check if row ends with long drop sequence
            if consecutive_drops >= self.config['max_bridge_gap']:
                violations += 1
                details.append(
                    f"Row {row_idx}: {consecutive_drops} consecutive drops "
                    f"at end (panels {drop_start} to {self.num_panels-1})"
                )

        score = max(0.0, 100.0 - (violations * 20.0))
        passed = score >= 70.0
        severity = Severity.WARNING.value if not passed else Severity.INFO.value

        if passed and not details:
            details.append("Internal continuity maintained (no excessive bridge gaps)")

        return ValidationResult(
            rule_name="Internal Continuity",
            passed=passed,
            score=score,
            severity=severity,
            details=details
        )

    # =========================================================================
    # MASTER AUDIT ORCHESTRATOR
    # =========================================================================

    def run_full_audit(self) -> Dict[str, ValidationResult]:
        """
        Execute all 15 validation rules and return comprehensive results.

        Returns:
            Dictionary mapping rule names to ValidationResult objects
        """
        # Check for FREE plies (-1) - should not exist in final output
        free_plies = np.argwhere(self.grid == -1)
        if len(free_plies) > 0:
            print("WARNING: Found FREE plies (-1) in grid - these should not exist in final output")
            for row, col in free_plies:
                print(f"  Row {row}, Panel {col}")

        results = {
            'symmetry': self._check_symmetry(),
            'balance': self._check_balance(),
            'contiguity': self._check_contiguity(),
            'disorientation': self._check_disorientation(),
            'ten_percent_rule': self._check_10_percent_rule(),
            'damage_tolerance': self._check_damage_tolerance(),
            'grouping': self._check_grouping(),
            'guide_based_design': self._check_guide_based_design(),
            'global_continuity': self._check_global_continuity(),
            'staggering': self._check_staggering(),
            'leaf_in_drop_strategy': self._check_leaf_in_drop_strategy(),
            'max_stopping': self._check_max_stopping(),
            'covering_rule': self._check_covering_rule(),
            'delta_n_rule': self._check_delta_n_rule(),
            'internal_continuity': self._check_internal_continuity(),
        }

        return results


# =============================================================================
# CONVENIENCE FUNCTION
# =============================================================================

def run_full_audit(grid: np.ndarray, config: Optional[Dict] = None) -> Dict:
    """
    Convenience function to run complete audit on an SST grid.

    Args:
        grid: 2D NumPy array (plies x panels)
        config: Optional configuration overrides

    Returns:
        Dictionary containing:
            - 'results': Dict of ValidationResult objects
            - 'summary': Overall statistics
            - 'passed': Boolean indicating if all critical rules passed
    """
    auditor = SSTAuditor(grid, config)
    results = auditor.run_full_audit()

    # Calculate summary statistics
    total_rules = len(results)
    passed_rules = sum(1 for r in results.values() if r.passed)
    critical_failures = sum(1 for r in results.values()
                           if r.severity == Severity.CRITICAL.value and not r.passed)

    average_score = np.mean([r.score for r in results.values()])

    summary = {
        'total_rules': total_rules,
        'passed_rules': passed_rules,
        'failed_rules': total_rules - passed_rules,
        'critical_failures': critical_failures,
        'average_score': average_score,
        'overall_pass': critical_failures == 0 and passed_rules >= int(total_rules * 0.8)
    }

    return {
        'results': results,
        'summary': summary,
        'passed': summary['overall_pass']
    }


def print_audit_report(audit_results: Dict, verbose: bool = True):
    """
    Print a formatted audit report to console.

    Args:
        audit_results: Output from run_full_audit()
        verbose: If True, print all details; if False, only summary
    """
    print("=" * 80)
    print("SST VALIDATION AUDIT REPORT")
    print("=" * 80)
    print()

    summary = audit_results['summary']
    results = audit_results['results']

    # Print summary
    print("SUMMARY")
    print("-" * 80)
    print(f"Total Rules:         {summary['total_rules']}")
    print(f"Passed:              {summary['passed_rules']}")
    print(f"Failed:              {summary['failed_rules']}")
    print(f"Critical Failures:   {summary['critical_failures']}")
    print(f"Average Score:       {summary['average_score']:.2f}/100")
    print(f"Overall Status:      {'✓ PASS' if summary['overall_pass'] else '✗ FAIL'}")
    print()

    # Print individual rule results
    if verbose:
        print("DETAILED RESULTS")
        print("-" * 80)

        for rule_key, result in results.items():
            status_symbol = "✓" if result.passed else "✗"
            print(f"\n{status_symbol} {result.rule_name}")
            print(f"   Score: {result.score:.2f}/100 | Severity: {result.severity}")

            if result.details:
                for detail in result.details[:10]:  # Limit to first 10 details
                    print(f"   - {detail}")
                if len(result.details) > 10:
                    print(f"   ... and {len(result.details) - 10} more issues")

    print()
    print("=" * 80)


# =============================================================================
# MAIN ENTRY POINT FOR TESTING
# =============================================================================

if __name__ == "__main__":
    """
    Example usage and testing
    """
    # Create a sample SST grid (10 plies x 5 panels)
    sample_grid = np.array([
        [2, 2, 2, 2, 2],      # Row 0: +45° (OML)
        [3, 3, 3, 3, -2],     # Row 1: -45°
        [0, 0, 0, -2, -2],    # Row 2: 0°
        [1, 1, 1, -2, -2],    # Row 3: 90°
        [0, 0, -2, -2, -2],   # Row 4: 0° (mid-plane for even count)
        [0, 0, -2, -2, -2],   # Row 5: 0° (mid-plane mirror)
        [1, 1, 1, -2, -2],    # Row 6: 90°
        [0, 0, 0, -2, -2],    # Row 7: 0°
        [3, 3, 3, 3, -2],     # Row 8: -45°
        [2, 2, 2, 2, 2],      # Row 9: +45° (IML)
    ], dtype=np.int8)

    print("Running audit on sample SST grid...")
    print(f"Grid shape: {sample_grid.shape} (plies x panels)")
    print()

    audit_results = run_full_audit(sample_grid)
    print_audit_report(audit_results, verbose=True)
