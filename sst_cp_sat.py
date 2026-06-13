"""Backward-compatible CP-SAT facade for legacy imports.

New code should prefer importing from `sst.model`, `sst.rules`, and `sst.solve`.
This module remains intentionally import-compatible for existing scripts, tests,
and documentation.
"""

from __future__ import annotations

import math
import time
import unittest
from typing import Dict, List, Optional, Sequence, Set, Tuple

from ortools.sat.python import cp_model

from sst.model.normalization import normalize_targets
from sst.model.types import ANGLE_INDEX, ANGLE_STRINGS, RuleConfig, SSTSolution
from sst.model.adjacency import build_adjacency
from sst.model.constraints import add_core_constraints
from sst.model.helpers import scale_lexicographic_tiers
from sst.model.variables import build_variables
from sst.rules.base import (
    Rule,
    _bool_and,  # noqa: F401 - legacy facade re-export
    _bool_eq,  # noqa: F401 - legacy facade re-export
    _bool_neq,  # noqa: F401 - legacy facade re-export
    _bool_or,  # noqa: F401 - legacy facade re-export
    _enforce_if,  # noqa: F401 - legacy facade re-export
    _normalize_angle_value,
    _pct_to_fraction,  # noqa: F401 - legacy facade re-export
)
from sst.rules.balance import BalanceRule
from sst.rules.buckling import BucklingPlacementRule
from sst.rules.coupling import CouplingRule
from sst.rules.dropoff_package import DropOffPackageRule
from sst.rules.dropoff_pairing import DropOffPairingRule
from sst.rules.dropoff_strategy import DropOffStrategyRule
from sst.rules.dropoff_symmetry import DropOffSymmetryRule
from sst.rules.dropoff_uniform import DropOffUniformRule
from sst.rules.external_plies import ExternalPliesRule
from sst.rules.general_disorientation import GeneralDisorientationRule
from sst.rules.interlaminar import InterlaminarShearRule
from sst.rules.lateral_bending import LateralBendingRule
from sst.rules.max_grouping import MaxGroupingRule
from sst.rules.no_surface_drop import NoSurfaceDropRule
from sst.rules.orientation_percentage import OrientationPercentageRule
from sst.rules.regular_distribution import RegularDistributionRule
from sst.rules.same_angle_adjacency import SameAngleAdjacencyRule
from sst.rules.symmetry import SymmetryRule
from sst.solve.problem import SSTProblem
from sst.solve.benchmark import run_benchmarks
from sst.solve.pareto import run_scenario_a_interlaminar_check, run_scenario_a_pareto


def _angle_to_str(index: int) -> str:
    return ANGLE_STRINGS[index]


def _normalize_targets_for_validation(
    targets: Optional[Sequence[object]], panel_count: int
) -> List[List[int]]:
    return normalize_targets(targets, panel_count, missing="empty")


