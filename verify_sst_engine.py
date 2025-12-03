#!/usr/bin/env python3
"""
========================================================================
                SST Engine Verification Suite
========================================================================
Author: Lead QA Automation Engineer / Algorithms Auditor
Purpose: Validate CompositeOptimizer (CP-SAT) Soft Constraint Architecture
         per the "USER IS GOD" requirements.

VERSION 2.0 - Updated for Soft Constraint Architecture

This script tests:
1. Advanced Mode Logic - Mixed Hybrid/Target/Free panels in one run
2. SOFT Constraint Handling - Engineering rules as penalties, not failures
3. Physical Impossibility Detection - Floating ply lock attempts (HARD)
4. Performance Scaling - Large problem sizes under time limits

KEY REQUIREMENT: "USER IS GOD"
- If a user locks 0° next to 90°, the solver MUST NOT return INFEASIBLE
- It MUST return OPTIMAL/FEASIBLE with a DISORIENTATION PENALTY

Usage:
    python verify_sst_engine.py
    python -m unittest verify_sst_engine -v

========================================================================
"""

import unittest
import time
import sys
import numpy as np
from typing import Dict, Tuple, List, Optional

# Import the engine under test
from composite_optimizer import (
    CompositeOptimizer,
    Angle,
    ANGLE_DISPLAY,
    ANGLE_VALUES,
    VALID_ANGLES,
    PenaltyWeights
)


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def print_header(title: str) -> None:
    """Print a formatted test header."""
    print("\n" + "=" * 75)
    print(f"  TEST: {title}")
    print("=" * 75)


def print_subheader(subtitle: str) -> None:
    """Print a formatted subsection header."""
    print(f"\n{'─' * 75}")
    print(f"  {subtitle}")
    print(f"{'─' * 75}")


def verify_lock(matrix: np.ndarray, panel: int, ply: int, expected_angle: int) -> bool:
    """
    Verify that a specific cell in the solution matrix matches the expected angle.
    
    Args:
        matrix: Solution matrix from optimizer
        panel: Panel index (0-based)
        ply: Ply index (0-based)
        expected_angle: Expected angle code
        
    Returns:
        True if the lock is respected, False otherwise
    """
    actual = matrix[panel, ply]
    if actual == expected_angle:
        print(f"    ✓ Lock verified: Panel {panel}, Ply {ply} = {ANGLE_DISPLAY[actual]}")
        return True
    else:
        print(f"    ✗ Lock VIOLATED: Panel {panel}, Ply {ply}")
        print(f"      Expected: {ANGLE_DISPLAY[expected_angle]}, Got: {ANGLE_DISPLAY[actual]}")
        return False


def count_angle_in_panel(matrix: np.ndarray, panel: int, angle: int, thickness: int) -> int:
    """
    Count occurrences of a specific angle in a panel.
    
    Args:
        matrix: Solution matrix from optimizer
        panel: Panel index
        angle: Angle code to count
        thickness: Panel thickness (number of valid plies)
        
    Returns:
        Count of plies with the specified angle
    """
    row = matrix[panel, :thickness]
    return int(np.sum(row == angle))


def verify_target(matrix: np.ndarray, panel: int, angle: int, 
                  expected_count: int, thickness: int) -> bool:
    """
    Verify that a panel has exactly the expected count of a specific angle.
    
    Returns:
        True if target is met, False otherwise
    """
    actual_count = count_angle_in_panel(matrix, panel, angle, thickness)
    if actual_count == expected_count:
        print(f"    ✓ Target verified: Panel {panel}, {ANGLE_DISPLAY[angle]} count = {actual_count}")
        return True
    else:
        print(f"    ✗ Target MISSED: Panel {panel}, {ANGLE_DISPLAY[angle]}")
        print(f"      Expected: {expected_count}, Got: {actual_count}")
        return False


def check_disorientation_violations(matrix: np.ndarray, panel: int, 
                                    thickness: int, max_delta: int = 45) -> List[Tuple[int, int, int, int]]:
    """
    Check for disorientation violations in a panel.
    
    Returns:
        List of violations as (ply_i, angle_i, ply_j, angle_j) tuples
    """
    violations = []
    for i in range(thickness - 1):
        a1 = matrix[panel, i]
        a2 = matrix[panel, i + 1]
        if a1 != Angle.DROP and a2 != Angle.DROP:
            delta = abs(ANGLE_VALUES[a1] - ANGLE_VALUES[a2])
            if delta > max_delta:
                violations.append((i, a1, i + 1, a2))
    return violations


# =============================================================================
# TEST SCENARIO 1: Advanced Mode User Story (with valid transitions)
# =============================================================================

