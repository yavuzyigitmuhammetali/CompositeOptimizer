#!/usr/bin/env python3
"""
Physics proof: run the strictest hard-rule stack with no user targets.

Goal:
- Stress the rule set itself (no user locks/targets) to see if hard rules
  conflict. If the solver finds a feasible laminate, the rules are internally
  consistent; if not, the rules themselves are contradictory.

Scenario:
- 8 panels (thickness drop: 80 → 72 → 64 → 56 → 48 → 40 → 32 → 24)
- Strategy: DISTRIBUTED (1-in-4 spacing + symmetric pair drops)
- User inputs: NONE (no add_target_count, no locks)

Rules (strict):
- Damtol: HARD
- Contiguity: HARD (max 2 in a row)
- Disorientation: HARD (table, <=45°)
- Drop spacing 1-in-4: HARD (sum <= 1 in any 5-ply window)
- Symmetry: HARD (geometric)
- Balance: HARD (+45/-45)
- Continuity/Blending: HARD (global identity)
- 10% rule: Soft/high-penalty (enabled)
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

from composite_optimizer import (  # noqa: E402
    CompositeOptimizer,
    DropStrategy,
    PenaltyWeights,
    RuleConfig,
)
from composite_optimizer.validation.validator import SSTValidator  # noqa: E402

PANEL_THICKNESSES = [80, 72, 64, 56, 48, 40, 32, 24]


def configure_rules(optimizer: CompositeOptimizer) -> None:
    """Apply the strict rule stack for the physics proof."""
    hard = RuleConfig(enabled=True, is_hard=True)

    optimizer.config.contiguity_max = 2
    optimizer.config.disorientation_max = 45
    # Keep the experiment focused on the requested hard rules only.
    optimizer.config.preserve_zero_drops = False

    optimizer.add_rules(
        symmetry=hard,
        balance=hard,
        covering=True,
        continuity=True,
        blending=True,
        ten_percent_rule=RuleConfig(
            enabled=True,
            is_hard=False,
            weight=PenaltyWeights.TEN_PERCENT_SHORTFALL,
        ),
        contiguity=RuleConfig(enabled=True, is_hard=True),
        disorientation=RuleConfig(enabled=True, is_hard=True),
        damtol=RuleConfig(enabled=True, is_hard=True),
        staggering=RuleConfig(enabled=True, is_hard=True),
        center_drop=True,
    )


def run(time_limit: float = 60.0) -> Tuple[bool, Optional[SSTValidator], CompositeOptimizer]:
    """Execute the physics-proof scenario and return (success, validator, optimizer)."""
    print("\n=== PHYSICS PROOF: HARD RULES / NO TARGETS ===")
    print(f"Panels: {PANEL_THICKNESSES}")
    print("Strategy: DISTRIBUTED (hard 1-in-4 spacing, symmetric pairs)")
    print("User targets: NONE (free optimization)")

    optimizer = CompositeOptimizer(PANEL_THICKNESSES, strategy=DropStrategy.DISTRIBUTED)
    configure_rules(optimizer)

    success = optimizer.solve(time_limit=time_limit)

    if not success:
        print("\nVERDICT: INFEASIBLE → hard-rule conflict suspected.")
        return False, None, optimizer

    output_path = BASE_DIR / "output" / "physics_proof.xlsx"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    optimizer.export_to_excel(str(output_path))
    print(f"Excel exported to: {output_path}")

    validator = SSTValidator(verbose=True, enforce_disorientation=True)
    report = validator.validate(optimizer)

    verdict = "Rules appear self-consistent (OPTIMAL/FEASIBLE)." if report.all_passed else "Validator reported issues."
    print(f"\nVERDICT: {verdict}")
    return True, validator, optimizer


def main() -> int:
    success, _, optimizer = run(time_limit=60.0)
    if success:
        print(f"Solver status: {optimizer.solve_status}")
        return 0
    print(f"Solver status: {optimizer.solve_status}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