def validate_solution(
    T: Sequence[int],
    grid: List[List[str]],
    locks: Optional[Dict[Tuple[int, int], object]] = None,
    targets: Optional[Sequence[object]] = None,
    expected_rule_counts: Optional[Dict[str, int]] = None,
) -> List[str]:
    errors = []
    locks = locks or {}
    P = len(T)
    R = max(T) if T else 0

    if len(grid) != R:
        errors.append(f"Grid row count {len(grid)} does not match R={R}.")
        return errors
    for row in grid:
        if len(row) != P:
            errors.append("Grid column count does not match panel count.")
            return errors

    allowed = set(ANGLE_STRINGS + ["DROP"])
    for r in range(R):
        for p in range(P):
            val = grid[r][p]
            if val not in allowed:
                errors.append(f"Illegal value at ({r},{p}): {val}.")

    for p in range(P):
        count = sum(1 for r in range(R) if grid[r][p] != "DROP")
        if count != T[p]:
            errors.append(f"Ply count mismatch in panel {p}: {count} != {T[p]}.")

    for r in range(R):
        for p in range(P - 1):
            left_active = grid[r][p] != "DROP"
            right_active = grid[r][p + 1] != "DROP"
            if left_active < right_active:
                errors.append(f"Monotonicity violated at ({r},{p}).")

    if targets is not None:
        norm_targets = _normalize_targets_for_validation(targets, P)
        for p in range(P):
            counts = {angle: 0 for angle in ANGLE_STRINGS}
            for r in range(R):
                val = grid[r][p]
                if val != "DROP":
                    counts[val] += 1
            for a, angle in enumerate(ANGLE_STRINGS):
                target = norm_targets[p][a]
                if counts[angle] != target:
                    errors.append(
                        f"Target mismatch panel {p} angle {angle}: {counts[angle]} != {target}."
                    )

    for (r, p), value in locks.items():
        if r < 0 or r >= R or p < 0 or p >= P:
            errors.append(f"Lock index out of bounds ({r},{p}).")
            continue
        idx = _normalize_angle_value(value)
        expected = "DROP" if idx is None else _angle_to_str(idx)
        if grid[r][p] != expected:
            errors.append(f"Lock mismatch at ({r},{p}): {grid[r][p]} != {expected}.")

    shear_bad = 0
    coupling_bad = 0
    for p in range(P):
        active_rows = [r for r in range(R) if grid[r][p] != "DROP"]
        for i in range(len(active_rows) - 1):
            r = active_rows[i]
            k = active_rows[i + 1]
            angle_r = grid[r][p]
            angle_k = grid[k][p]
            if {angle_r, angle_k} == {"0", "90"}:
                shear_bad += 1
        for idx, r in enumerate(active_rows):
            angle = grid[r][p]
            if angle not in ("+45", "-45"):
                continue
            opposite = "-45" if angle == "+45" else "+45"
            prev_angle = grid[active_rows[idx - 1]][p] if idx > 0 else None
            next_angle = (
                grid[active_rows[idx + 1]][p] if idx + 1 < len(active_rows) else None
            )
            if not ((prev_angle == opposite) or (next_angle == opposite)):
                coupling_bad += 1

    if expected_rule_counts:
        expected_shear = expected_rule_counts.get("InterlaminarShear")
        if expected_shear is not None and expected_shear != shear_bad:
            errors.append(
                f"InterlaminarShear count mismatch: {shear_bad} != {expected_shear}."
            )
        expected_coupling = expected_rule_counts.get("Coupling")
        if expected_coupling is not None and expected_coupling != coupling_bad:
            errors.append(
                f"Coupling count mismatch: {coupling_bad} != {expected_coupling}."
            )

    return errors


__all__ = [
    "ANGLE_INDEX",
    "ANGLE_STRINGS",
    "BalanceRule",
    "BucklingPlacementRule",
    "CouplingRule",
    "Dict",
    "DropOffPackageRule",
    "DropOffPairingRule",
    "DropOffStrategyRule",
    "DropOffSymmetryRule",
    "DropOffUniformRule",
    "ExternalPliesRule",
    "GeneralDisorientationRule",
    "InterlaminarShearRule",
    "LateralBendingRule",
    "List",
    "MaxGroupingRule",
    "NoSurfaceDropRule",
    "Optional",
    "OrientationPercentageRule",
    "RegularDistributionRule",
    "Rule",
    "RuleConfig",
    "SSTProblem",
    "SSTSolution",
    "SameAngleAdjacencyRule",
    "Sequence",
    "Set",
    "SymmetryRule",
    "Tuple",
    "build_adjacency",
    "add_core_constraints",
    "build_variables",
    "cp_model",
    "math",
    "run_benchmarks",
    "run_scenario_a_interlaminar_check",
    "run_scenario_a_pareto",
    "scale_lexicographic_tiers",
    "time",
    "unittest",
    "validate_solution",
]


if __name__ == "__main__":
    import sys
    from sst.cli import main as cli_main

    cli_main(test_module="__main__", solver_module=sys.modules["__main__"])