class TestAdvancedModeIntegration(unittest.TestCase):
    """
    TEST SCENARIO 1: The "Advanced Mode" User Story (Integration Test)
    
    WHAT THIS PROVES:
    - The engine can handle a MIX of constraint types simultaneously:
      * Hybrid panels (locks + targets)
      * Target-only panels
      * Constraint-only panels (single lock)
      * Fully free panels
      * End constraint panels (boundary locks)
    - The engine correctly maps ply indices across panels with different thicknesses
    - All constraints are respected in the final solution
    
    USER STORY:
    "As a structural engineer, I need to lock specific plies for manufacturing,
     set angle count targets for load requirements, leave some panels free,
     and the optimizer should find a valid stacking sequence for ALL panels."
    """
    
    @classmethod
    def setUpClass(cls):
        """Set up the test with the exact scenario from requirements."""
        print_header("ADVANCED MODE USER STORY (Integration Test)")
        
        # Thicknesses: [40, 38, 36, 34, 32] - will be sorted internally
        cls.panel_thicknesses = [40, 38, 36, 34, 32]
        cls.optimizer = None
        cls.solution_matrix = None
        cls.solve_success = False
        
        print("\n  📋 SCENARIO DEFINITION:")
        print("  ─────────────────────────────────────────────────────────────────────")
        print("  Panel 0 (40 plies): HYBRID - Locks at (0,0)=+45°, (0,1)=0°")
        print("                              Targets: 8 of +45°, 8 of -45°")
        print("  Panel 1 (38 plies): TARGET ONLY - Target: 6 of 0°")
        print("  Panel 2 (36 plies): CONSTRAINT ONLY - Lock at (2,6)=90°")
        print("  Panel 3 (34 plies): FULLY FREE - No locks, no targets")
        print("  Panel 4 (32 plies): END CONSTRAINT - Lock at (4,31)=90°")
        print("  ─────────────────────────────────────────────────────────────────────")
        
        # Build the optimizer with all constraints
        cls._build_and_solve()
    
    @classmethod
    def _build_and_solve(cls):
        """Build the optimizer and solve the problem."""
        
        print_subheader("Building Optimizer")
        
        cls.optimizer = CompositeOptimizer(cls.panel_thicknesses)
        
        # Use VALID transitions for this integration test
        locks = {
            (0, 0): Angle.DEG_45,   # First ply = +45°
            (0, 1): Angle.DEG_0,    # Second ply = 0° (valid: 45° from +45)
            (2, 6): Angle.DEG_90,   # Panel 2, ply 6 = 90°
            (4, 31): Angle.DEG_90,  # Panel 4, ply 31 = 90°
        }
        
        targets = {
            (0, Angle.DEG_45): 8,    # Panel 0: exactly 8 of +45°
            (0, Angle.DEG_M45): 8,   # Panel 0: exactly 8 of -45°
            (1, Angle.DEG_0): 6,     # Panel 1: exactly 6 of 0°
        }
        
        print("\n  Adding constraints...")
        cls.optimizer.add_user_constraints(locks=locks, targets=targets)
        
        # Enable standard rules (blending OFF for variable thickness feasibility)
        cls.optimizer.add_rules(
            symmetry=True,
            balance=True,
            covering=True,
            continuity=True,
            blending=False,  # OFF - variable thickness panels
            ten_percent_rule=True,
            contiguity=True,
            disorientation=True,
            staggering=True
        )
        
        print_subheader("Solving")
        cls.solve_success = cls.optimizer.solve(time_limit=120.0)
        
        if cls.solve_success:
            cls.solution_matrix = cls.optimizer.solution_matrix
            print(f"\n  ✅ SOLVER SUCCESS: Status = {cls.optimizer.solve_status}")
            print(f"     Time: {cls.optimizer.solve_time:.2f}s")
            print(f"     Penalty: {cls.optimizer.fitness_score}")
        else:
            print(f"\n  ❌ SOLVER FAILED: Status = {cls.optimizer.solve_status}")
    
    def test_01_solution_found(self):
        """Verify that a solution was found."""
        print_subheader("TEST 1.1: Solution Found")
        
        self.assertTrue(self.solve_success, "Optimizer should find a solution")
        self.assertIsNotNone(self.solution_matrix, "Solution matrix should exist")
        self.assertIn(self.optimizer.solve_status, ["OPTIMAL", "FEASIBLE"],
                      "Status should be OPTIMAL or FEASIBLE")
    
    def test_02_locks_respected(self):
        """Verify all lock constraints are respected in the solution."""
        print_subheader("TEST 1.2: Locks Respected")
        
        if self.solution_matrix is None:
            self.skipTest("No solution available")
        
        all_locks_ok = True
        
        # Check Panel 0 locks
        if not verify_lock(self.solution_matrix, 0, 0, Angle.DEG_45):
            all_locks_ok = False
        if not verify_lock(self.solution_matrix, 0, 1, Angle.DEG_0):
            all_locks_ok = False
        
        # Check Panel 2 lock
        if not verify_lock(self.solution_matrix, 2, 6, Angle.DEG_90):
            all_locks_ok = False
        
        # Check Panel 4 lock (end constraint)
        if not verify_lock(self.solution_matrix, 4, 31, Angle.DEG_90):
            all_locks_ok = False
        
        self.assertTrue(all_locks_ok, "All locks should be respected")
    
    def test_03_targets_respected(self):
        """Verify all target count constraints are met."""
        print_subheader("TEST 1.3: Targets Respected")
        
        if self.solution_matrix is None:
            self.skipTest("No solution available")
        
        all_targets_ok = True
        
        # Panel 0: 8 of +45°, 8 of -45°
        thicknesses = sorted(self.panel_thicknesses, reverse=True)
        
        if not verify_target(self.solution_matrix, 0, Angle.DEG_45, 8, thicknesses[0]):
            all_targets_ok = False
        if not verify_target(self.solution_matrix, 0, Angle.DEG_M45, 8, thicknesses[0]):
            all_targets_ok = False
        
        # Panel 1: 6 of 0°
        if not verify_target(self.solution_matrix, 1, Angle.DEG_0, 6, thicknesses[1]):
            all_targets_ok = False
        
        self.assertTrue(all_targets_ok, "All target counts should be met")
    
    def test_04_soft_constraints_working(self):
        """Verify soft constraints are contributing to objective."""
        print_subheader("TEST 1.4: Soft Constraint Objective")
        
        if self.solution_matrix is None:
            self.skipTest("No solution available")
        
        # The optimizer should have a penalty breakdown
        penalty_breakdown = self.optimizer.penalty_breakdown
        
        print(f"\n  Penalty Breakdown:")
        for constraint, cost in penalty_breakdown.items():
            print(f"    {constraint}: {cost}")
        
        # At minimum, we should have penalty tracking enabled
        self.assertIsNotNone(penalty_breakdown, "Penalty breakdown should exist")
        print("\n    ✓ Soft constraint penalty tracking is working")


