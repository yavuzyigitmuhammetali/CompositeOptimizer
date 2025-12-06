import sys
import time
from pathlib import Path
import unittest

sys.path.append(str(Path(__file__).resolve().parent.parent))

try:
    from composite_optimizer import CompositeOptimizer, RuleConfig, PenaltyWeights, Angle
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

    OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"
    OUTPUT_DIR.mkdir(exist_ok=True)

    class TestDamtolRule(unittest.TestCase):
        def test_damtol_hard_infeasible(self):
            optimizer = CompositeOptimizer([4])
            optimizer.add_user_constraints(locks={(0, 0): Angle.DEG_0})
            optimizer.add_rules(
                symmetry=False,
                balance=False,
                covering=True,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=False,
                disorientation=False,
                damtol=RuleConfig(enabled=True, is_hard=True),
                staggering=False,
                center_drop=False,
            )

            success = optimizer.solve(time_limit=5.0)
            self.assertFalse(success, "Hard damtol should reject 0° on the surface")
            self.assertEqual(optimizer.solve_status, "INFEASIBLE")

        def test_damtol_soft_penalized(self):
            optimizer = CompositeOptimizer([4])
            optimizer.add_user_constraints(locks={(0, 0): Angle.DEG_0})
            optimizer.add_rules(
                symmetry=False,
                balance=False,
                covering=True,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=False,
                disorientation=False,
                damtol=RuleConfig(enabled=True, is_hard=False, weight=1000),
                staggering=False,
                center_drop=False,
            )

            success = optimizer.solve(time_limit=5.0)
            self.assertTrue(success, "Soft damtol should allow a penalized solution")
            self.assertEqual(optimizer.solve_status, "OPTIMAL")
            self.assertGreaterEqual(optimizer.penalty_breakdown.get("Damtol", 0), 1000)
        
        def test_damtol_export_visual_check(self):
            thickness = 20
            optimizer = CompositeOptimizer([thickness])
            optimizer.add_rules(
                symmetry=False,
                balance=False,
                covering=True,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=False,
                disorientation=False,
                damtol=RuleConfig(enabled=True, is_hard=True),
                staggering=False,
                center_drop=False,
            )
            success = optimizer.solve(time_limit=10.0)
            self.assertTrue(success, "Damtol hard scenario should solve without 0° on surfaces")
            self.assertEqual(optimizer.solve_status, "OPTIMAL")
            matrix = optimizer.solution_matrix
            self.assertIsNotNone(matrix)
            self.assertNotEqual(matrix[0, 0], Angle.DEG_0)
            self.assertNotEqual(matrix[0, thickness - 1], Angle.DEG_0)
            
            export_path = OUTPUT_DIR / "v7_damtol_check.xlsx"
            exported = optimizer.export_to_excel(str(export_path))
            self.assertTrue(exported)
            self.assertTrue(export_path.exists(), "Damtol visual check export should exist")

    class TestContiguityDualEngine(unittest.TestCase):
        def _assert_contiguity_respected(self, optimizer, max_consec: int) -> None:
            matrix = optimizer.solution_matrix
            self.assertIsNotNone(matrix)
            thickness = optimizer.panel_thicknesses[0]
            consec = 1
            for idx in range(1, thickness):
                curr = matrix[0, idx]
                prev = matrix[0, idx - 1]
                if curr == prev and curr != Angle.DROP:
                    consec += 1
                    self.assertLessEqual(consec, max_consec)
                else:
                    consec = 1

        def test_automaton_vs_window_timing(self):
            thickness = 100
            time_limit = 5.0
            max_consec = 3

            hard_optimizer = CompositeOptimizer([thickness])
            hard_optimizer.config.num_workers = 1
            hard_optimizer.add_rules(
                symmetry=False,
                balance=False,
                covering=False,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=RuleConfig(enabled=True, is_hard=True),
                disorientation=False,
                damtol=RuleConfig(enabled=False),
                staggering=False,
                center_drop=False,
            )
            start = time.perf_counter()
            hard_success = hard_optimizer.solve(time_limit=time_limit)
            hard_time = time.perf_counter() - start

            soft_optimizer = CompositeOptimizer([thickness])
            soft_optimizer.config.num_workers = 1
            soft_optimizer.add_rules(
                symmetry=False,
                balance=False,
                covering=False,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=RuleConfig(enabled=True, is_hard=False, weight=PenaltyWeights.CONTIGUITY),
                disorientation=False,
                damtol=RuleConfig(enabled=False),
                staggering=False,
                center_drop=False,
            )
            start = time.perf_counter()
            soft_success = soft_optimizer.solve(time_limit=time_limit)
            soft_time = time.perf_counter() - start

            self.assertTrue(hard_success)
            self.assertTrue(soft_success)
            self.assertIn(hard_optimizer.solve_status, ["OPTIMAL", "FEASIBLE"])
            self.assertIn(soft_optimizer.solve_status, ["OPTIMAL", "FEASIBLE"])

            # Hard (automaton) should be at least as fast as the soft windowed model
            self.assertLessEqual(hard_time, soft_time + 0.2)

            self._assert_contiguity_respected(hard_optimizer, max_consec)
            self._assert_contiguity_respected(soft_optimizer, max_consec)
        
        def test_automaton_export_visual_check(self):
            thickness = 50
            max_consec = 3
            optimizer = CompositeOptimizer([thickness])
            optimizer.add_rules(
                symmetry=False,
                balance=False,
                covering=False,
                continuity=False,
                blending=False,
                ten_percent_rule=False,
                contiguity=RuleConfig(enabled=True, is_hard=True),
                disorientation=False,
                damtol=RuleConfig(enabled=False),
                staggering=False,
                center_drop=False,
            )
            success = optimizer.solve(time_limit=10.0)
            self.assertTrue(success)
            self.assertIn(optimizer.solve_status, ["OPTIMAL", "FEASIBLE"])
            self._assert_contiguity_respected(optimizer, max_consec)
            
            export_path = OUTPUT_DIR / "v7_automaton_check.xlsx"
            exported = optimizer.export_to_excel(str(export_path))
            self.assertTrue(exported)
            self.assertTrue(export_path.exists(), "Automaton visual check export should exist")


else:

    class MissingDependency(unittest.TestCase):
        def test_ortools_missing(self):
            self.skipTest(f"ortools/composite_optimizer unavailable: {IMPORT_ERROR}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
