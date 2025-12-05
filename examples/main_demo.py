#!/usr/bin/env python3
"""
═══════════════════════════════════════════════════════════════════════════════
              COMPOSITE OPTIMIZER - MAIN DEMONSTRATION SCRIPT
                     v4.2 - Symmetric Distributed + Validation
═══════════════════════════════════════════════════════════════════════════════

PURPOSE:
This script demonstrates the flexibility of the CompositeOptimizer engine by
running the same problem configuration with TWO different drop strategies
and comparing the results with RIGOROUS VALIDATION.

SCENARIO:
- 3 Panels: 40 → 32 → 24 plies (aggressive taper)
- Panel 0 (40 plies): Guide Laminate (thickest)
- Panel 1 (32 plies): 8 plies dropped from Panel 0
- Panel 2 (24 plies): 8 plies dropped from Panel 1 (16 total from Guide)

STRATEGIES TESTED:
1. INTERNAL_SYMMETRIC (Default): Preserve surfaces, drop center plies
2. DISTRIBUTED (v4.2): Master-Ply Blending with:
   - 1-in-4 Rule (spacing)
   - HARD Symmetric Pair Drops (E[i] == E[mirror_i])
   - Material Cost (PROTECT 0° > Sacrifice 90°)
   - Position Weighting (center bias)
   - ASTRONOMICAL Balance (1,000,000) - Effectively HARD

VALIDATION:
After each solve, the SSTValidator is invoked to perform RIGOROUS validation:
- CHECK_USER_LOCKS: Verify locked cells match solver output
- CHECK_USER_TARGETS: Verify angle target counts per panel
- CHECK_PHYSICS_IDENTITY: Verify ply angle identity across panels
- CHECK_SYMMETRY_ROBUST: Verify symmetry using active laminate (★ MUST PASS!)
- CHECK_BALANCE: Verify +45/-45 balance per panel (★ MUST PASS!)
- CHECK_DISTRIBUTED_SPACING: Verify 1-in-4 rule for DISTRIBUTED strategy

v4.2 FIX:
Previous versions used SOFT penalties for symmetric pair dropping, which allowed
the solver to violate symmetry if the penalty was acceptable. This caused
CHECK_SYMMETRY_ROBUST and CHECK_BALANCE to FAIL.

v4.2 uses HARD CONSTRAINTS:
- model.Add(E[p, i] == E[p, max_plies - 1 - i]) when symmetry=True
- BALANCE_IMBALANCE = 1,000,000 (effectively HARD)

OUTPUT:
- sst_internal.xlsx    : Solution with INTERNAL_SYMMETRIC strategy
- sst_distributed.xlsx : Solution with DISTRIBUTED strategy (v4.2)
- Console validation report for each solution

Author: CompositeOptimizer Team
Version: 4.2.0 - Symmetric Distributed (HARD Symmetric Pair Drops)
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import time
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

# Import the Golden File v5.0
from composite_optimizer import (
    CompositeOptimizer,
    DropStrategy,
    Angle,
    ANGLE_DISPLAY,
    VALID_ANGLES,
    PenaltyWeights
)

# Import the Rigorous Validator
from composite_optimizer.validation.validator import SSTValidator, ValidationReport


# =============================================================================
# RESULT CONTAINER
# =============================================================================

@dataclass
class StrategyResult:
    """Container for strategy run results."""
    strategy: DropStrategy
    success: bool
    solve_time: float
    total_penalty: int
    panel_1_drops: List[int]
    panel_2_drops: List[int]
    excel_file: str
    validation_passed: bool
    validation_report: Optional[ValidationReport] = None
    optimizer: Optional[CompositeOptimizer] = None


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def print_banner(title: str, char: str = "█") -> None:
    """Print a prominent banner."""
    width = 75
    print("\n" + char * width)
    print(char + " " * (width - 2) + char)
    print(char + f"  {title:^{width-6}}" + char)
    print(char + " " * (width - 2) + char)
    print(char * width)


def print_section(title: str) -> None:
    """Print a section header."""
    print(f"\n{'─' * 75}")
    print(f"  {title}")
    print(f"{'─' * 75}")


def format_drop_indices(indices: List[int]) -> str:
    """Format drop indices for display."""
    if not indices:
        return "[]"
    if len(indices) <= 10:
        return str(indices)
    return f"[{', '.join(map(str, indices[:5]))}, ..., {', '.join(map(str, indices[-3:]))}]"


# =============================================================================
# MAIN DEMO FUNCTION
# =============================================================================

def run_strategy(
    panel_thicknesses: List[int],
    strategy: DropStrategy,
    excel_filename: str,
    time_limit: float = 120.0
) -> StrategyResult:
    """
    Run optimization with a specific strategy and validate the result.
    
    Args:
        panel_thicknesses: List of ply counts per panel
        strategy: Drop strategy to use
        excel_filename: Output Excel filename
        time_limit: Solver time limit
    
    Returns:
        StrategyResult containing all run metrics and validation status
    """
    print_banner(f"STRATEGY: {strategy.name}", "═")
    
    # Create optimizer with strategy
    optimizer = CompositeOptimizer(panel_thicknesses, strategy=strategy)
    
    # Configure rules
    optimizer.add_rules(
        symmetry=True,
        balance=True,
        covering=True,
        continuity=True,
        blending=False,     # OFF for variable thickness
        ten_percent_rule=True,
        contiguity=True,
        disorientation=True,
        staggering=True,
        center_drop=True
    )
    
    # Solve
    success = optimizer.solve(time_limit=time_limit)
    
    # Initialize result
    result = StrategyResult(
        strategy=strategy,
        success=success,
        solve_time=optimizer.solve_time if success else 0.0,
        total_penalty=optimizer.fitness_score if success else -1,
        panel_1_drops=[],
        panel_2_drops=[],
        excel_file=excel_filename,
        validation_passed=False,
        validation_report=None,
        optimizer=optimizer if success else None
    )
    
    if success:
        # Export to Excel
        optimizer.export_to_excel(excel_filename)
        
        # Get drops for both transitions
        result.panel_1_drops = optimizer.get_drop_indices(1)
        result.panel_2_drops = optimizer.get_drop_indices(2) if optimizer.n_panels > 2 else []
        
        # ═══════════════════════════════════════════════════════════════════
        # INVOKE SSTValidator - RIGOROUS VALIDATION
        # ═══════════════════════════════════════════════════════════════════
        print_section(f"RIGOROUS VALIDATION - {strategy.name}")
        
        validator = SSTValidator(verbose=True)
        report = validator.validate(optimizer)
        
        result.validation_passed = report.all_passed
        result.validation_report = report
        
        # Print drop analysis
        print_detailed_drop_analysis(optimizer, strategy)
    else:
        print(f"\n❌ Optimization failed for {strategy.name}")
    
    return result


def print_detailed_drop_analysis(optimizer: CompositeOptimizer, strategy: DropStrategy) -> None:
    """Print detailed drop analysis for a strategy result."""
    
    print(f"\n  📊 DROP ANALYSIS for {strategy.name}:")
    print(f"  {'─' * 65}")
    
    for p in range(1, optimizer.n_panels):
        # Get drops at this interface (per-transition)
        drops_at_interface = optimizer.get_drops_at_interface(p)
        # Get cumulative drops (for completeness)
        cumulative_drops = optimizer.get_drop_indices(p)
        
        dropped_angles = optimizer.get_dropped_angles(p)
        
        angle_counts = {'0': 0, '+45': 0, '-45': 0, '90': 0}
        for idx, angle in dropped_angles.items():
            angle_name = ANGLE_DISPLAY.get(angle, '?')
            if angle_name in angle_counts:
                angle_counts[angle_name] += 1
        
        print(f"\n  Panel {p-1} → Panel {p} Transition:")
        print(f"    Thickness: {optimizer.panel_thicknesses[p-1]} → {optimizer.panel_thicknesses[p]}")
        print(f"    Drops at this interface: {format_drop_indices(drops_at_interface)} ({len(drops_at_interface)} plies)")
        print(f"    Cumulative drops (vs Guide): {format_drop_indices(cumulative_drops)} ({len(cumulative_drops)} total)")
        print(f"    Dropped Angles: 0°={angle_counts['0']}, +45°={angle_counts['+45']}, "
              f"-45°={angle_counts['-45']}, 90°={angle_counts['90']}")


def print_comparison_table(results: List[StrategyResult]) -> None:
    """Print a comparison table of all strategy results."""
    print_section("STRATEGY COMPARISON TABLE")
    
    print(f"\n  {'Strategy':<20} {'Status':<10} {'Time(s)':<10} {'Penalty':<12} {'Validated':<12} {'Panel 1 Drops'}")
    print(f"  {'─' * 90}")
    
    for r in results:
        status = "✅ OK" if r.success else "❌ FAIL"
        time_str = f"{r.solve_time:.2f}s"
        penalty_str = str(r.total_penalty) if r.success else "N/A"
        validated = "✅ PASS" if r.validation_passed else "❌ FAIL" if r.success else "N/A"
        drops1_str = format_drop_indices(r.panel_1_drops) if r.success else "N/A"
        
        print(f"  {r.strategy.name:<20} {status:<10} {time_str:<10} {penalty_str:<12} {validated:<12} {drops1_str}")


def print_strategy_explanations() -> None:
    """Print explanations of what each strategy does."""
    print_section("STRATEGY EXPLANATIONS")
    
    print("""
  ╔═══════════════════════════════════════════════════════════════════════════╗
  ║                        1. INTERNAL_SYMMETRIC                              ║
  ╠═══════════════════════════════════════════════════════════════════════════╣
  ║  GOAL: Preserve outer surfaces by dropping internal (center) plies.       ║
  ║  MATH: Penalty += Weight × |Distance_From_MidPlane|                       ║
  ║        → Drops at center = LOW penalty (cheap)                            ║
  ║        → Drops near surface = HIGH penalty (expensive)                    ║
  ║  USE:  Default Boeing/Airbus standard. Maintains aerodynamic surfaces.    ║
  ╚═══════════════════════════════════════════════════════════════════════════╝

  ╔═══════════════════════════════════════════════════════════════════════════╗
  ║       2. DISTRIBUTED (v4.2 - HARD SYMMETRIC PAIR DROPPING)                ║
  ╠═══════════════════════════════════════════════════════════════════════════╣
  ║  GOAL: Distribute drops throughout thickness (Master-Ply Blending)        ║
  ║        with HARD SYMMETRIC PAIR CONSTRAINTS to GUARANTEE laminate         ║
  ║        symmetry and balance.                                              ║
  ║                                                                           ║
  ║  ┌─────────────────────────────────────────────────────────────────────┐  ║
  ║  │ v4.2 HARD SYMMETRIC PAIR CONSTRAINT (FIXED!):                      │  ║
  ║  │                                                                     │  ║
  ║  │ ★ HARD CONSTRAINT: E[p, i] == E[p, max_plies - 1 - i]              │  ║
  ║  │                                                                     │  ║
  ║  │ • If ply at index i is dropped, mirror ply MUST also drop          │  ║
  ║  │ • GUARANTEED symmetric active laminate after drops                 │  ║
  ║  │ • NO penalty - solver MUST satisfy this constraint                 │  ║
  ║  │ • CP-SAT finds valid drops satisfying BOTH spacing AND symmetry    │  ║
  ║  │                                                                     │  ║
  ║  │ v4.2 ASTRONOMICAL BALANCE (1,000,000 - Effectively HARD):          │  ║
  ║  │ • +45/-45 imbalance penalty so high it's never violated            │  ║
  ║  │                                                                     │  ║
  ║  │ PHYSICS-AWARE SELECTION LOGIC:                                     │  ║
  ║  │ • PROTECT 0°:   HIGH penalty (D11/Buckling critical)               │  ║
  ║  │ • SACRIFICE 90°: LOW penalty (least impact on primary load)        │  ║
  ║  │ • CENTER BIAS: Prefer mid-plane drops (preserves outer D*)         │  ║
  ║  │                                                                     │  ║
  ║  │ 1-IN-4 RULE (Spacing):                                             │  ║
  ║  │ • Max 1 drop per 5-ply window (no clustering)                      │  ║
  ║  │ • Prevents stress concentrations                                   │  ║
  ║  └─────────────────────────────────────────────────────────────────────┘  ║
  ║                                                                           ║
  ║  SURFACE PROTECTION:                                                      ║
  ║        Outer 2 plies on each surface are always protected.                ║
  ║                                                                           ║
  ║  USE:  High-performance aerospace structures where symmetric              ║
  ║        laminate and physics-correct drops are MANDATORY.                  ║
  ╚═══════════════════════════════════════════════════════════════════════════╝
    """)


# =============================================================================
# MAIN EXECUTION
# =============================================================================

def main():
    """Main demonstration function."""
    
    print_banner("COMPOSITE OPTIMIZER v4.2 - VALIDATION DEMO", "█")
    
    print("""
    ═══════════════════════════════════════════════════════════════════════════
    This demonstration will run the same composite panel configuration with
    TWO different ply drop strategies and validate the results using the
    RIGOROUS SSTValidator.
    
    CONFIGURATION:
    • 3 Panels: 40 → 32 → 24 plies
    • Total drops: 16 plies (8 at each transition)
    • All engineering rules enabled (symmetry, balance, contiguity, etc.)
    
    STRATEGIES TO TEST:
    1. INTERNAL_SYMMETRIC  - Boeing/Airbus default (center drops)
    2. DISTRIBUTED         - HARD Symmetric Pair Drops (v4.2!)
    
    ═══════════════════════════════════════════════════════════════════════════
    v4.2 FIX: HARD SYMMETRIC PAIR CONSTRAINT + ASTRONOMICAL BALANCE
    ═══════════════════════════════════════════════════════════════════════════
    The DISTRIBUTED strategy now uses HARD CONSTRAINTS (not soft penalties):
    
    ┌─────────────────────────────────────────────────────────────────────────┐
    │ ★ HARD CONSTRAINT: model.Add(E[p, i] == E[p, max_plies - 1 - i])       │
    │                                                                         │
    │ If ply at index i is dropped, mirror ply at (max_plies - 1 - i) MUST   │
    │ also be dropped. This GUARANTEES the laminate remains SYMMETRIC.        │
    │                                                                         │
    │ ★ ASTRONOMICAL BALANCE: BALANCE_IMBALANCE = 1,000,000                   │
    │                                                                         │
    │ +45/-45 imbalance penalty so high the solver will NEVER violate it.    │
    │ This makes balance effectively a HARD constraint.                       │
    │                                                                         │
    │ TRUST THE SOLVER: CP-SAT will find valid drop locations that satisfy   │
    │ BOTH the 1-in-4 spacing rule AND symmetric pair constraints.            │
    └─────────────────────────────────────────────────────────────────────────┘
    
    VALIDATION CHECKS:
    1. CHECK_USER_LOCKS       - Verify locked cells
    2. CHECK_USER_TARGETS     - Verify target counts
    3. CHECK_PHYSICS_IDENTITY - Verify angle identity across panels
    4. CHECK_SYMMETRY_ROBUST  - Verify symmetry using active laminate ★ MUST PASS
    5. CHECK_BALANCE          - Verify +45/-45 balance ★ MUST PASS
    6. CHECK_DISTRIBUTED_SPACING - Verify 1-in-4 rule (DISTRIBUTED only)
    ═══════════════════════════════════════════════════════════════════════════
    """)
    
    # Configuration
    panel_thicknesses = [40, 32, 24]
    time_limit = 120.0
    
    print(f"\n📐 Panel Configuration: {panel_thicknesses}")
    print(f"⏱️  Time limit: {time_limit}s per strategy")
    
    # Print strategy explanations first
    print_strategy_explanations()
    
    # Store results
    results: List[StrategyResult] = []
    
    # =========================================================================
    # RUN 1: INTERNAL_SYMMETRIC
    # =========================================================================
    
    result_internal = run_strategy(
        panel_thicknesses,
        DropStrategy.INTERNAL_SYMMETRIC,
        "sst_internal.xlsx",
        time_limit
    )
    results.append(result_internal)
    
    # =========================================================================
    # RUN 2: DISTRIBUTED (v4.2 - HARD Symmetric Pair Drops)
    # =========================================================================
    
    print(f"\n  🆕 DISTRIBUTED Strategy (v4.2 - HARD Symmetric Pair Drops)")
    print(f"     ★ HARD CONSTRAINT: E[p, i] == E[p, mirror_i]")
    print(f"        • If drop at i, mirror ply MUST also drop (NOT a soft penalty!)")
    print(f"        • Solver MUST satisfy this - no way around it")
    print(f"     ★ ASTRONOMICAL BALANCE: 1,000,000 penalty")
    print(f"        • +45/-45 imbalance penalty so high solver NEVER violates it")
    print(f"     🔬 PHYSICS-AWARE SELECTION:")
    print(f"        • Material Cost: PROTECT 0° (High) > SACRIFICE 90° (Low)")
    print(f"        • Position Bias: Center drops preferred (D* preservation)")
    print(f"     📏 1-in-4 Rule: Max 1 drop per 5-ply window")
    print(f"     🛡️  Surface Protection: Outer 2 plies always protected")
    
    result_distributed = run_strategy(
        panel_thicknesses,
        DropStrategy.DISTRIBUTED,
        "sst_distributed.xlsx",
        time_limit
    )
    results.append(result_distributed)
    
    # =========================================================================
    # COMPARISON AND SUMMARY
    # =========================================================================
    
    # Print comparison table
    print_comparison_table(results)
    
    # =========================================================================
    # FINAL SUMMARY
    # =========================================================================
    
    print_banner("DEMONSTRATION COMPLETE", "█")
    
    successful = sum(1 for r in results if r.success)
    validated = sum(1 for r in results if r.validation_passed)
    total = len(results)
    
    print(f"""
    ═══════════════════════════════════════════════════════════════════════════
                              FINAL SUMMARY
    ═══════════════════════════════════════════════════════════════════════════
    
    Strategies Tested:     {total}
    Successful Solves:     {successful}/{total}
    Validation Passed:     {validated}/{total}
    
    OUTPUT FILES GENERATED:
    """)
    
    for r in results:
        solve_status = "✅" if r.success else "❌"
        valid_status = "✅" if r.validation_passed else "❌" if r.success else "⏭️"
        print(f"      {solve_status} {r.excel_file:<25} ({r.strategy.name}) - Validation: {valid_status}")
    
    print("""
    ═══════════════════════════════════════════════════════════════════════════
    
    VALIDATION SUMMARY:
    """)
    
    for r in results:
        if r.validation_report:
            report = r.validation_report
            print(f"    {r.strategy.name}:")
            print(f"      Total Checks:  {report.total_checks}")
            print(f"      Passed:        {report.passed_checks}")
            print(f"      Failed:        {report.failed_checks}")
            print(f"      Status:        {'✅ ALL PASSED' if report.all_passed else '❌ SOME FAILED'}")
            print()
    
    # Overall success
    all_validated = all(r.validation_passed for r in results if r.success)
    
    print(f"""
    ═══════════════════════════════════════════════════════════════════════════
    
    NEXT STEPS:
    1. Open the Excel files to visualize the color-coded stacking sequences
    2. Review the 'Drop Analysis' sheet in each Excel file
    3. Compare how drop locations differ between strategies:
       - INTERNAL_SYMMETRIC: Drops clustered at center
       - DISTRIBUTED: Drops interspersed with GUARANTEED symmetric pairs
    
    VALIDATION VERIFICATION:
    4. Review the validation reports above
    5. All 6 checks should PASS for both strategies:
       - CHECK_USER_LOCKS
       - CHECK_USER_TARGETS
       - CHECK_PHYSICS_IDENTITY
       - CHECK_SYMMETRY_ROBUST ★ MUST PASS (v4.2 HARD constraint!)
       - CHECK_BALANCE ★ MUST PASS (v4.2 ASTRONOMICAL penalty!)
       - CHECK_DISTRIBUTED_SPACING (for DISTRIBUTED only)
    
    v4.2 GUARANTEES:
    • DISTRIBUTED strategy uses HARD constraint for symmetric pairs
    • Balance penalty of 1,000,000 makes imbalance effectively impossible
    • If CHECK_SYMMETRY_ROBUST or CHECK_BALANCE still fails, there's a bug!
    
    ═══════════════════════════════════════════════════════════════════════════
    """)
    
    # Return success status
    return all(r.success for r in results) and all_validated


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    print("\n" + "▄" * 75)
    print("▄" * 75)
    print("""
    ██████╗ ██████╗  ██████╗ ██████╗     ███████╗████████╗██████╗  █████╗ ████████╗
    ██╔══██╗██╔══██╗██╔═══██╗██╔══██╗    ██╔════╝╚══██╔══╝██╔══██╗██╔══██╗╚══██╔══╝
    ██║  ██║██████╔╝██║   ██║██████╔╝    ███████╗   ██║   ██████╔╝███████║   ██║   
    ██║  ██║██╔══██╗██║   ██║██╔═══╝     ╚════██║   ██║   ██╔══██╗██╔══██║   ██║   
    ██████╔╝██║  ██║╚██████╔╝██║         ███████║   ██║   ██║  ██║██║  ██║   ██║   
    ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝         ╚══════╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝   ╚═╝   
                                                                                    
                    COMPOSITE STACKING SEQUENCE OPTIMIZER
                    v4.2 - Symmetric Distributed (HARD Symmetric Pairs)
    """)
    print("▀" * 75)
    print("▀" * 75 + "\n")
    
    start_time = time.time()
    success = main()
    total_time = time.time() - start_time
    
    print(f"\n⏱️  Total demonstration time: {total_time:.1f} seconds")
    
    if success:
        print("\n🎉 Demonstration completed successfully! All validations PASSED.\n")
        sys.exit(0)
    else:
        print("\n⚠️  Some runs failed or validation issues. Review output above.\n")
        sys.exit(1)
