import time
import unittest
import itertools

import pytest

from sst_cp_sat import (
    BalanceRule,
    CouplingRule,
    DropOffUniformRule,
    InterlaminarShearRule,
    RegularDistributionRule,
    RuleConfig,
    SameAngleAdjacencyRule,
    SSTProblem,
    SymmetryRule,
    run_benchmarks,
    validate_solution,
)

pytestmark = pytest.mark.integration


class TestSST(unittest.TestCase):
    def test_conflicting_locks_infeasible(self):
        targets = [{"0": 1, "90": 0, "+45": 0, "-45": 0}]
        problem = SSTProblem(T=[1], locks={(0, 0): "DROP"}, targets=targets)
        sol = problem.solve(time_limit_s=0.2)
        self.assertEqual(sol.status, "INFEASIBLE")

    def test_targets_and_monotonicity(self):
        targets = [
            {"0": 1, "90": 1, "+45": 1, "-45": 0},
            {"0": 1, "90": 1, "+45": 0, "-45": 0},
        ]
        problem = SSTProblem(T=[3, 2], targets=targets)
        sol = problem.solve(time_limit_s=0.3)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        grid = sol.grid
        self.assertEqual(len(grid), 3)
        self.assertEqual(validate_solution([3, 2], grid, targets=targets), [])

        def counts_for_panel(panel):
            counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
            for r in range(len(grid)):
                val = grid[r][panel]
                if val != "DROP":
                    counts[val] += 1
            return counts

        counts0 = counts_for_panel(0)
        counts1 = counts_for_panel(1)
        self.assertEqual(counts0["0"], 1)
        self.assertEqual(counts0["90"], 1)
        self.assertEqual(counts0["+45"], 1)
        self.assertEqual(counts1["0"], 1)
        self.assertEqual(counts1["90"], 1)
        for r in range(len(grid)):
            if grid[r][1] != "DROP":
                self.assertNotEqual(grid[r][0], "DROP")

    def test_interlaminar_penalty(self):
        rule = InterlaminarShearRule(RuleConfig(mode="SOFT", weight=5))
        bad = SSTProblem(
            T=[2],
            locks={(0, 0): "0", (1, 0): "90"},
            targets=[{"0": 1, "90": 1, "+45": 0, "-45": 0}],
            rules=[rule],
        ).solve(time_limit_s=0.3)
        good = SSTProblem(
            T=[2],
            locks={(0, 0): "0", (1, 0): "+45"},
            targets=[{"0": 1, "90": 0, "+45": 1, "-45": 0}],
            rules=[rule],
        ).solve(time_limit_s=0.3)
        self.assertEqual(
            validate_solution(
                [2],
                bad.grid,
                locks={(0, 0): "0", (1, 0): "90"},
                targets=[{"0": 1, "90": 1, "+45": 0, "-45": 0}],
            ),
            [],
        )
        self.assertEqual(
            validate_solution(
                [2],
                good.grid,
                locks={(0, 0): "0", (1, 0): "+45"},
                targets=[{"0": 1, "90": 0, "+45": 1, "-45": 0}],
            ),
            [],
        )
        self.assertGreater(bad.rule_report["InterlaminarShear"]["penalty"], 0)
        self.assertEqual(good.rule_report["InterlaminarShear"]["penalty"], 0)

    def test_interlaminar_across_drop_gap(self):
        rule = InterlaminarShearRule(RuleConfig(mode="SOFT", weight=2))
        locks = {
            (0, 1): "0",
            (1, 1): "DROP",
            (2, 1): "DROP",
            (3, 1): "90",
        }
        targets = [
            {"0": 2, "90": 2, "+45": 0, "-45": 0},
            {"0": 1, "90": 1, "+45": 0, "-45": 0},
        ]
        problem = SSTProblem(T=[4, 2], locks=locks, targets=targets, rules=[rule])
        sol = problem.solve(time_limit_s=0.3)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        errors = validate_solution(
            [4, 2],
            sol.grid,
            locks=locks,
            targets=targets,
            expected_rule_counts={
                "InterlaminarShear": sol.rule_report["InterlaminarShear"]["count"]
            },
        )
        self.assertEqual(errors, [])
        self.assertGreater(sol.rule_report["InterlaminarShear"]["count"], 0)

    def test_coupling_across_drop_gap(self):
        rule = CouplingRule(RuleConfig(mode="SOFT", weight=2))
        locks = {
            (0, 1): "+45",
            (1, 1): "DROP",
            (2, 1): "DROP",
            (3, 1): "+45",
        }
        targets = [
            {"0": 0, "90": 0, "+45": 2, "-45": 2},
            {"0": 0, "90": 0, "+45": 2, "-45": 0},
        ]
        problem = SSTProblem(T=[4, 2], locks=locks, targets=targets, rules=[rule])
        sol = problem.solve(time_limit_s=0.3)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        errors = validate_solution(
            [4, 2],
            sol.grid,
            locks=locks,
            targets=targets,
            expected_rule_counts={"Coupling": sol.rule_report["Coupling"]["count"]},
        )
        self.assertEqual(errors, [])
        self.assertGreater(sol.rule_report["Coupling"]["count"], 0)

    def test_coupling_pairs_across_drop_gap(self):
        rule = CouplingRule(RuleConfig(mode="SOFT", weight=2))
        targets = [
            {"0": 0, "90": 0, "+45": 2, "-45": 2},
            {"0": 0, "90": 0, "+45": 1, "-45": 1},
        ]
        grid = [
            ["+45", "+45"],
            ["-45", "DROP"],
            ["+45", "DROP"],
            ["-45", "-45"],
        ]
        problem = SSTProblem(T=[4, 2], targets=targets, rules=[rule])
        sol = problem.solve(time_limit_s=0.3, fixed_grid=grid, adjacency_band_k=None)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        errors = validate_solution(
            [4, 2],
            sol.grid,
            targets=targets,
            expected_rule_counts={"Coupling": sol.rule_report["Coupling"]["count"]},
        )
        self.assertEqual(errors, [])
        self.assertEqual(sol.rule_report["Coupling"]["count"], 0)

    def test_same_angle_adjacency_improves_spread(self):
        from sst_scoring import score_sst

        rule = SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=10))
        targets = [{"0": 2, "90": 2}]
        problem = SSTProblem(
            T=[4],
            targets=targets,
            rules=[rule],
            num_search_workers=1,
            random_seed=1,
        )
        sol = problem.solve(stage="polish", time_limit_s=1.0)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(validate_solution([4], sol.grid, targets=targets), [])

        worse_grid = [["0"], ["0"], ["90"], ["90"]]
        worse = score_sst(worse_grid, band_k=None, same_angle_weight=10)
        best = score_sst(sol.grid, band_k=None, same_angle_weight=10)
        self.assertLess(best.same_angle_adj_total, worse.same_angle_adj_total)
        self.assertEqual(
            sol.rule_report["SameAngleAdjacency"]["count"],
            best.same_angle_adj_total,
        )

    def test_lexi_same_angle_minimizes_count(self):
        from sst_scoring import score_sst

        rules = [
            InterlaminarShearRule(RuleConfig(mode="SOFT", weight=1)),
            SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1)),
        ]
        targets = [{"+45": 2, "-45": 2}]
        problem = SSTProblem(
            T=[4],
            targets=targets,
            rules=rules,
            num_search_workers=1,
            random_seed=1,
        )
        sol = problem.solve_staged(
            time_limits={"feasible": 0.1, "optimize_core": 0.2, "polish": 0.5},
            adjacency_band_k=None,
        )
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))

        metrics_sol = score_sst(sol.grid, band_k=None)
        angles = ["+45", "+45", "-45", "-45"]
        min_count = None
        for perm in set(itertools.permutations(angles)):
            grid = [[val] for val in perm]
            metrics = score_sst(grid, band_k=None)
            if min_count is None or metrics.same_angle_adj_total < min_count:
                min_count = metrics.same_angle_adj_total
        self.assertEqual(metrics_sol.same_angle_adj_total, min_count)

    def test_half_laminate_symmetry_matches_full(self):
        locks = {(0, 0): "+45", (1, 0): "0", (2, 0): "90"}
        rules = [SymmetryRule(RuleConfig(mode="HARD"))]
        targets = [{"0": 2, "90": 2, "+45": 2, "-45": 0}]
        half = SSTProblem(
            T=[6], locks=locks, targets=targets, rules=rules, use_half_laminate=True
        )
        full = SSTProblem(
            T=[6], locks=locks, targets=targets, rules=rules, use_half_laminate=False
        )
        sol_half = half.solve(time_limit_s=0.5)
        sol_full = full.solve(time_limit_s=0.5)
        self.assertIn(sol_half.status, ("OPTIMAL", "FEASIBLE"))
        self.assertIn(sol_full.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(sol_half.grid, sol_full.grid)
        self.assertEqual(
            validate_solution([6], sol_half.grid, locks=locks, targets=targets), []
        )
        for r in range(6):
            self.assertEqual(sol_half.grid[r][0], sol_half.grid[5 - r][0])

    def test_half_laminate_soft_penalties_equivalent(self):
        locks = {
            (0, 0): "+45",
            (1, 0): "0",
            (2, 0): "0",
            (3, 0): "+45",
            (0, 1): "+45",
            (1, 1): "DROP",
            (2, 1): "DROP",
            (3, 1): "+45",
        }
        rules = [
            SymmetryRule(RuleConfig(mode="HARD")),
            RegularDistributionRule(RuleConfig(mode="SOFT", weight=1)),
            DropOffUniformRule(
                RuleConfig(mode="SOFT", weight=1, params={"window": 2, "k": 0})
            ),
        ]
        targets = [
            {"0": 2, "90": 0, "+45": 2, "-45": 0},
            {"0": 0, "90": 0, "+45": 2, "-45": 0},
        ]
        full = SSTProblem(
            T=[4, 2],
            locks=locks,
            targets=targets,
            rules=rules,
            use_half_laminate=False,
        )
        half = SSTProblem(
            T=[4, 2],
            locks=locks,
            targets=targets,
            rules=rules,
            use_half_laminate=True,
        )
        sol_full = full.solve(stage="polish", time_limit_s=0.5)
        sol_half = half.solve(stage="polish", time_limit_s=0.5)
        self.assertIn(sol_full.status, ("OPTIMAL", "FEASIBLE"))
        self.assertIn(sol_half.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(sol_full.grid, sol_half.grid)
        self.assertEqual(sol_full.objective_value, sol_half.objective_value)
        self.assertEqual(
            sol_full.rule_report["RegularDistribution"],
            sol_half.rule_report["RegularDistribution"],
        )
        self.assertEqual(
            sol_full.rule_report["DropOffUniform"],
            sol_half.rule_report["DropOffUniform"],
        )

    def test_hard_symmetry_odd_midplane_angle(self):
        rules = [SymmetryRule(RuleConfig(mode="HARD"))]
        targets = [
            {"0": 2, "90": 3, "+45": 0, "-45": 0},
            {"0": 2, "90": 2, "+45": 0, "-45": 0},
        ]
        problem = SSTProblem(
            T=[5, 4],
            targets=targets,
            rules=rules,
            num_search_workers=1,
            random_seed=4,
        )
        sol = problem.solve(time_limit_s=0.3)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(validate_solution([5, 4], sol.grid, targets=targets), [])
        self.assertEqual(sol.grid[2][0], "90")

    def test_staged_solve_improves_objective(self):
        rules = [BalanceRule(RuleConfig(mode="SOFT", weight=3))]
        targets = [{"0": 2, "90": 0, "+45": 1, "-45": 1}]
        problem = SSTProblem(T=[4], targets=targets, rules=rules)
        sol = problem.solve_staged()
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        core_obj = sol.notes.get("stage_optimize_core_objective")
        polish_obj = sol.notes.get("stage_polish_objective")
        self.assertIsNotNone(core_obj)
        self.assertIsNotNone(polish_obj)
        self.assertLessEqual(polish_obj, core_obj)

    @pytest.mark.slow
    def test_benchmark_smoke(self):
        start = time.perf_counter()
        results = run_benchmarks(short=True, verbose=False)
        elapsed = time.perf_counter() - start
        self.assertTrue(results)
        self.assertLess(elapsed, 5.0)

    def test_dropoff_uniform_events_not_panel_drops(self):
        rule = DropOffUniformRule(
            RuleConfig(mode="SOFT", weight=1, params={"window": 3, "k": 0})
        )
        locks = {
            (0, 0): "0",
            (1, 0): "0",
            (2, 0): "0",
            (0, 1): "0",
            (1, 1): "0",
            (2, 1): "DROP",
            (0, 2): "0",
            (1, 2): "DROP",
            (2, 2): "DROP",
        }
        targets = [
            {"0": 3, "90": 0, "+45": 0, "-45": 0},
            {"0": 2, "90": 0, "+45": 0, "-45": 0},
            {"0": 1, "90": 0, "+45": 0, "-45": 0},
        ]
        problem = SSTProblem(T=[3, 2, 1], locks=locks, targets=targets, rules=[rule])
        sol = problem.solve(time_limit_s=0.3)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(sol.rule_report["DropOffUniform"]["count"], 2)