# =============================================================================
# TEST SCENARIO 2: BAD USER TEST (CRITICAL - Must Pass!)
# =============================================================================

class TestBadUserConflict(unittest.TestCase):
    """
    TEST SCENARIO 2: The "Bad User" Test (CRITICAL REQUIREMENT)
    
    REQUIREMENT: "USER IS GOD"
    
    If a user manually locks a 0° ply next to a 90° ply (violating disorientation),
    the solver MUST NOT return INFEASIBLE. It MUST return OPTIMAL/FEASIBLE with
    a DISORIENTATION PENALTY.
    
    PASS CRITERIA:
    - Status MUST be OPTIMAL or FEASIBLE (NOT INFEASIBLE)
    - Penalty score MUST be > 0 (disorientation penalty was added)
    - User locks MUST be respected exactly
    
    This is the core requirement that drove the soft constraint refactoring.
    """
    
    @classmethod
    def setUpClass(cls):
        """Set up the bad user scenario."""
        print_header("BAD USER TEST (CRITICAL - USER IS GOD)")
        
        cls.panel_thicknesses = [10]  # Simple 1-panel, 10-ply setup
        cls.optimizer = None
        cls.solve_success = False
        cls.solve_status = None
        cls.penalty_score = 0
        
        print("\n  📋 BAD USER SCENARIO:")
        print("  ─────────────────────────────────────────────────────────────────────")
        print("  Setup: 1 Panel, 10 Plies")
        print("  User Action: Force disorientation violation")
        print("    • Lock Ply 0 = 0°")
        print("    • Lock Ply 1 = 90°")
        print("    • This creates a 90° transition (max allowed = 45°)")
        print("  ")
        print("  EXPECTED BEHAVIOR (v2.0 Soft Constraint Architecture):")
        print("    • Status: OPTIMAL or FEASIBLE (NOT INFEASIBLE!)")
        print("    • Penalty: > 0 (disorientation penalty applied)")
        print("    • Locks: Respected exactly")
        print("  ─────────────────────────────────────────────────────────────────────")
        
        cls._build_and_solve()
    
    @classmethod
    def _build_and_solve(cls):
        """Build and solve the bad user scenario."""
        
        cls.optimizer = CompositeOptimizer(cls.panel_thicknesses)
        
        # Force FORBIDDEN transition: 0° -> 90° (90° change violates max 45°)
        locks = {
            (0, 0): Angle.DEG_0,   # Ply 0 = 0°
            (0, 1): Angle.DEG_90,  # Ply 1 = 90° (FORBIDDEN: 90° change)
        }
        
        cls.optimizer.add_user_constraints(locks=locks)
        
        # Enable all rules including disorientation
        cls.optimizer.add_rules(
            symmetry=True,
            balance=True,
            covering=True,
            continuity=True,
            blending=False,
            ten_percent_rule=True,
            contiguity=True,
            disorientation=True,  # This is the violated rule
            staggering=True
        )
        
        print_subheader("Solving (Bad User Input)")
        cls.solve_success = cls.optimizer.solve(time_limit=30.0)
        cls.solve_status = cls.optimizer.solve_status
        cls.penalty_score = cls.optimizer.fitness_score
        
        print(f"\n  RESULT: {cls.solve_status}")
        print(f"  PENALTY: {cls.penalty_score}")
    
    def test_01_not_infeasible(self):
        """CRITICAL: Bad user input must NOT return INFEASIBLE."""
        print_subheader("TEST 2.1: NOT INFEASIBLE (Critical)")
        
        print(f"\n  Solver Status: {self.solve_status}")
        
        if self.solve_status == "INFEASIBLE":
            print("\n  ❌ CRITICAL FAILURE!")
            print("     The engine returned INFEASIBLE for user-locked disorientation.")
            print("     This violates the 'USER IS GOD' requirement.")
            print("     Soft constraint architecture is NOT working correctly.")
            self.fail("Bad user input returned INFEASIBLE - USER IS GOD requirement violated!")
        
        print("\n  ✅ Engine did NOT return INFEASIBLE for bad user input.")
        self.assertNotEqual(self.solve_status, "INFEASIBLE",
                            "Bad user input should NOT cause INFEASIBLE")
    
    def test_02_solution_found(self):
        """Verify a solution was found despite bad user input."""
        print_subheader("TEST 2.2: Solution Found")
        
        print(f"\n  Solver Status: {self.solve_status}")
        
        self.assertTrue(self.solve_success, "Solution should be found")
        self.assertIn(self.solve_status, ["OPTIMAL", "FEASIBLE"],
                      "Status should be OPTIMAL or FEASIBLE")
        
        print("\n  ✅ Solution was found despite disorientation violation.")
    
    def test_03_penalty_applied(self):
        """Verify that a disorientation penalty was applied."""
        print_subheader("TEST 2.3: Disorientation Penalty Applied")
        
        if not self.solve_success:
            self.skipTest("No solution found")
        
        print(f"\n  Total Penalty Score: {self.penalty_score}")
        
        # Check penalty breakdown
        breakdown = self.optimizer.penalty_breakdown
        disor_penalty = breakdown.get('Disorientation', 0)
        
        print(f"  Disorientation Penalty: {disor_penalty}")
        
        # The penalty should be at least the weight of one disorientation violation
        expected_min_penalty = PenaltyWeights.DISORIENTATION
        
        self.assertGreater(disor_penalty, 0,
                           f"Disorientation penalty should be > 0, got {disor_penalty}")
        self.assertGreaterEqual(disor_penalty, expected_min_penalty,
                                f"Disorientation penalty should be >= {expected_min_penalty}")
        
        print(f"\n  ✅ Disorientation penalty was correctly applied: {disor_penalty}")
    
    def test_04_locks_respected(self):
        """Verify user locks are respected even when they violate rules."""
        print_subheader("TEST 2.4: User Locks Respected")
        
        if not self.solve_success or self.optimizer.solution_matrix is None:
            self.skipTest("No solution available")
        
        matrix = self.optimizer.solution_matrix
        
        # Verify the "bad" locks are respected
        lock_0_ok = verify_lock(matrix, 0, 0, Angle.DEG_0)
        lock_1_ok = verify_lock(matrix, 0, 1, Angle.DEG_90)
        
        self.assertTrue(lock_0_ok and lock_1_ok, "User locks must be respected")
        
        print("\n  ✅ User locks were respected exactly as specified.")
    
    def test_05_violation_reported(self):
        """Verify the disorientation violation is reported in validation."""
        print_subheader("TEST 2.5: Violation Reported")
        
        if not self.solve_success:
            self.skipTest("No solution found")
        
        violations = self.optimizer.violations
        
        print(f"\n  Violations found: {len(violations)}")
        for v in violations:
            print(f"    • {v}")
        
        # Look for disorientation violation in the list
        disor_violations = [v for v in violations if "Disorientation" in v]
        
        self.assertGreater(len(disor_violations), 0,
                           "Disorientation violation should be reported")
        
        print(f"\n  ✅ Disorientation violation was correctly reported.")


