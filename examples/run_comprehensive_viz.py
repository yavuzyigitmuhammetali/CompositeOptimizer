#!/usr/bin/env python3
"""
Comprehensive visualization generator for the CompositeOptimizer.

Creates eight Excel files, each embedding a Scenario Info sheet that tells
reviewers what to look for (expectations vs. reality) in the visualization.
"""

import sys
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

from composite_optimizer import CompositeOptimizer, DropStrategy, Angle

OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


# Default rule configuration shared across scenarios
DEFAULT_RULES = {
    "symmetry": True,
    "balance": True,
    "covering": True,
    "continuity": True,
    "blending": False,
    "ten_percent_rule": True,
    "contiguity": True,
    "disorientation": True,
    "staggering": True,
    "center_drop": True,
}


@dataclass
class Scenario:
    name: str
    filename: str
    thicknesses: List[int]
    strategy: DropStrategy
    locks: Optional[Dict[Tuple[int, int], int]] = None
    targets: Optional[Dict[Tuple[int, int], int]] = None
    rules_override: Optional[Dict[str, bool]] = None
    time_limit: float = 60.0
    description: Optional[List[str]] = None


def build_overlay_pattern() -> List[int]:
    """Fully defined 32-ply symmetric overlay used for the integration scenario."""
    half = [
        Angle.DEG_45,
        Angle.DEG_M45,
        Angle.DEG_0,
        Angle.DEG_45,
        Angle.DEG_90,
        Angle.DEG_90,
        Angle.DEG_90,
        Angle.DEG_M45,
        Angle.DEG_0,
        Angle.DEG_45,
        Angle.DEG_90,
        Angle.DEG_M45,
        Angle.DEG_90,
        Angle.DEG_0,
        Angle.DEG_M45,
        Angle.DEG_45,
    ]
    return half + list(reversed(half))


def apply_rules(optimizer: CompositeOptimizer, overrides: Optional[Dict[str, bool]]) -> None:
    """Apply default rules with optional scenario-specific overrides."""
    rules = dict(DEFAULT_RULES)
    if overrides:
        rules.update(overrides)
    optimizer.add_rules(**rules)


def run_scenario(scenario: Scenario, idx: int, total: int) -> bool:
    """Run a single scenario and export its visualization."""
    print(f"\n=== Scenario {idx}/{total}: {scenario.name} ===")
    optimizer = CompositeOptimizer(scenario.thicknesses, strategy=scenario.strategy)

    if scenario.locks or scenario.targets:
        optimizer.add_user_constraints(locks=scenario.locks, targets=scenario.targets)

    apply_rules(optimizer, scenario.rules_override)

    success = optimizer.solve(time_limit=scenario.time_limit)
    if not success:
        print(f"❌ Solver failed for {scenario.name} (status: {optimizer.solve_status})")
        return False

    export_ok = optimizer.export_to_excel(
        str(OUTPUT_DIR / scenario.filename),
        scenario_description=scenario.description,
    )

    if export_ok:
        print(f"Generated {idx}/{total}: {scenario.filename}")
    else:
        print(f"⚠️ Export failed for {scenario.filename}")

    return export_ok


