#!/usr/bin/env python3
"""
Diagnostic script to compare Solver vs Audit symmetry truth vs physical stack.

Scenario:
- Master sequence is perfectly symmetric.
- Panel targets: {0: 40 plies, 1: 38 plies, 2: 36 plies}.
- Priority vector forces the earliest plies (top surface) to drop first,
  so Panels 2/3 lose top plies but keep the bottom mirrors (intentional asymmetry).

Checks:
1) Solver: _panel_symmetry_penalty result.
2) Audit: run_full_audit symmetry rule result.
3) Physical: printed stack for Panel 2 (38 plies) top/bottom comparison.
"""

import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import audit_engine
from core.matrix_model import ANGLE_TO_CODE, MasterSequence, PriorityVector
from solver.fitness_vectorized import _compact_panels, _panel_symmetry_penalty
from solver.topology import generate_topology


def _print_section(title: str) -> None:
    line = "=" * 80
    print(f"\n{line}\n{title}\n{line}")


def build_symmetric_master(max_plies: int = 40) -> MasterSequence:
    """
    Build a symmetric master sequence using a repeating 0/90/45/-45 motif.
    """
    half_len = max_plies // 2
    base_pattern = np.array([0, 90, 45, -45], dtype=np.int8)
    half = np.tile(base_pattern, half_len // base_pattern.size + 1)[:half_len]
    master_angles = np.concatenate([half, half[::-1]])
    return MasterSequence(master_angles)


def build_priority_vector(max_plies: int, symmetry_mode: bool = True) -> PriorityVector:
    """
    Create a priority vector for testing.

    Args:
        max_plies: Full size of the master sequence
        symmetry_mode: If True, use half-vector for symmetric pair dropping

    Returns:
        PriorityVector: Configured priority vector
    """
    if symmetry_mode:
        # Use center-out distribution with symmetry mode
        # This guarantees topological symmetry
        return PriorityVector.center_out(
            max_plies,
            surface_priority=0.9,  # Allow some surface dropping for testing
            core_priority=0.1,
            symmetry_mode=True
        )
    else:
        # Original behavior: linear gradient (intentional asymmetry)
        values = np.linspace(0.0, 1.0, max_plies, dtype=np.float64)
        return PriorityVector(values, surface_priority=0.0)


def build_audit_grid(master_seq: MasterSequence, mask: np.ndarray) -> np.ndarray:
    """
    Convert master angles + drop mask to audit grid (plies x panels) with codes.
    """
    num_panels, max_plies = mask.shape
    grid = np.full((max_plies, num_panels), -2, dtype=np.int8)

    for panel_idx in range(num_panels):
        for ply_idx in range(max_plies):
            if mask[panel_idx, ply_idx]:
                angle = int(master_seq.angles[ply_idx])
                code = ANGLE_TO_CODE[angle]
                grid[ply_idx, panel_idx] = np.int8(code)

    return grid


def main() -> None:
    max_plies = 40
    panel_counts = {0: 40, 1: 38, 2: 36}

    master_seq = build_symmetric_master(max_plies)

    # Test with symmetry mode ENABLED (Phase 11 - Hemi-Helix)
    print("\n" + "=" * 80)
    print("PHASE 11 TEST: Hemi-Helix (Symmetry Mode ENABLED)")
    print("=" * 80)
    priority_vec = build_priority_vector(max_plies, symmetry_mode=True)

    # Pass proper objects to generate_topology
    mask = generate_topology(master_seq, priority_vec, panel_counts)

    _print_section("Scenario Reconstruction")
    print(f"Master plies: {max_plies}")
    print(f"Master symmetric: {np.array_equal(master_seq.angles, master_seq.angles[::-1])}")
    print(f"Panel ply targets: {panel_counts}")
    for idx, row in enumerate(mask):
        dropped = np.where(~row)[0].tolist()
        print(f"Panel {idx + 1} keep count = {row.sum()}, dropped indices = {dropped}")

    # Solver truth
    compacted, valid_mask, counts = _compact_panels(mask, master_seq.angles)
    sym_penalty = _panel_symmetry_penalty(compacted, valid_mask, counts)

    _print_section("Solver Symmetry Check (_panel_symmetry_penalty)")
    for panel_idx, penalty in enumerate(sym_penalty):
        print(f"Panel {panel_idx + 1}: penalty = {penalty}")

    # Audit truth
    grid = build_audit_grid(master_seq, mask)
    audit_results = audit_engine.run_full_audit(grid)
    sym_result = audit_results["results"]["symmetry"]

    _print_section("Audit Engine Symmetry Check")
    print(f"Passed: {sym_result.passed}")
    print(f"Score:  {sym_result.score}/100")
    for detail in sym_result.details[:5]:
        print(f"- {detail}")
    if len(sym_result.details) > 5:
        print(f"... {len(sym_result.details) - 5} more details")

    # Physical stack truth for Panel 2 (index 1 -> 38 plies)
    inspect_panel = 1
    stack_len = counts[inspect_panel]
    physical_stack = compacted[inspect_panel, :stack_len]
    is_symmetric = np.array_equal(physical_stack, physical_stack[::-1])

    _print_section("Physical Stack (Panel 2 -> 38 plies)")
    print(f"Is symmetric? {is_symmetric}")
    print(f"Top 5 plies:    {physical_stack[:5].tolist()}")
    print(f"Bottom 5 plies: {physical_stack[-5:].tolist()}")
    print(f"First vs last ply match? {physical_stack[0] == physical_stack[-1]}")


if __name__ == "__main__":
    main()
