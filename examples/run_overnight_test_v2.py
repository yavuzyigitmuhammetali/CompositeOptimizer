#!/usr/bin/env python3
"""
Irisarri Standard overnight stress test for the v7.0 dual-engine stack.

Ruleset:
- HARD Damtol (no 0 deg on surfaces)
- HARD Contiguity Automaton (max 2 in a row)
- HARD Disorientation Table (<= 45 deg jumps)
- HARD Drop Spacing (1-in-4), HARD Symmetry/Balance, HARD Continuity
- DISTRIBUTED strategy (symmetric pair drops + physics-aware spacing)

Targets are generated via a deterministic ramp-down (72 -> 16 plies) with:
- Even counts (symmetry-friendly)
- Balanced +/-45 counts
- Safety: thinnest panel keeps >=2 non-0 plies for Damtol feasibility
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

from composite_optimizer import CompositeOptimizer, DropStrategy, RuleConfig, Angle  # noqa: E402
from composite_optimizer.validation.validator import SSTValidator  # noqa: E402


# -----------------------------------------------------------------------------
# Target generation (Irisarri ramp-down)
# -----------------------------------------------------------------------------

def get_panel_thicknesses() -> List[int]:
    """Fixed aggressive taper profile."""
    return [72, 64, 56, 48, 40, 32, 24, 16]


def _drop_counts_irisarri(counts: Dict[int, int], drop_total: int) -> Dict[int, int]:
    """
    Drop plies while preserving even counts and +/-45 balance.

    Priority: drop 90s -> balanced +/-45 pairs -> 0s. Min counts keep Damtol-safe
    non-zero plies alive for thin panels.
    """
    remaining = drop_total
    new_counts = dict(counts)
    min_counts = {
        Angle.DEG_0: 2,
        Angle.DEG_45: 4,
        Angle.DEG_M45: 4,
        Angle.DEG_90: 0,
    }

    def drop_angle(angle: int, qty: int) -> None:
        new_counts[angle] -= qty
        if new_counts[angle] < 0:
            raise ValueError(f"Cannot drop {qty} of {angle}: negative count.")

    while remaining > 0:
        progressed = False

        if remaining >= 2 and new_counts[Angle.DEG_90] - 2 >= min_counts[Angle.DEG_90]:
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

        if remaining >= 2 and new_counts[Angle.DEG_0] - 2 >= min_counts[Angle.DEG_0]:
            drop_angle(Angle.DEG_0, 2)
            remaining -= 2
            progressed = True

        if not progressed:
            if remaining >= 2 and new_counts[Angle.DEG_0] - 2 >= min_counts[Angle.DEG_0]:
                drop_angle(Angle.DEG_0, 2)
                remaining -= 2
            else:
                raise ValueError(f"Unable to drop requested plies cleanly (remaining={remaining}).")

    return new_counts


def generate_irisarri_targets(panel_thicknesses: List[int]) -> Dict[int, Dict[int, int]]:
    """
    Build symmetry/continuity-friendly targets for all panels.

    Seed laminate (72 plies): 0:32, +45:16, -45:16, 90:8 (all even, balanced).
    """
    targets: Dict[int, Dict[int, int]] = {}
    base_counts = {Angle.DEG_0: 32, Angle.DEG_45: 16, Angle.DEG_M45: 16, Angle.DEG_90: 8}

    if sum(base_counts.values()) != panel_thicknesses[0]:
        raise ValueError("Base counts do not match first panel thickness.")
    targets[0] = base_counts

    for idx in range(1, len(panel_thicknesses)):
        prev_counts = targets[idx - 1]
        delta = panel_thicknesses[idx - 1] - panel_thicknesses[idx]
        if delta <= 0 or delta % 2 != 0:
            raise ValueError(f"Invalid thickness delta for panel {idx}: {delta}")
        next_counts = _drop_counts_irisarri(prev_counts, delta)
        targets[idx] = next_counts

    # Contiguity/disorientation-safe tail overrides (feasible combos from brute-force search)
    tail_overrides = {
        4: {Angle.DEG_0: 22, Angle.DEG_45: 8, Angle.DEG_M45: 8, Angle.DEG_90: 2},
        5: {Angle.DEG_0: 14, Angle.DEG_45: 8, Angle.DEG_M45: 8, Angle.DEG_90: 2},
        6: {Angle.DEG_0: 10, Angle.DEG_45: 6, Angle.DEG_M45: 6, Angle.DEG_90: 2},
        7: {Angle.DEG_0: 6, Angle.DEG_45: 4, Angle.DEG_M45: 4, Angle.DEG_90: 2},
    }
    for idx, override in tail_overrides.items():
        if idx < len(panel_thicknesses):
            targets[idx] = override

    validate_target_set(panel_thicknesses, targets)
    return targets


def validate_target_set(panel_thicknesses: List[int], targets: Dict[int, Dict[int, int]]) -> None:
    """Enforce symmetry, balance, and damtol-friendly safety on generated targets."""
    for idx, thickness in enumerate(panel_thicknesses):
        if idx not in targets:
            raise ValueError(f"Missing targets for panel {idx}")
        panel_targets = targets[idx]
        total = sum(panel_targets.values())
        if total != thickness:
            raise ValueError(f"Target sum mismatch on panel {idx}: {total} vs {thickness}")
        if panel_targets[Angle.DEG_45] != panel_targets[Angle.DEG_M45]:
            raise ValueError(f"Balance violation on panel {idx}: +45 != -45")
        if panel_targets[Angle.DEG_45] < 4 or panel_targets[Angle.DEG_M45] < 4:
            raise ValueError(f"+/-45 floor violated on panel {idx}: need at least 4 for disorientation buffers.")
        for angle, count in panel_targets.items():
            if count % 2 != 0:
                raise ValueError(f"Odd count on panel {idx}, angle {angle}: {count}")
        non_zero = (
            panel_targets[Angle.DEG_45]
            + panel_targets[Angle.DEG_M45]
            + panel_targets[Angle.DEG_90]
        )
        if non_zero < 2:
            raise ValueError(f"Damtol safety violation on panel {idx}: only {non_zero} non-0 plies.")
        if idx > 0:
            prev_counts = targets[idx - 1]
            for angle, count in panel_targets.items():
                if count > prev_counts[angle]:
                    raise ValueError(f"Continuity ramp violation on panel {idx}, angle {angle}: increased count.")


def format_counts(counts: Dict[int, int]) -> str:
    """Compact formatter for angle counts."""
    return (
        f"0:{counts[Angle.DEG_0]:>2} "
        f"+45:{counts[Angle.DEG_45]:>2} "
        f"-45:{counts[Angle.DEG_M45]:>2} "
        f"90:{counts[Angle.DEG_90]:>2}"
    )


# -----------------------------------------------------------------------------
# Optimizer setup
# -----------------------------------------------------------------------------

def apply_targets(
    optimizer: CompositeOptimizer,
    targets: Dict[int, Dict[int, int]],
    slack: int = 0,
) -> Dict[int, Dict[int, Tuple[int, int, int]]]:
    """
    Apply target constraints. If slack>0, use range [target-slack, target+slack].
    Returns a map of (lower, target, upper) per panel/angle for logging.
    """
    envelopes: Dict[int, Dict[int, Tuple[int, int, int]]] = {}
    for panel_idx, counts in targets.items():
        for angle, target in counts.items():
            lower = max(0, target - slack)
            upper = min(optimizer.panel_thicknesses[panel_idx], target + slack)
            envelopes.setdefault(panel_idx, {})[angle] = (lower, target, upper)

            angle_sum = sum(optimizer.B[panel_idx, i, angle] for i in range(optimizer.max_plies))
            if slack == 0:
                optimizer.add_target_count(panel_idx, angle, target)
            else:
                optimizer.model.Add(angle_sum >= lower)
                optimizer.model.Add(angle_sum <= upper)
                print(f"Added (RANGE): Panel {panel_idx}, {angle} in [{lower}, {upper}] (target {target})")
    return envelopes


def configure_irisarri_rules(optimizer: CompositeOptimizer, stagger_hard: bool = True) -> None:
    """Configure the Irisarri Standard rule stack."""
    hard = RuleConfig(enabled=True, is_hard=True)
    optimizer.config.contiguity_max = 2
    optimizer.config.disorientation_max = 45
    optimizer.config.preserve_zero_drops = False  # Allow 0 deg drops under hard targets

    optimizer.add_rules(
        symmetry=hard,
        balance=hard,
        covering=True,
        continuity=True,
        blending=False,
        ten_percent_rule=True,
        contiguity=RuleConfig(enabled=True, is_hard=True),
        disorientation=RuleConfig(enabled=True, is_hard=True),
        damtol=RuleConfig(enabled=True, is_hard=True),
        staggering=RuleConfig(enabled=True, is_hard=stagger_hard),
        center_drop=True,
    )


def print_configuration_summary(
    panel_thicknesses: List[int],
    targets: Dict[int, Dict[int, int]],
    slack: int,
    time_limit: float | None,
    stagger_hard: bool,
) -> None:
    print("\n=== Irisarri Standard Configuration ===")
    print(f"Panels: {panel_thicknesses}")
    spacing = "hard" if stagger_hard else "soft"
    print(f"Strategy: {DropStrategy.DISTRIBUTED.name} (1-in-4 spacing {spacing}, symmetric pairs)")
    print("Rules: symmetry=HARD, balance=HARD, continuity=HARD, contiguity=HARD(max=2), "
          "disorientation=HARD(<=45deg), damtol=HARD(no 0deg on surfaces)")
    print(f"Targets: exact counts{' with +/-' + str(slack) + ' slack' if slack else ''}")
    print(f"Time limit: {'infinite (config default)' if time_limit is None else f'{time_limit}s override'}")
    print("Ramp-down (0/+45/-45/90):")
    for idx, counts in targets.items():
        print(f"  Panel {idx}: {format_counts(counts)}")


# -----------------------------------------------------------------------------
# Runner
# -----------------------------------------------------------------------------

def run(time_limit: float | None = None, relax_on_infeasible: bool = True):
    panel_thicknesses = get_panel_thicknesses()
    targets = generate_irisarri_targets(panel_thicknesses)

    default_time_limit = 43200.0  # 12 hours for overnight
    effective_limit = default_time_limit if time_limit is None else time_limit

    attempts = [
        {"slack": 0, "stagger_hard": True, "label": "Exact targets + hard spacing"},
        {"slack": 1, "stagger_hard": True, "label": "+/-1 targets + hard spacing"},
    ]
    if relax_on_infeasible:
        attempts.append({"slack": 1, "stagger_hard": False, "label": "+/-1 targets + soft spacing (spacing fallback)"})

    optimizer: CompositeOptimizer | None = None
    used_relaxed = False
    used_soft_spacing = False
    success = False

    for attempt in attempts:
        print(f"\n>>> Attempt: {attempt['label']}")
        optimizer = CompositeOptimizer(panel_thicknesses, strategy=DropStrategy.DISTRIBUTED)
        optimizer.config.time_limit_seconds = effective_limit
        configure_irisarri_rules(optimizer, stagger_hard=attempt["stagger_hard"])
        apply_targets(optimizer, targets, slack=attempt["slack"])
        print_configuration_summary(
            panel_thicknesses,
            targets,
            slack=attempt["slack"],
            time_limit=time_limit,
            stagger_hard=attempt["stagger_hard"],
        )

        success = optimizer.solve(time_limit=effective_limit)
        used_relaxed = attempt["slack"] > 0
        used_soft_spacing = not attempt["stagger_hard"]

        if success or not relax_on_infeasible:
            break

    if success:
        report = optimizer.validate(verbose=True, enforce_disorientation=True)
        output_path = BASE_DIR / "output" / "overnight_result_v2.xlsx"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        optimizer.export_to_excel(str(output_path))
        print(f"Excel exported to: {output_path}")
        print(f"Validation status: {'PASS' if report.all_passed else 'FAIL'}")

    return success, used_relaxed, used_soft_spacing, optimizer


def main() -> int:
    parser = argparse.ArgumentParser(description="Irisarri Standard overnight stress test (v7 dual-engine).")
    parser.add_argument(
        "--time-limit",
        type=float,
        default=None,
        help="Optional solver time limit in seconds (default: None -> long overnight run).",
    )
    parser.add_argument(
        "--no-relaxation",
        action="store_true",
        help="Disable automatic fallback to +/-1 target slack on INFEASIBLE.",
    )
    args = parser.parse_args()

    success, used_relaxed, used_soft_spacing, optimizer = run(
        time_limit=args.time_limit,
        relax_on_infeasible=not args.no_relaxation,
    )
    if success:
        mode = "RELAXED" if used_relaxed else "EXACT"
        spacing = "SOFT 1-in-4 fallback" if used_soft_spacing else "HARD 1-in-4"
        print(f"\nSolver returned {optimizer.solve_status} with {mode} targets ({spacing}).")
        return 0
    print(f"\nSolver returned {optimizer.solve_status}.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
