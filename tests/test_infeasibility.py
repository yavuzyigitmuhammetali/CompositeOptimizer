import unittest

import pytest

from sst_cp_sat import DropOffPackageRule, MaxGroupingRule, RuleConfig, SSTProblem

pytestmark = pytest.mark.robustness


class TestInfeasibility(unittest.TestCase):
    def test_grouping_rule_infeasible(self):
        rule = MaxGroupingRule(RuleConfig(mode="HARD", params={"max_group": 2}))
        problem = SSTProblem(
            T=[3],
            locks={(0, 0): "0", (1, 0): "0", (2, 0): "0"},
            targets=[{"0": 3, "90": 0, "+45": 0, "-45": 0}],
            rules=[rule],
        )
        sol = problem.solve(time_limit_s=0.2)
        self.assertEqual(sol.status, "INFEASIBLE")

    def test_dropoff_package_rule_infeasible(self):
        rule = DropOffPackageRule(RuleConfig(mode="HARD", params={"window": 2, "k": 1}))
        locks = {
            (2, 0): "0",
            (2, 1): "DROP",
            (3, 0): "0",
            (3, 1): "DROP",
        }
        targets = [
            {"0": 4, "90": 0, "+45": 0, "-45": 0},
            {"0": 2, "90": 0, "+45": 0, "-45": 0},
        ]
        problem = SSTProblem(
            T=[4, 2],
            locks=locks,
            targets=targets,
            rules=[rule],
        )
        sol = problem.solve(time_limit_s=0.2)
        self.assertEqual(sol.status, "INFEASIBLE")

    def test_grouping_infeasible_assumptions(self):
        rule = MaxGroupingRule(
            RuleConfig(
                mode="HARD", params={"max_group": 2, "assumption_friendly": True}
            )
        )
        locks = {(0, 0): "0", (1, 0): "0", (2, 0): "0"}
        problem = SSTProblem(
            T=[3],
            locks=locks,
            targets=[{"0": 3, "90": 0, "+45": 0, "-45": 0}],
            rules=[rule],
        )
        sol = problem.solve(time_limit_s=0.2)
        self.assertEqual(sol.status, "INFEASIBLE")
        self.assertIn("hard_rule:MaxGrouping", sol.infeasible_assumptions)