# =============================================================================
# TEST SCENARIO 2B: Multiple Bad Transitions
# =============================================================================

class TestMultipleBadTransitions(unittest.TestCase):
    """
    TEST SCENARIO 2B: Multiple Disorientation Violations
    
    Tests that the solver handles multiple user-forced violations correctly
    and accumulates penalties appropriately.
    """
    
    @classmethod
    def setUpClass(cls):
        """Set up scenario with multiple bad transitions."""
        print_header("MULTIPLE BAD TRANSITIONS TEST")
        
        cls.panel_thicknesses = [10]
        cls.optimizer = None
        cls.solve_success = False
        
        print("\n  📋 SCENARIO:")
        print("  ─────────────────────────────────────────────────────────────────────")
        print("  User locks two consecutive bad transitions:")
        print("    • Ply 0 = 0° -> Ply 1 = 90° (bad: 90° change)")
        print("    • Ply 2 = +45° -> Ply 3 = -45° (bad: 90° change)")
        print("  Expected: 2 disorientation penalties in solution")
        print("  ─────────────────────────────────────────────────────────────────────")
        
        cls._build_and_solve()
    
    @classmethod
    def _build_and_solve(cls):
        """Build and solve."""
        
        cls.optimizer = CompositeOptimizer(cls.panel_thicknesses)
        
        # Force TWO forbidden transitions
        locks = {
            (0, 0): Angle.DEG_0,    # 0° 
            (0, 1): Angle.DEG_90,   # 90° (bad: 90° from 0°)
            (0, 2): Angle.DEG_45,   # +45°
            (0, 3): Angle.DEG_M45,  # -45° (bad: 90° from +45°)
        }
        
        cls.optimizer.add_user_constraints(locks=locks)
        
        cls.optimizer.add_rules(
            symmetry=True,
            balance=True,
            covering=True,
            continuity=True,
            blending=False,
            ten_percent_rule=True,
            contiguity=True,
            disorientation=True,
            staggering=True
        )
        
        print_subheader("Solving (Multiple Bad Transitions)")
        cls.solve_success = cls.optimizer.solve(time_limit=30.0)
        
        print(f"\n  RESULT: {cls.optimizer.solve_status}")
        print(f"  PENALTY: {cls.optimizer.fitness_score}")
    
    def test_01_solution_found(self):
        """Verify solution found with multiple violations."""
        print_subheader("TEST 2B.1: Solution Found")
        
        self.assertTrue(self.solve_success, "Solution should be found")
        self.assertIn(self.optimizer.solve_status, ["OPTIMAL", "FEASIBLE"])
        
        print(f"\n  ✅ Solution found: {self.optimizer.solve_status}")
    
    def test_02_multiple_penalties(self):
        """Verify multiple penalties accumulated."""
        print_subheader("TEST 2B.2: Multiple Penalties")
        
        if not self.solve_success:
            self.skipTest("No solution found")
        
        breakdown = self.optimizer.penalty_breakdown
        disor_penalty = breakdown.get('Disorientation', 0)
        
        print(f"\n  Disorientation Penalty: {disor_penalty}")
        
        # Should be at least 2x the base penalty
        min_expected = 2 * PenaltyWeights.DISORIENTATION
        
        self.assertGreaterEqual(disor_penalty, min_expected,
                                f"Expected at least {min_expected} penalty for 2 violations")
        
        print(f"\n  ✅ Multiple penalties correctly accumulated: {disor_penalty}")


