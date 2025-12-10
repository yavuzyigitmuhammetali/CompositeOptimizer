#!/usr/bin/env python3
"""
Ultimate verification suite for the CompositeOptimizer (v5.0).

Focuses on the "Advanced Mode" behavior with mixed locks/targets, physics-aware
distributed drops, and strict global indexing semantics.
"""

import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import time
import unittest
from typing import List, Optional

try:
    from composite_optimizer import (
        CompositeOptimizer,
        CompositeStackingGenerator,
        DropStrategy,
        Angle,
        RuleConfig,
        SSTValidator,
    )
    ORTOOLS_AVAILABLE = True
    IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - advisory guard
    ORTOOLS_AVAILABLE = False
    IMPORT_ERROR = exc
    CompositeOptimizer = None
    CompositeStackingGenerator = None
    DropStrategy = None
    Angle = None
    RuleConfig = None
    SSTValidator = None


if ORTOOLS_AVAILABLE:

    def build_overlay_pattern() -> List[int]:
        """
        Build a fully defined 32-ply overlay that is symmetric, balanced, and
        compatible with upstream locks/targets.
        """
        half = [
            Angle.DEG_45,  # 0  (Panel 0 lock)
            Angle.DEG_M45,  # 1  (Panel 0 lock)
            Angle.DEG_0,
            Angle.DEG_45,
            Angle.DEG_90,
            Angle.DEG_90,
            Angle.DEG_90,  # 6 (Panel 2 lock)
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


    def count_angle(matrix, panel: int, angle: int, limit: Optional[int] = None) -> int:
        """Count occurrences of an angle up to `limit` plies (default: full width)."""
        if limit is None:
            limit = matrix.shape[1]
        return sum(1 for i in range(limit) if matrix[panel, i] == angle)


    class TestAdvancedModeUserStory(unittest.TestCase):
        """Integration test for mixed locks, targets, free panels, and overlay."""

        @classmethod
        def setUpClass(cls):
            cls.thicknesses = [40, 38, 36, 34, 32]
            cls.optimizer = CompositeOptimizer(
                cls.thicknesses, strategy=DropStrategy.DISTRIBUTED
            )

            overlay = build_overlay_pattern()
            locks = {
                (0, 0): Angle.DEG_45,
                (0, 1): Angle.DEG_M45,
                (2, 6): Angle.DEG_90,
            }
            # Fully define panel 4 with 32 locks
            locks.update({(4, idx): angle for idx, angle in enumerate(overlay)})

            cls.optimizer.add_user_constraints(locks=locks)
            cls.optimizer.add_target_count(0, Angle.DEG_45, 8)
            cls.optimizer.add_target_count(0, Angle.DEG_M45, 8)
            cls.optimizer.add_target_count(1, Angle.DEG_0, 6)

            cls.optimizer.add_rules(
                symmetry=True,
                balance=True,
                covering=True,
                continuity=True,
                blending=False,
                ten_percent_rule=True,
                contiguity=True,
                disorientation=True,
                staggering=True,
                center_drop=True,
            )

            cls.solve_success = cls.optimizer.solve(time_limit=60.0)
            cls.matrix = cls.optimizer.solution_matrix
            cls.overlay = overlay
            cls.validator = (
                cls.optimizer.validate(verbose=False, enforce_disorientation=False)
                if cls.solve_success
                else None
            )

        def test_status_and_locks(self):
            self.assertTrue(self.solve_success, "Solver should find a solution")
            self.assertIn(
                self.optimizer.solve_status,
                ["OPTIMAL", "FEASIBLE"],
                "Status should be valid",
            )
            self.assertEqual(self.matrix[0, 0], Angle.DEG_45)
            self.assertEqual(self.matrix[0, 1], Angle.DEG_M45)
            self.assertEqual(self.matrix[2, 6], Angle.DEG_90)

        def test_targets_and_counts(self):
            plus45 = count_angle(self.matrix, 0, Angle.DEG_45)
            minus45 = count_angle(self.matrix, 0, Angle.DEG_M45)
            zeros_p1 = count_angle(self.matrix, 1, Angle.DEG_0)

            self.assertEqual(plus45, 8, "Panel 0 must have exactly eight +45° plies")
            self.assertEqual(minus45, 8, "Panel 0 must have exactly eight -45° plies")
            self.assertEqual(zeros_p1, 6, "Panel 1 must have exactly six 0° plies")

        def test_overlay_respected(self):
            for idx, angle in enumerate(self.overlay):
                self.assertEqual(
                    self.matrix[4, idx],
                    angle,
                    f"Overlay lock mismatch at Panel 4 row {idx}",
                )

        def test_symmetry_and_balance_hold(self):
            self.assertIsNotNone(self.validator)
            self.assertTrue(
                self.validator.results["CHECK_SYMMETRY_ROBUST"].passed,
                "Symmetry should hold for all panels",
            )
            self.assertTrue(
                self.validator.results["CHECK_BALANCE"].passed,
                "+45/-45 balance should hold for all panels",
            )

    def test_invalid_overlay_lock_rejected(self):
        bad_optimizer = CompositeOptimizer(self.thicknesses)
        # Row 31 is OK
        bad_optimizer.add_user_constraints(locks={(4, 31): Angle.DEG_0})
        with self.assertRaises(ValueError):
            bad_optimizer.add_user_constraints(locks={(4, 39): Angle.DEG_0})


    class TestHardSymmetry(unittest.TestCase):
        """Regression: DISTRIBUTED must honor hard geometric symmetry."""

        @classmethod
        def setUpClass(cls):
            hard = RuleConfig(enabled=True, is_hard=True)
            cls.optimizer = CompositeOptimizer(
                [40, 32, 24], strategy=DropStrategy.DISTRIBUTED
            )
            cls.optimizer.add_rules(
                symmetry=hard,
                balance=hard,
                covering=True,
                continuity=True,
                blending=False,
                ten_percent_rule=False,
                contiguity=False,
                disorientation=False,
                staggering=False,
                center_drop=False,
                damtol=False,
            )
            cls.solve_success = cls.optimizer.solve(time_limit=30.0)
            cls.matrix = cls.optimizer.solution_matrix
            cls.validator = cls.optimizer.validate(
                verbose=False, enforce_disorientation=False
            )

        def test_solver_status(self):
            self.assertTrue(self.solve_success, "Solver should find a symmetric solution")
            self.assertIn(
                self.optimizer.solve_status, ["OPTIMAL", "FEASIBLE"], "Status must be valid"
            )

        def test_validator_symmetry(self):
            result = self.validator.results["CHECK_SYMMETRY_ROBUST"]
            self.assertTrue(result.passed, "Validator symmetry check must pass")

        def test_geometric_palindrome(self):
            width = self.optimizer.max_plies
            for panel_idx in range(self.optimizer.n_panels):
                row = list(self.matrix[panel_idx, :width])
                self.assertEqual(row, list(reversed(row)), f"Panel {panel_idx} must be palindromic")


    class TestUserIsGodDisorientation(unittest.TestCase):
        """Soft constraints: user-forced disorientation should not be infeasible."""

        @classmethod
        def setUpClass(cls):
            cls.optimizer = CompositeStackingGenerator(
                [20], strategy=DropStrategy.DISTRIBUTED
            )
            cls.optimizer.add_user_constraints(
                locks={(0, 10): Angle.DEG_0, (0, 11): Angle.DEG_90}
            )
            cls.optimizer.add_rules(
                symmetry=False,
                balance=False,
                covering=True,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=False,
                disorientation=True,
                staggering=False,
                center_drop=False,
            )
            cls.solve_success = cls.optimizer.solve(time_limit=10.0)
            cls.matrix = cls.optimizer.solution_matrix
            cls.validator = cls.optimizer.validate(
                verbose=False, enforce_disorientation=True
            )

        def test_solution_is_feasible(self):
            self.assertTrue(self.solve_success)
            self.assertIn(self.optimizer.solve_status, ["OPTIMAL", "FEASIBLE"])

        def test_locks_and_disorientation_flag(self):
            self.assertEqual(self.matrix[0, 10], Angle.DEG_0)
            self.assertEqual(self.matrix[0, 11], Angle.DEG_90)
            disor_result = self.validator.results["CHECK_DISORIENTATION"]
            self.assertFalse(disor_result.passed, "Validator should flag disorientation")
            self.assertGreater(len(disor_result.failures), 0)


    class TestDropStrategyPhysics(unittest.TestCase):
        """Physics-aware distributed strategy checks."""

        @classmethod
        def setUpClass(cls):
            cls.optimizer = CompositeOptimizer(
                [40, 32, 24], strategy=DropStrategy.DISTRIBUTED
            )
            cls.optimizer.add_rules(
                symmetry=True,
                balance=True,
                covering=True,
                continuity=True,
                blending=False,
                ten_percent_rule=True,
                contiguity=False,
                disorientation=False,
                staggering=True,
                center_drop=True,
            )
            cls.solve_success = cls.optimizer.solve(time_limit=30.0)
            cls.matrix = cls.optimizer.solution_matrix

        def test_drop_spacing_and_surfaces(self):
            self.assertTrue(self.solve_success)
            for p in range(1, self.optimizer.n_panels):
                drops = self.optimizer.get_drops_at_interface(p)
                if len(drops) >= 2:
                    for i in range(len(drops) - 1):
                        self.assertGreaterEqual(
                            drops[i + 1] - drops[i], 2, "Drop spacing must be >= 2"
                        )
                self.assertNotIn(0, drops, "No drops allowed at surface index 0")

        def test_zero_degree_preservation(self):
            count0_p0 = count_angle(self.matrix, 0, Angle.DEG_0)
            count0_p1 = count_angle(self.matrix, 1, Angle.DEG_0)
            self.assertEqual(
                count0_p0,
                count0_p1,
                "0° plies should be preserved across the first drop interface",
            )


    class TestPerformanceBenchmark(unittest.TestCase):
        """Ensure the engine returns within the benchmark window."""

        def test_execution_time_under_ten_seconds(self):
            thicknesses = [80 - 4 * i for i in range(10)]
            optimizer = CompositeOptimizer(
                thicknesses, strategy=DropStrategy.DISTRIBUTED
            )
            optimizer.add_rules(
                symmetry=False,
                balance=False,
                covering=False,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=False,
                disorientation=False,
                staggering=False,
                center_drop=False,
            )
            start = time.perf_counter()
            optimizer.solve(time_limit=8.0)
            elapsed = time.perf_counter() - start
            self.assertLess(
                elapsed, 10.0, f"Execution time must be under 10s (was {elapsed:.2f}s)"
            )


    class TestGlobalIndexValidity(unittest.TestCase):
        """Global indexing should reject locks that sit in mandated drop zones."""

        def test_invalid_lock_raises(self):
            optimizer = CompositeOptimizer([40, 20])
            with self.assertRaises(ValueError):
                optimizer.add_user_constraints(locks={(1, 35): Angle.DEG_0})
            # A valid lock on the boundary should succeed
            optimizer.add_user_constraints(locks={(1, 19): Angle.DEG_90})
else:

    class MissingDependency(unittest.TestCase):
        def test_ortools_missing(self):
            self.skipTest(f"ortools/composite_optimizer unavailable: {IMPORT_ERROR}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
