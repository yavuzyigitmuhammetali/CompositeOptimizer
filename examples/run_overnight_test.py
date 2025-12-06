#!/usr/bin/env python3
"""
No-compromise overnight stress test for the CompositeOptimizer.

Configuration:
- 8 panels: 72 → 64 → 56 → 48 → 40 → 32 → 24 → 16 plies (aggressive taper).
- DISTRIBUTED strategy with HARD symmetry, HARD continuity, HARD covering, HARD targets.
- 1-in-4 spacing remains SOFT (high penalty) and 0° protection remains SOFT (material cost).

The script generates mathematically valid, symmetry- and continuity-friendly
target counts via a deterministic ramp-down algorithm, so all hard rules remain feasible.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

from composite_optimizer import CompositeOptimizer, DropStrategy, RuleConfig, Angle  # noqa: E402
from composite_optimizer.validation.validator import SSTValidator  # noqa: E402


# -----------------------------------------------------------------------------
# Scenario Helpers
# -----------------------------------------------------------------------------

def get_panel_thicknesses() -> List[int]:
    """Return the fixed 8-panel thickness profile."""
    return [72, 64, 56, 48, 40, 32, 24, 16]


def drop_counts_even(counts: Dict[int, int], drop_total: int) -> Dict[int, int]:
    """
    Drop plies in even, symmetry-friendly amounts with per-step pattern:
    - Try to drop 2x 90s (if available)
    - Then drop a balanced pair of ±45 (4 plies total)
    - Then drop 2x 0s
    
    This keeps mixes similar across panels while preserving symmetry/balance.
    """
    remaining = drop_total
    new_counts = dict(counts)
    min_counts = {
        Angle.DEG_0: 2,
        Angle.DEG_45: 2,
        Angle.DEG_M45: 2,
        Angle.DEG_90: 2,
    }

    def drop_angle(angle: int, qty: int) -> None:
        new_counts[angle] -= qty
        if new_counts[angle] < 0:
            raise ValueError(f"Cannot drop {qty} plies of angle {angle}: negative count.")

    while remaining > 0:
        progressed = False

        if (
            remaining >= 2
            and new_counts[Angle.DEG_90] - 2 >= min_counts[Angle.DEG_90]
        ):
            drop_angle(Angle.DEG_90, 2)
            remaining -= 2
            progressed = True

        if (
            remaining >= 4
            and new_counts[Angle.DEG_45] - 2 >= min_counts[Angle.DEG_45]
            and new_counts[Angle.DEG_M45] - 2 >= min_counts[Angle.DEG_M45]
        ):
            drop_angle(Angle.DEG_45, 2)
            drop_angle(Angle.DEG_M45, 2)
            remaining -= 4
            progressed = True

        if (
            remaining >= 2
            and new_counts[Angle.DEG_0] - 2 >= min_counts[Angle.DEG_0]
        ):
            drop_angle(Angle.DEG_0, 2)
            remaining -= 2
            progressed = True

        # Fallback to avoid infinite loops if some angles run out mid-step
        if not progressed:
            if (
                remaining >= 2
                and new_counts[Angle.DEG_0] - 2 >= min_counts[Angle.DEG_0]
            ):
                drop_angle(Angle.DEG_0, 2)
                remaining -= 2
            else:
                raise ValueError(f"Unable to drop requested plies cleanly (remaining={remaining}).")

    if remaining != 0:
        raise ValueError(f"Unable to drop requested plies cleanly (remaining={remaining}).")

    return new_counts


def generate_valid_targets(panel_thicknesses: List[int]) -> Dict[int, Dict[int, int]]:
    """
    Build pre-validated, symmetry/continuity-friendly targets for all panels.

    Strategy:
    - Start from a balanced 72-ply master: 0:32, +45:16, -45:16, 90:8 (all even).
    - Step down by the thickness delta per panel using drop_counts_even priority:
        drop 90s first, then balanced ±45 pairs, then 0s.
    - Ensure all counts remain even, +45 == -45, and counts never increase (continuity-friendly).
    """
    targets: Dict[int, Dict[int, int]] = {}
    base_counts = {Angle.DEG_0: 32, Angle.DEG_45: 16, Angle.DEG_M45: 16, Angle.DEG_90: 8}

    if sum(base_counts.values()) != panel_thicknesses[0]:
        raise ValueError("Base counts do not match the first panel thickness.")
    targets[0] = base_counts

    for idx in range(1, len(panel_thicknesses)):
        prev_counts = targets[idx - 1]
        delta = panel_thicknesses[idx - 1] - panel_thicknesses[idx]
        if delta < 0 or delta % 2 != 0:
            raise ValueError(f"Invalid thickness delta for panel {idx}: {delta}")

        next_counts = drop_counts_even(prev_counts, delta)
        if sum(next_counts.values()) != panel_thicknesses[idx]:
            raise ValueError(f"Target sum mismatch for panel {idx}")
        if next_counts[Angle.DEG_45] != next_counts[Angle.DEG_M45]:
            raise ValueError(f"Balance mismatch in panel {idx}")
        for angle, count in next_counts.items():
            if count % 2 != 0:
                raise ValueError(f"Odd count in panel {idx}, angle {angle}: {count}")

        targets[idx] = next_counts

    return targets


def validate_targets(panel_thicknesses: List[int], targets: Dict[int, Dict[int, int]]) -> None:
    """Fail fast if target math is inconsistent with symmetry/balance expectations."""
    for idx, thickness in enumerate(panel_thicknesses):
        if idx not in targets:
            raise ValueError(f"Missing targets for panel {idx}")
        panel_targets = targets[idx]
        total = sum(panel_targets.values())
        if total != thickness:
            raise ValueError(f"Target sum mismatch on panel {idx}: {total} vs thickness {thickness}")
        if panel_targets.get(Angle.DEG_45, 0) != panel_targets.get(Angle.DEG_M45, 0):
            raise ValueError(f"Balance violation in targets on panel {idx}: +45 != -45")
        for angle, count in panel_targets.items():
            if count % 2 != 0:
                raise ValueError(f"Target count must be even for symmetry (panel {idx}, angle {angle} = {count})")


def apply_targets(optimizer: CompositeOptimizer, targets: Dict[int, Dict[int, int]]) -> None:
    """Apply exact target counts to the optimizer."""
    for panel_idx, counts in targets.items():
        for angle, count in counts.items():
            optimizer.add_target_count(panel_idx, angle, count)


def configure_rules(optimizer: CompositeOptimizer) -> None:
    """Enable HARD symmetry, HARD balance, HARD continuity/covering; keep spacing soft."""
    hard_rule = RuleConfig(enabled=True, is_hard=True)
    optimizer.add_rules(
        symmetry=hard_rule,
        balance=hard_rule,
        covering=True,
        continuity=True,
        blending=False,
        ten_percent_rule=True,
        contiguity=True,
        disorientation=True,
        staggering=True,
        center_drop=True,
    )


# -----------------------------------------------------------------------------
# Main execution
# -----------------------------------------------------------------------------

def run(time_limit: float | None = None) -> bool:
    """Build the scenario, run the solver, and validate/export if successful."""
    panel_thicknesses = get_panel_thicknesses()
    targets = generate_valid_targets(panel_thicknesses)
    validate_targets(panel_thicknesses, targets)

    optimizer = CompositeOptimizer(panel_thicknesses, strategy=DropStrategy.DISTRIBUTED)
    optimizer.config.preserve_zero_drops = False  # Keep 0° protection as a soft bias
    default_time_limit = 36000.0  # 10 hours by default for overnight runs
    effective_limit = time_limit if time_limit is not None else default_time_limit
    optimizer.config.time_limit_seconds = effective_limit

    configure_rules(optimizer)
    apply_targets(optimizer, targets)

    solved = optimizer.solve(time_limit=effective_limit)

    if not solved:
        print("❌ Solver did not return a feasible/optimal solution with the current limit.")
        return False

    output_path = BASE_DIR / "output" / "overnight_result.xlsx"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    optimizer.export_to_excel(str(output_path))
    print(f"📁 Excel exported to: {output_path}")

    report = optimizer.validate(verbose=True, enforce_disorientation=False)
    print(f"Validation status: {'PASS' if report.all_passed else 'FAIL'}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="No-compromise DISTRIBUTED stress test (8-panel).")
    parser.add_argument(
        "--time-limit",
        type=float,
        default=None,
        help="Optional solver time limit in seconds (default: no limit/overnight).",
    )
    args = parser.parse_args()

    success = run(time_limit=args.time_limit)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