# =============================================================================
# TEST SCENARIO 3: Physics Test (Floating Ply Detection)
# =============================================================================

class TestPhysicsFloatingPly(unittest.TestCase):
    """
    TEST SCENARIO 3: The "Physics" Test (HARD Constraint)
    
    WHAT THIS PROVES:
    - Tests that the engine correctly handles physical impossibilities
    - Specifically: Trying to lock a ply that doesn't exist (is dropped)
    - This is a HARD constraint - physical impossibility cannot be penalized
    
    SCENARIO:
    - 2 Panels: 10 plies -> 8 plies
    - Panel 1 drops 2 plies (plies 8 and 9 in the thicker panel)
    - Try to lock ply index 9 in Panel 1 (which is a DROP position)
    
    Expected: Warning raised, lock skipped (or INFEASIBLE if lock forced)
    """
    
    @classmethod
    def setUpClass(cls):
        """Set up the physics test scenario."""
        print_header("PHYSICS TEST (HARD Constraint - Floating Ply)")
        
        cls.panel_thicknesses = [10, 8]  # 10 -> 8 (drop 2 plies)
        cls.optimizer = None
        cls.solve_success = False
        cls.warning_raised = False
        cls.error_raised = False
        
        print("\n  📋 PHYSICS SCENARIO:")
        print("  ─────────────────────────────────────────────────────────────────────")
        print("  Structure: 2 Panels")
        print("    • Panel 0: 10 plies (indices 0-9)")
        print("    • Panel 1: 8 plies (indices 0-7, with 8-9 being DROPs)")
        print("  Action: Try to lock ply 9 in Panel 1 (a DROP position)")
        print("  Expected: Warning raised, lock skipped (physical impossibility)")
        print("  ─────────────────────────────────────────────────────────────────────")
        
        cls._build_and_solve()
    
    @classmethod
    def _build_and_solve(cls):
        """Attempt to build and solve with floating ply lock."""
        
        cls.optimizer = CompositeOptimizer(cls.panel_thicknesses)
        
        print_subheader("Attempting Invalid Lock")
        
        # Try to lock a ply that is DROPPED in the thinner panel
        # Panel 1 has thickness 8, so ply index 9 is beyond its range
        locks = {
            (1, 9): Angle.DEG_0,  # Panel 1 (8 plies) - ply 9 doesn't exist!
        }
        
        # Capture stdout to check for warnings
        import io
        import sys
        
        captured_output = io.StringIO()
        sys.stdout = captured_output
        
        try:
            cls.optimizer.add_user_constraints(locks=locks)
            cls.optimizer.add_rules(
                symmetry=True,
                balance=True,
                covering=True,
                continuity=True,
                blending=False,
                ten_percent_rule=True,
                contiguity=True,
                disorientation=True,
                staggering=True
            )
            cls.solve_success = cls.optimizer.solve(time_limit=30.0)
        except Exception as e:
            cls.error_raised = True
            cls.error_message = str(e)
        finally:
            sys.stdout = sys.__stdout__
        
        # Check captured output for warnings
        output = captured_output.getvalue()
        if "Warning" in output or "⚠" in output:
            cls.warning_raised = True
            print("\n  ✓ Warning was raised (as expected):")
            for line in output.split('\n'):
                if "Warning" in line or "⚠" in line:
                    print(f"    {line}")
        
        print(f"\n  Warning Raised: {cls.warning_raised}")
        print(f"  Error Raised: {cls.error_raised}")
        print(f"  Solve Success: {cls.solve_success}")
    
    def test_01_out_of_bounds_detection(self):
        """Verify the engine detects out-of-bounds lock attempts."""
        print_subheader("TEST 3.1: Out-of-Bounds Lock Detection")
        
        # The engine should have raised a warning and skipped the invalid lock
        detection_occurred = self.warning_raised or self.error_raised
        
        if self.warning_raised:
            print("\n  ✅ ENGINE BEHAVIOR: Warning raised for out-of-bounds lock")
            print("     • Lock was skipped (constraint not added)")
            print("     • Engine continues with valid constraints")
        elif self.error_raised:
            print("\n  ✅ ENGINE BEHAVIOR: Error raised for invalid lock")
            print("     • Immediate feedback on physical impossibility")
        else:
            print("\n  ⚠️  ENGINE BEHAVIOR: Invalid lock may have been silently ignored")
        
        self.assertTrue(detection_occurred, 
            "Engine should detect and handle out-of-bounds lock attempts")
    
    def test_02_solution_found_after_warning(self):
        """If warning was raised and lock skipped, solution should be found."""
        print_subheader("TEST 3.2: Solution After Warning")
        
        if not self.warning_raised:
            self.skipTest("No warning was raised")
        
        # If the invalid lock was skipped, the solver should find a solution
        self.assertTrue(self.solve_success, 
            "After skipping invalid lock, solver should find solution")
        
        print("\n  ✅ Solution found after invalid lock was skipped")


