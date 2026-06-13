import unittest

import pytest

from sst_cp_sat import (
    ANGLE_STRINGS,
    BalanceRule,
    RuleConfig,
    SSTProblem,
    validate_solution,
)

pytestmark = pytest.mark.integration


class TestAcceptanceScenarios(unittest.TestCase):
    def test_acceptance_s1_locked_and_targets(self):
        locks = {(0, 0): "+45", (1, 0): "-45"}
        targets = [{"+45": 8, "-45": 8, "0": 0, "90": 0}]
        problem = SSTProblem(T=[16], locks=locks, targets=targets)
        sol = problem.solve(time_limit_s=0.3)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(
            validate_solution([16], sol.grid, locks=locks, targets=targets), []
        )
        self.assertEqual(sol.grid[0][0], "+45")
        self.assertEqual(sol.grid[1][0], "-45")
        counts = {angle: 0 for angle in ANGLE_STRINGS}
        for r in range(len(sol.grid)):
            val = sol.grid[r][0]
            if val != "DROP":
                counts[val] += 1
        self.assertEqual(counts["+45"], 8)
        self.assertEqual(counts["-45"], 8)

    def test_acceptance_s2_targets_only(self):
        targets = [{"0": 6, "90": 2, "+45": 2, "-45": 2}]
        problem = SSTProblem(T=[12], targets=targets)
        sol = problem.solve(time_limit_s=0.3)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(validate_solution([12], sol.grid, targets=targets), [])
        counts = {angle: 0 for angle in ANGLE_STRINGS}
        for r in range(len(sol.grid)):
            val = sol.grid[r][0]
            if val != "DROP":
                counts[val] += 1
        self.assertEqual(counts["0"], 6)
        self.assertEqual(counts["90"], 2)
        self.assertEqual(counts["+45"], 2)
        self.assertEqual(counts["-45"], 2)

    def test_acceptance_s3_single_lock(self):
        locks = {(6, 0): "90"}
        targets = [{"0": 4, "90": 2, "+45": 2, "-45": 2}]
        problem = SSTProblem(T=[10], locks=locks, targets=targets)
        sol = problem.solve(time_limit_s=0.3)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(
            validate_solution([10], sol.grid, locks=locks, targets=targets), []
        )
        self.assertEqual(sol.grid[6][0], "90")

    def test_acceptance_s4_no_locks_no_targets(self):
        rule = BalanceRule(RuleConfig(mode="SOFT", weight=3))
        targets = [{"0": 2, "90": 2, "+45": 1, "-45": 1}]
        problem = SSTProblem(T=[6], targets=targets, rules=[rule])
        sol = problem.solve(time_limit_s=0.3)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(validate_solution([6], sol.grid, targets=targets), [])
        self.assertIn("Balance", sol.rule_report)
        self.assertIsInstance(sol.rule_report["Balance"]["penalty"], int)

    @pytest.mark.slow
    def test_acceptance_s5_many_locks_on_thin_panel(self):
        T = [72, 64, 56, 48, 40]
        locks = {}
        rows = [r for r in range(T[0]) if r % 3 != 0][: T[4]]
        row_set = set(rows)
        for r in rows:
            locks[(r, 4)] = ANGLE_STRINGS[r % 4]
        base_counts = {angle: 0 for angle in ANGLE_STRINGS}
        for r in rows:
            base_counts[ANGLE_STRINGS[r % 4]] += 1
        targets = []
        for idx, t in enumerate(T):
            extra = t - T[4]
            counts = dict(base_counts)
            counts["0"] += extra
            targets.append(counts)
        problem = SSTProblem(T=T, locks=locks, targets=targets)
        sol = problem.solve(time_limit_s=1.0)
        self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(
            validate_solution(T, sol.grid, locks=locks, targets=targets), []
        )
        for (r, p), value in locks.items():
            self.assertEqual(sol.grid[r][p], value)
        for r in range(len(sol.grid)):
            if r in row_set:
                continue
            self.assertEqual(sol.grid[r][4], "DROP")
        count = sum(1 for r in range(len(sol.grid)) if sol.grid[r][4] != "DROP")
        self.assertEqual(count, 40)
