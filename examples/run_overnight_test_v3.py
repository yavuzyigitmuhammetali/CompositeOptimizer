#!/usr/bin/env python3
"""
Overnight v7.0 hard-symmetry stress test (DISTRIBUTED strategy).

Scenario:
- 8 Panels: [80, 72, 64, 56, 48, 40, 32, 24]
- Strategy: DISTRIBUTED
- Rules: Symmetry=HARD, Balance=HARD, Continuity=HARD, Damtol=HARD,
         Targets=HARD (exact counts), Spacing=SOFT (penalty only).

Target generation:
- Base (80 plies): 0°x32, +45°x16, -45°x16, 90°x16.
- Drop 8 plies per panel (pairs only) with priority: 90s → balanced ±45 pairs → 0s.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

from composite_optimizer import (  # noqa: E402
    Angle,
    CompositeOptimizer,
    DropStrategy,
    PenaltyWeights,
    RuleConfig,
)
from composite_optimizer.validation.validator import SSTValidator  # noqa: E402


PANEL_THICKNESSES = [80, 72, 64, 56, 48, 40, 32, 24]


def initial_counts() -> Dict[int, int]:
    """Base counts for the 80-ply guide laminate."""
    return {
        Angle.DEG_0: 32,
        Angle.DEG_45: 16,
        Angle.DEG_M45: 16,
        Angle.DEG_90: 16,
    }


def drop_counts(prev: Dict[int, int], drop_total: int) -> Dict[int, int]:
    """
    Drop plies in pairs with priority: 90s → balanced ±45 pairs → 0s.
    """
    counts = dict(prev)
    remaining = drop_total

    def drop_angle(angle: int, qty: int) -> None:
        counts[angle] -= qty
        if counts[angle] < 0:
            raise ValueError(f"Cannot drop {qty} of angle {angle}: negative count.")

    while remaining > 0:
        progressed = False

        if remaining >= 2 and counts[Angle.DEG_90] >= 2:
            drop_angle(Angle.DEG_90, 2)
            remaining -= 2
            progressed = True

        if (
            remaining >= 4
            and counts[Angle.DEG_45] >= 2
            and counts[Angle.DEG_M45] >= 2
        ):
            drop_angle(Angle.DEG_45, 2)
            drop_angle(Angle.DEG_M45, 2)
            remaining -= 4
            progressed = True

        if remaining >= 2 and counts[Angle.DEG_0] >= 2:
            drop_angle(Angle.DEG_0, 2)
            remaining -= 2
            progressed = True

        if not progressed:
            raise ValueError(f"Unable to drop required plies cleanly (remaining={remaining}).")

    return counts


def generate_targets(thicknesses: List[int]) -> Dict[int, Dict[int, int]]:
    """Produce exact-count targets for each panel."""
    targets: Dict[int, Dict[int, int]] = {}
    base = initial_counts()
    if sum(base.values()) != thicknesses[0]:
        raise ValueError("Base counts do not match first panel thickness.")
    targets[0] = base

    for idx in range(1, len(thicknesses)):
        delta = thicknesses[idx - 1] - thicknesses[idx]
        if delta <= 0 or delta % 2 != 0:
            raise ValueError(f"Invalid thickness delta at panel {idx}: {delta}")
        targets[idx] = drop_counts(targets[idx - 1], delta)
        if sum(targets[idx].values()) != thicknesses[idx]:
            raise ValueError(f"Target sum mismatch at panel {idx}")

    return targets


def apply_targets(optimizer: CompositeOptimizer, targets: Dict[int, Dict[int, int]]) -> None:
    """Apply exact target counts to the optimizer."""
    for panel_idx, counts in targets.items():
        for angle, count in counts.items():
            optimizer.add_target_count(panel_idx, angle, count)


def configure_rules(optimizer: CompositeOptimizer) -> None:
    """Apply rule stack for the overnight stress test."""
    hard = RuleConfig(enabled=True, is_hard=True)
    optimizer.config.preserve_zero_drops = False  # allow 0° reduction under targets
    optimizer.add_rules(
        symmetry=hard,
        balance=hard,
        covering=True,
        continuity=True,
        blending=False,
        ten_percent_rule=False,
        contiguity=False,
        disorientation=False,
        damtol=hard,
        staggering=RuleConfig(enabled=True, is_hard=False, weight=PenaltyWeights.DROP_STAGGER_PENALTY),
        center_drop=False,
    )


def run(time_limit: float | None = None):
    print("\n=== OVERNIGHT v7.0 HARD-SYMMETRY STRESS TEST ===")
    print(f"Panels: {PANEL_THICKNESSES}")
    print("Strategy: DISTRIBUTED (hard symmetry/balance/continuity, soft spacing)")
    targets = generate_targets(PANEL_THICKNESSES)
    optimizer = CompositeOptimizer(PANEL_THICKNESSES, strategy=DropStrategy.DISTRIBUTED)
    if time_limit is None:
        optimizer.config.time_limit_seconds = 43200.0  # long run
    configure_rules(optimizer)
    apply_targets(optimizer, targets)

    success = optimizer.solve(time_limit=time_limit)
    print(f"Solver status: {optimizer.solve_status}")

    validator = None
    if success:
        validator = SSTValidator(verbose=True, enforce_disorientation=False)
        report = validator.validate(optimizer)
        print(f"Validation passed: {report.all_passed}")
        output_path = BASE_DIR / "output" / "overnight_result_v3.xlsx"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        optimizer.export_to_excel(str(output_path))
        print(f"Excel exported to: {output_path}")

    return success, validator, optimizer


def main() -> int:
    parser = argparse.ArgumentParser(description="Overnight v7.0 hard-symmetry stress test.")
    parser.add_argument(
        "--time-limit",
        type=float,
        default=None,
        help="Optional solver time limit in seconds (default: None for long run).",
    )
    args = parser.parse_args()
    success, _, _ = run(time_limit=args.time_limit)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