# =============================================================================
# TEST SCENARIO 4: Performance Stress Test
# =============================================================================

class TestPerformanceStress(unittest.TestCase):
    """
    TEST SCENARIO 4: Performance Stress Test
    
    WHAT THIS PROVES:
    - The engine can scale to realistic industrial problem sizes
    - Performance is acceptable (< 10.0 seconds for 10 panels, 80 max plies)
    - Soft constraint architecture doesn't significantly impact performance
    
    SCENARIO:
    - 10 Panels, starting at 80 plies, decreasing by 2
    - Thicknesses: [80, 78, 76, 74, 72, 70, 68, 66, 64, 62]
    - No user constraints (pure optimization)
    - All standard rules enabled
    """
    
    TIME_LIMIT = 10.0  # Maximum acceptable solve time (slightly higher for soft constraints)
    
    @classmethod
    def setUpClass(cls):
        """Set up and run the performance test."""
        print_header("PERFORMANCE STRESS TEST")
        
        # 10 panels: 80, 78, 76, 74, 72, 70, 68, 66, 64, 62
        cls.panel_thicknesses = [80 - 2*i for i in range(10)]
        cls.optimizer = None
        cls.solve_time = None
        cls.solve_success = False
        
        print("\n  📋 STRESS TEST CONFIGURATION:")
        print("  ─────────────────────────────────────────────────────────────────────")
        print(f"  Panels: {len(cls.panel_thicknesses)}")
        print(f"  Thicknesses: {cls.panel_thicknesses}")
        print(f"  Total Variables: ~{len(cls.panel_thicknesses) * max(cls.panel_thicknesses) * 5}")
        print(f"  Time Limit: {cls.TIME_LIMIT} seconds")
        print("  Constraints: All standard rules enabled (blending OFF)")
        print("  Note: Soft constraint variables add overhead but should stay under limit")
        print("  ─────────────────────────────────────────────────────────────────────")
        
        cls._run_performance_solve()
    
    @classmethod
    def _run_performance_solve(cls):
        """Execute the performance solve and store results."""
        
        cls.optimizer = CompositeOptimizer(cls.panel_thicknesses)
        
        cls.optimizer.add_rules(
            symmetry=True,
            balance=True,
            covering=True,
            continuity=True,
            blending=False,
            ten_percent_rule=True,
            contiguity=True,
            disorientation=True,
            staggering=True
        )
        
        print("\n  Starting timer...")
        start_time = time.time()
        
        cls.solve_success = cls.optimizer.solve(time_limit=cls.TIME_LIMIT + 5.0)
        cls.solve_time = time.time() - start_time
        
        print(f"\n  ⏱️  Solve Time: {cls.solve_time:.3f} seconds")
        print(f"  📊 Status: {cls.optimizer.solve_status}")
        print(f"  💰 Penalty: {cls.optimizer.fitness_score}")
    
    def test_01_solve_performance(self):
        """Test solver performance under stress."""
        print_subheader("TEST 4.1: Solve Performance")
        
        print(f"\n  ⏱️  Solve Time: {self.solve_time:.3f} seconds")
        print(f"  📊 Status: {self.optimizer.solve_status}")
        
        if self.solve_time <= self.TIME_LIMIT:
            print(f"\n  ✅ PERFORMANCE PASS: {self.solve_time:.3f}s < {self.TIME_LIMIT}s")
        else:
            print(f"\n  ⚠️  PERFORMANCE WARNING: {self.solve_time:.3f}s > {self.TIME_LIMIT}s")
        
        self.assertLessEqual(self.solve_time, self.TIME_LIMIT,
            f"Solve time ({self.solve_time:.3f}s) should be under {self.TIME_LIMIT}s")
    
    def test_02_solution_found(self):
        """Verify a solution was found in the stress test."""
        print_subheader("TEST 4.2: Solution Found")
        
        self.assertTrue(self.solve_success, "Solution should be found")
        self.assertIn(self.optimizer.solve_status, ["OPTIMAL", "FEASIBLE"])
        
        print(f"\n  ✅ Solution found: {self.optimizer.solve_status}")
    
    def test_03_minimal_penalty(self):
        """Verify stress test with no violations has low penalty."""
        print_subheader("TEST 4.3: Minimal Penalty (No User Violations)")
        
        if not self.solve_success:
            self.skipTest("No solution found")
        
        # Without user-forced violations, penalty should be 0 or very low
        # (some minor balance/symmetry issues might occur)
        penalty = self.optimizer.fitness_score
        
        print(f"\n  Total Penalty: {penalty}")
        print(f"  Penalty Breakdown: {self.optimizer.penalty_breakdown}")
        
        # We expect a low penalty for a clean solve
        # High penalty would indicate solver issues
        max_acceptable_penalty = 5000  # Reasonable threshold
        
        self.assertLess(penalty, max_acceptable_penalty,
            f"Clean solve should have low penalty (got {penalty})")
        
        print(f"\n  ✅ Penalty is within acceptable range for clean solve")


