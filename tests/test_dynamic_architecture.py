import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import unittest
import numpy as np

try:
    from composite_optimizer import (
        CompositeOptimizer,
        RuleConfig,
        PenaltyWeights,
        Angle,
    )
    ORTOOLS_AVAILABLE = True
    IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - advisory guard
    CompositeOptimizer = None
    RuleConfig = None
    PenaltyWeights = None
    Angle = None
    ORTOOLS_AVAILABLE = False
    IMPORT_ERROR = exc


if ORTOOLS_AVAILABLE:

    class TestDynamicArchitecture(unittest.TestCase):
        def test_symmetry_hard_infeasible(self):
            thickness = 4
            optimizer = CompositeOptimizer([thickness])
            optimizer.add_user_constraints(
                locks={
                    (0, 0): Angle.DEG_45,
                    (0, thickness - 1): Angle.DEG_0,
                }
            )
            optimizer.add_rules(
                symmetry=RuleConfig(
                    enabled=True, is_hard=True, weight=PenaltyWeights.SYMMETRY
                ),
                balance=False,
                covering=True,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=False,
                disorientation=False,
                staggering=False,
                center_drop=False,
            )

            success = optimizer.solve(time_limit=5.0)
            self.assertFalse(success, "Hard symmetry + conflicting locks must be infeasible")
            self.assertEqual(optimizer.solve_status, "INFEASIBLE")

        def test_symmetry_soft_penalized(self):
            thickness = 4
            optimizer = CompositeOptimizer([thickness])
            locks = {
                (0, 0): Angle.DEG_45,
                (0, thickness - 1): Angle.DEG_0,
            }
            optimizer.add_user_constraints(locks=locks)
            optimizer.add_rules(
                symmetry=RuleConfig(enabled=True, is_hard=False, weight=1000),
                balance=False,
                covering=True,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=False,
                disorientation=False,
                staggering=False,
                center_drop=False,
            )

            success = optimizer.solve(time_limit=5.0)
            self.assertTrue(success, "Soft symmetry should allow a penalized solution")
            self.assertEqual(optimizer.solve_status, "OPTIMAL")
            self.assertGreaterEqual(optimizer.penalty_breakdown.get("Symmetry", 0), 1000)

            report = optimizer.validate(verbose=False, enforce_disorientation=False)
            symmetry_result = report.results["CHECK_SYMMETRY_ROBUST"]
            self.assertFalse(symmetry_result.passed, "Validator should flag asymmetry")
            self.assertTrue(
                any("Asymmetry" in failure.message for failure in symmetry_result.failures),
                "Validator must report an asymmetry failure",
            )

        def test_ten_percent_rule_disabled_allows_violation(self):
            thickness = 10
            optimizer = CompositeOptimizer([thickness])
            locks = {(0, i): Angle.DEG_0 for i in range(thickness // 2)}
            locks.update({(0, i): Angle.DEG_90 for i in range(thickness // 2, thickness)})
            optimizer.add_user_constraints(locks=locks)
            optimizer.add_rules(
                symmetry=False,
                balance=False,
                covering=True,
                continuity=False,
                blending=False,
                ten_percent_rule=RuleConfig(enabled=False),
                contiguity=False,
                disorientation=False,
                staggering=False,
                center_drop=False,
            )

            success = optimizer.solve(time_limit=5.0)
            self.assertTrue(success, "Solver should still find a solution with 10% disabled")
            self.assertIn(optimizer.solve_status, ["OPTIMAL", "FEASIBLE"])

            row = optimizer.solution_matrix[0, :thickness]
            self.assertEqual(int(np.sum(row == Angle.DEG_45)), 0)
            self.assertEqual(int(np.sum(row == Angle.DEG_M45)), 0)
            self.assertEqual(
                optimizer.penalty_breakdown.get("TenPercent", 0),
                0,
                "Ten percent penalties should not be applied when disabled",
            )


else:

    class MissingDependency(unittest.TestCase):
        def test_ortools_missing(self):
            self.skipTest(f"ortools/composite_optimizer unavailable: {IMPORT_ERROR}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