def main() -> None:
    overlay = build_overlay_pattern()
    overlay_locks = {
        (0, 0): Angle.DEG_45,
        (0, 1): Angle.DEG_M45,
    }
    overlay_locks.update({(4, idx): angle for idx, angle in enumerate(overlay)})

    scenarios = [
        Scenario(
            name="viz_01_complex_hybrid",
            filename="viz_01_complex_hybrid.xlsx",
            thicknesses=[40, 38, 36, 34, 32],
            strategy=DropStrategy.DISTRIBUTED,
            locks=overlay_locks,
            targets={
                (0, Angle.DEG_45): 8,
                (0, Angle.DEG_M45): 8,
            },
            description=[
                "NOTE: Panel 4 locks force rows 0-31 to exist; clumping near the bottom is expected because the user fixed contiguous indices instead of a distributed overlay.",
                "EXPECT: Panel 0 locks at (0,0)=+45 and (0,1)=-45 with exactly eight +45 and eight -45 plies.",
                "EXPECT: Panel 4 is fully locked to the symmetric overlay; every row should match the overlay reference.",
                "LOOK FOR: Distributed drops across panels with no clustering; Panel 4 stays fixed while other panels taper.",
            ],
            time_limit=90.0,
        ),
        Scenario(
            name="viz_02_physics_protection",
            filename="viz_02_physics_protection.xlsx",
            thicknesses=[40, 32, 24],
            strategy=DropStrategy.DISTRIBUTED,
            targets={(0, Angle.DEG_0): 12},
            description=[
                "EXPECT: Panel 0 carries twelve 0° plies; green columns should propagate through panels with minimal loss.",
                "EXPECT: Drops preferentially remove 90° and ±45° before touching 0° plies.",
                "LOOK FOR: Continuous green bands from Panel 0 to Panel 2; distributed taper without clumping.",
            ],
        ),
        Scenario(
            name="viz_03_user_conflict",
            filename="viz_03_user_conflict.xlsx",
            thicknesses=[20],
            strategy=DropStrategy.DISTRIBUTED,
            locks={
                (0, 10): Angle.DEG_0,
                (0, 11): Angle.DEG_90,
            },
            description=[
                "EXPECT: Locks force Ply 10=0° and Ply 11=90° adjacent (hard disorientation).",
                "EXPECT: Solver still returns OPTIMAL/FEASIBLE while honoring both locks.",
                "LOOK FOR: Rows 10 and 11 showing 0° then 90°; validator may flag disorientation but locks stand.",
            ],
        ),
        Scenario(
            name="viz_04_symmetry_breaker",
            filename="viz_04_symmetry_breaker.xlsx",
            thicknesses=[20],
            strategy=DropStrategy.DISTRIBUTED,
            locks={
                (0, 0): Angle.DEG_45,
                (0, 19): Angle.DEG_0,
            },
            rules_override={"symmetry": False},
            description=[
                "EXPECT: Forced asymmetry with top Ply 0=+45 (yellow) and bottom Ply 19=0° (green).",
                "EXPECT: Symmetry disabled for this run; stack is intentionally not symmetric.",
                "LOOK FOR: Non-mirrored layup; top and bottom colors differ, confirming asymmetric acceptance.",
            ],
        ),
        Scenario(
            name="viz_05_contiguity_stress",
            filename="viz_05_contiguity_stress.xlsx",
            thicknesses=[20],
            strategy=DropStrategy.DISTRIBUTED,
            targets={(0, Angle.DEG_0): 18},
            rules_override={"ten_percent_rule": False},
            description=[
                "EXPECT: Target forces eighteen 0° plies, leaving only two non-zero plies.",
                "EXPECT: Solver must cluster many greens; contiguity penalties likely triggered.",
                "LOOK FOR: Placement of the two non-zero plies breaking up long 0° blocks; review contiguity stress.",
            ],
        ),
        Scenario(
            name="viz_06_massive_taper",
            filename="viz_06_massive_taper.xlsx",
            thicknesses=[80, 72, 64, 56, 48, 40, 32, 24, 16, 8],
            strategy=DropStrategy.DISTRIBUTED,
            description=[
                "EXPECT: Ten panels taper from 80 to 8 plies with a clean inside-out erosion (staircase/V-shape).",
                "EXPECT: Surface plies stay intact far longer than interior plies; near-center drops appear first, honoring 1-in-4 spacing.",
                "LOOK FOR: Smooth taper across interfaces without clumping; 0° columns largely preserved from Panel 0 toward Panel 9.",
            ],
            time_limit=120.0,
        ),
        Scenario(
            name="viz_07_thin_laminate",
            filename="viz_07_thin_laminate.xlsx",
            thicknesses=[10],
            strategy=DropStrategy.DISTRIBUTED,
            description=[
                "EXPECT: 10% rule active even with 10 plies.",
                "EXPECT: At least one 0°, one 90°, one +45°, and one -45° ply present.",
                "LOOK FOR: All four colors (green, blue, yellow, red) present; balanced thin laminate compliance.",
            ],
            time_limit=45.0,
        ),
        Scenario(
            name="viz_08_internal_strategy",
            filename="viz_08_internal_strategy.xlsx",
            thicknesses=[40, 32, 24],
            strategy=DropStrategy.INTERNAL_SYMMETRIC,
            description=[
                "EXPECT: INTERNAL_SYMMETRIC strategy clusters drops near the mid-plane rather than distributing.",
                "EXPECT: Compare visually with viz_02_physics_protection (Distributed) to see center-focused thinning.",
                "LOOK FOR: Grey drop bands near center; outer surfaces preserved and center region emphasized.",
            ],
        ),
    ]

    total = len(scenarios)
    for idx, scenario in enumerate(scenarios, start=1):
        run_scenario(scenario, idx, total)

    print("\nAll visualization files generated.")


if __name__ == "__main__":
    main()