# =============================================================================
# TEST SCENARIO 5: Contiguity Soft Constraint Test
# =============================================================================

class TestContiguityPenalty(unittest.TestCase):
    """
    TEST SCENARIO 5: Contiguity (Blocking) Soft Constraint
    
    Tests that the contiguity constraint works as a soft penalty:
    - If user forces 4+ consecutive same angles, solver should accept with penalty
    - NOT return INFEASIBLE
    """
    
    @classmethod
    def setUpClass(cls):
        """Set up contiguity violation scenario."""
        print_header("CONTIGUITY SOFT CONSTRAINT TEST")
        
        cls.panel_thicknesses = [12]  # Simple 1-panel
        cls.optimizer = None
        cls.solve_success = False
        
        print("\n  📋 SCENARIO:")
        print("  ─────────────────────────────────────────────────────────────────────")
        print("  User forces 4 consecutive 0° plies (max allowed = 3)")
        print("    • Ply 0-3 = 0° (4 consecutive)")
        print("  Expected: Solution with CONTIGUITY penalty, NOT INFEASIBLE")
        print("  ─────────────────────────────────────────────────────────────────────")
        
        cls._build_and_solve()
    
    @classmethod
    def _build_and_solve(cls):
        """Build and solve."""
        
        cls.optimizer = CompositeOptimizer(cls.panel_thicknesses)
        
        # Force 4 consecutive same angles (violates contiguity max=3)
        locks = {
            (0, 0): Angle.DEG_0,
            (0, 1): Angle.DEG_0,
            (0, 2): Angle.DEG_0,
            (0, 3): Angle.DEG_0,  # 4th consecutive 0° (violation!)
        }
        
        cls.optimizer.add_user_constraints(locks=locks)
        
        cls.optimizer.add_rules(
            symmetry=True,
            balance=True,
            covering=True,
            continuity=True,
            blending=False,
            ten_percent_rule=True,
            contiguity=True,  # This is violated
            disorientation=True,
            staggering=True
        )
        
        print_subheader("Solving (Contiguity Violation)")
        cls.solve_success = cls.optimizer.solve(time_limit=30.0)
        
        print(f"\n  RESULT: {cls.optimizer.solve_status}")
        print(f"  PENALTY: {cls.optimizer.fitness_score}")
    
    def test_01_solution_found(self):
        """Verify solution found despite contiguity violation."""
        print_subheader("TEST 5.1: Solution Found")
        
        self.assertTrue(self.solve_success, "Solution should be found")
        self.assertNotEqual(self.optimizer.solve_status, "INFEASIBLE",
                            "Contiguity violation should NOT cause INFEASIBLE")
        
        print(f"\n  ✅ Solution found: {self.optimizer.solve_status}")
    
    def test_02_contiguity_penalty(self):
        """Verify contiguity penalty was applied."""
        print_subheader("TEST 5.2: Contiguity Penalty Applied")
        
        if not self.solve_success:
            self.skipTest("No solution found")
        
        breakdown = self.optimizer.penalty_breakdown
        contig_penalty = breakdown.get('Contiguity', 0)
        
        print(f"\n  Contiguity Penalty: {contig_penalty}")
        
        self.assertGreater(contig_penalty, 0, "Contiguity penalty should be applied")
        
        print(f"\n  ✅ Contiguity penalty correctly applied: {contig_penalty}")


