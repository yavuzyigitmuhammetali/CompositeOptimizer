import unittest

import pytest

pytestmark = pytest.mark.unit


class TestScoringEvaluator(unittest.TestCase):
    def test_scoring_ok_no_preferred_avoid(self):
        from sst_scoring import score_sst

        ok = [["+45"], ["-45"]]
        m_ok = score_sst(ok, T=[2], band_k=1)
        self.assertEqual(m_ok.total_0_90, 0)
        self.assertEqual(m_ok.coupling_good, 2)
        self.assertEqual(m_ok.coupling_bad, 0)

        not_preferred = [["+45"], ["0"]]
        m_np = score_sst(not_preferred, T=[2], band_k=1)
        self.assertEqual(m_np.total_0_90, 0)
        self.assertEqual(m_np.coupling_good, 0)
        self.assertEqual(m_np.coupling_bad, 1)

        avoid = [["0"], ["90"]]
        m_avoid = score_sst(avoid, T=[2], band_k=1)
        self.assertEqual(m_avoid.total_0_90, 1)
        self.assertEqual(m_avoid.coupling_bad, 0)

    def test_scoring_coupling_pairing_semantics(self):
        from sst_scoring import score_sst

        good = [["+45"], ["-45"], ["0"], ["0"]]
        bad = [["+45"], ["0"], ["-45"], ["0"]]
        neutral = [["0"], ["0"], ["90"], ["90"]]
        m_good = score_sst(good, band_k=None)
        m_bad = score_sst(bad, band_k=None)
        m_neutral = score_sst(neutral, band_k=None)
        self.assertEqual(m_good.coupling_bad, 0)
        self.assertGreaterEqual(m_bad.coupling_bad, 1)
        self.assertEqual(m_neutral.coupling_bad, 0)

    def test_scoring_interlaminar_sanity(self):
        from sst_scoring import score_sst

        grid = [
            ["0", "0"],
            ["DROP", "90"],
            ["90", "DROP"],
            ["+45", "+45"],
            ["-45", "-45"],
            ["0", "0"],
        ]
        metrics = score_sst(grid, band_k=2)
        self.assertEqual(metrics.total_0_90, 2)
        self.assertEqual(metrics.inband_0_90, 1)
        self.assertNotEqual(metrics.total_0_90, metrics.inband_0_90)
        self.assertEqual(len(metrics.adjacency_pairs_total), 8)
        self.assertEqual(len(metrics.adjacency_pairs_inband), 3)

    def test_scoring_interlaminar_zero(self):
        from sst_scoring import score_sst

        grid = [
            ["0"],
            ["+45"],
            ["90"],
            ["+45"],
            ["0"],
            ["-45"],
        ]
        metrics = score_sst(grid, band_k=2)
        self.assertEqual(metrics.total_0_90, 0)
        self.assertEqual(metrics.inband_0_90, 0)
        self.assertEqual(len(metrics.adjacency_pairs_total), 5)
        self.assertEqual(len(metrics.adjacency_pairs_inband), 2)

    def test_scoring_same_angle_adjacency(self):
        from sst_scoring import score_sst

        grid = [
            ["90"],
            ["90"],
            ["90"],
        ]
        metrics = score_sst(grid, band_k=None, same_angle_weight=5)
        self.assertEqual(metrics.same_angle_adj_total, 4)
        self.assertEqual(metrics.same_angle_adj_inband, 4)
        self.assertEqual(metrics.same_angle_adj_penalty, 20)

    def test_scoring_same_angle_ordering(self):
        from sst_scoring import score_sst

        grid_a = [
            ["90"],
            ["90"],
            ["90"],
            ["+45"],
            ["90"],
            ["+45"],
            ["0"],
        ]
        grid_b = [
            ["90"],
            ["90"],
            ["+45"],
            ["90"],
            ["90"],
            ["+45"],
            ["0"],
        ]
        metrics_a = score_sst(grid_a, band_k=None)
        metrics_b = score_sst(grid_b, band_k=None)
        self.assertEqual(metrics_a.same_angle_adj_total, 4)
        self.assertEqual(metrics_b.same_angle_adj_total, 2)
        self.assertLess(metrics_b.same_angle_adj_total, metrics_a.same_angle_adj_total)

    def test_scoring_same_angle_run_length_sanity(self):
        from sst_scoring import score_sst

        grid_2 = [["90"], ["90"]]
        grid_3 = [["90"], ["90"], ["90"]]
        grid_two_runs = [["90"], ["90"], ["+45"], ["90"], ["90"]]
        metrics_2 = score_sst(grid_2, band_k=None)
        metrics_3 = score_sst(grid_3, band_k=None)
        metrics_two_runs = score_sst(grid_two_runs, band_k=None)
        self.assertEqual(metrics_2.same_angle_adj_total, 1)
        self.assertEqual(metrics_3.same_angle_adj_total, 4)
        self.assertEqual(metrics_two_runs.same_angle_adj_total, 2)

    def test_scoring_same_angle_drop_aware(self):
        from sst_scoring import score_sst

        grid_skip = [["90"], ["DROP"], ["90"]]
        grid_reset = [["90"], ["DROP"], ["+45"], ["+45"]]
        metrics_skip = score_sst(grid_skip, band_k=None)
        metrics_reset = score_sst(grid_reset, band_k=None)
        self.assertEqual(metrics_skip.same_angle_adj_total, 1)
        self.assertEqual(metrics_reset.same_angle_adj_total, 1)

    def test_scoring_dropoff_excess(self):
        from sst_scoring import score_sst

        grid = [["0", "0"], ["0", "0"], ["0", "DROP"]]
        metrics = score_sst(grid, T=[3, 2], drop_window=3, drop_k=0)
        self.assertEqual(metrics.drop_event_excess, 1)

    def test_scoring_orientation_violations(self):
        from sst_scoring import orientation_percentage_violations

        grid = [["0"], ["0"], ["0"], ["0"]]
        violations = orientation_percentage_violations(
            grid, [4], min_pct=0.25, max_pct=0.6, special_max_pct={"0": 0.5}
        )
        self.assertTrue(violations)

    def test_solver_scoring_consistency_fixed_grid(self):
        from sst_scoring import score_sst
        from sst_cp_sat import (
            CouplingRule,
            DropOffUniformRule,
            ExternalPliesRule,
            InterlaminarShearRule,
            RegularDistributionRule,
            RuleConfig,
            SameAngleAdjacencyRule,
            SSTProblem,
        )

        grid = [
            ["+45", "+45"],
            ["-45", "-45"],
            ["0", "DROP"],
            ["0", "DROP"],
        ]
        T = [4, 2]
        rules = [
            ExternalPliesRule(RuleConfig(mode="SOFT", weight=1)),
            DropOffUniformRule(
                RuleConfig(mode="SOFT", weight=1, params={"window": 3, "k": 0})
            ),
            CouplingRule(RuleConfig(mode="SOFT", weight=1)),
            InterlaminarShearRule(RuleConfig(mode="SOFT", weight=1)),
            RegularDistributionRule(RuleConfig(mode="SOFT", weight=1)),
            SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=5)),
        ]
        targets = [
            {"0": 2, "90": 0, "+45": 1, "-45": 1},
            {"0": 0, "90": 0, "+45": 1, "-45": 1},
        ]
        problem = SSTProblem(T=T, targets=targets, rules=rules)
        sol = problem.solve(
            stage="polish",
            fixed_grid=grid,
            adjacency_band_k=None,
            explain_infeasibility=False,
        )
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        metrics = score_sst(
            grid,
            T=T,
            band_k=None,
            drop_window=3,
            drop_k=0,
            reg_weight=1,
            same_angle_weight=5,
        )
        report = sol.rule_report
        self.assertEqual(report["InterlaminarShear"]["count"], metrics.total_0_90)
        self.assertEqual(report["Coupling"]["count"], metrics.coupling_bad)
        self.assertEqual(report["ExternalPlies"]["count"], metrics.external_violations)
        self.assertEqual(report["DropOffUniform"]["count"], metrics.drop_event_excess)
        self.assertEqual(report["RegularDistribution"]["penalty"], metrics.reg_penalty)
        self.assertEqual(
            report["SameAngleAdjacency"]["count"], metrics.same_angle_adj_total
        )
        self.assertEqual(
            report["SameAngleAdjacency"]["penalty"], metrics.same_angle_adj_penalty
        )
