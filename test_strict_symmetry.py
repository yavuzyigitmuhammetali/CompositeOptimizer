#!/usr/bin/env python3
"""
Minimal regression test to verify HARD geometric symmetry is enforced.

Scenario:
- Panels: [40, 36, 32]
- Strategy: DISTRIBUTED
- Rules: Symmetry (HARD), Continuity (HARD), Covering (HARD), Targets (HARD)
- Expectation: Validator CHECK_SYMMETRY_ROBUST passes on the solved stack.
"""

from __future__ import annotations

from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent
sys.path.append(str(BASE_DIR))

from composite_optimizer import CompositeOptimizer, DropStrategy, RuleConfig, Angle  # noqa: E402
from composite_optimizer.validation.validator import SSTValidator  # noqa: E402


def build_targets() -> dict[int, dict[int, int]]:
    """Balanced, even targets that taper cleanly with symmetry/continuity."""
    return {
        0: {Angle.DEG_0: 18, Angle.DEG_45: 8, Angle.DEG_M45: 8, Angle.DEG_90: 6},
        1: {Angle.DEG_0: 16, Angle.DEG_45: 8, Angle.DEG_M45: 8, Angle.DEG_90: 4},
        2: {Angle.DEG_0: 14, Angle.DEG_45: 8, Angle.DEG_M45: 8, Angle.DEG_90: 2},
    }


def apply_targets(optimizer: CompositeOptimizer, targets: dict[int, dict[int, int]]) -> None:
    """Attach exact target counts to the optimizer."""
    for panel_idx, counts in targets.items():
        total = sum(counts.values())
        if total != optimizer.panel_thicknesses[panel_idx]:
            raise ValueError(f"Target sum mismatch for panel {panel_idx}: {total}")
        if counts[Angle.DEG_45] != counts[Angle.DEG_M45]:
            raise ValueError(f"Balance mismatch for panel {panel_idx}")
        for angle, count in counts.items():
            if count % 2 != 0:
                raise ValueError(f"Target count must be even (panel {panel_idx}, angle {angle})")
            optimizer.add_target_count(panel_idx, angle, count)


def build_optimizer() -> CompositeOptimizer:
    """Configure optimizer for strict symmetry regression."""
    panels = [40, 36, 32]
    optimizer = CompositeOptimizer(panels, strategy=DropStrategy.DISTRIBUTED)
    optimizer.config.preserve_zero_drops = False
    hard_rule = RuleConfig(enabled=True, is_hard=True)
    optimizer.add_rules(
        symmetry=hard_rule,
        balance=hard_rule,
        covering=True,
        continuity=True,
        blending=False,
        ten_percent_rule=False,
        contiguity=False,
        disorientation=False,
        staggering=False,
        center_drop=False,
    )
    apply_targets(optimizer, build_targets())
    return optimizer


def main() -> None:
    optimizer = build_optimizer()
    solved = optimizer.solve(time_limit=10.0)
    if not solved or optimizer.solve_status not in ("FEASIBLE", "OPTIMAL"):
        raise SystemExit("Solver failed to find a feasible solution for strict symmetry test.")

    report = SSTValidator(verbose=True, enforce_disorientation=False).validate(optimizer)
    sym_result = report.results.get("CHECK_SYMMETRY_ROBUST")
    if not sym_result or not sym_result.passed:
        raise SystemExit("Symmetry validation failed in strict symmetry test.")

    print("✅ Strict symmetry test passed.")


if __name__ == "__main__":
    main()