# =============================================================================
# TEST RUNNER
# =============================================================================

def run_all_tests():
    """Run all verification tests and generate a summary report."""
    
    print("\n" + "█" * 75)
    print("█" + " " * 73 + "█")
    print("█       SST ENGINE VERIFICATION SUITE v2.0 - SOFT CONSTRAINTS        █")
    print("█" + " " * 73 + "█")
    print("█" * 75)
    
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add tests in order
    suite.addTests(loader.loadTestsFromTestCase(TestAdvancedModeIntegration))
    suite.addTests(loader.loadTestsFromTestCase(TestBadUserConflict))  # CRITICAL TEST
    suite.addTests(loader.loadTestsFromTestCase(TestMultipleBadTransitions))
    suite.addTests(loader.loadTestsFromTestCase(TestPhysicsFloatingPly))
    suite.addTests(loader.loadTestsFromTestCase(TestPerformanceStress))
    suite.addTests(loader.loadTestsFromTestCase(TestContiguityPenalty))
    
    # Run tests with verbosity
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Print summary
    print("\n" + "█" * 75)
    print("█" + " " * 73 + "█")
    print("█                         TEST SUMMARY                               █")
    print("█" + " " * 73 + "█")
    print("█" * 75)
    
    total = result.testsRun
    failures = len(result.failures)
    errors = len(result.errors)
    skipped = len(result.skipped)
    passed = total - failures - errors - skipped
    
    print(f"\n  Total Tests: {total}")
    print(f"  ✅ Passed:   {passed}")
    print(f"  ❌ Failed:   {failures}")
    print(f"  💥 Errors:   {errors}")
    print(f"  ⏭️  Skipped:  {skipped}")
    
    # Special check for the critical test
    bad_user_passed = True
    for test, _ in result.failures + result.errors:
        if "BadUser" in str(test):
            bad_user_passed = False
            break
    
    print("\n" + "─" * 75)
    print("  CRITICAL REQUIREMENT CHECK: 'USER IS GOD'")
    print("─" * 75)
    if bad_user_passed:
        print("  ✅ Bad User Test: PASSED")
        print("     → User-forced violations are ACCEPTED with PENALTY")
        print("     → Soft constraint architecture is WORKING")
    else:
        print("  ❌ Bad User Test: FAILED")
        print("     → Engine still returns INFEASIBLE for user violations")
        print("     → Soft constraint refactoring REQUIRED")
    
    if failures == 0 and errors == 0:
        print("\n  🎉 ALL TESTS PASSED!")
    else:
        print("\n  ⚠️  SOME TESTS FAILED - Review output above")
    
    print("\n" + "=" * 75)
    
    return result


if __name__ == "__main__":
    # Run with detailed output
    run_all_tests()
