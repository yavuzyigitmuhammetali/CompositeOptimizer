import unittest

import pytest

from sst_cp_sat import MaxGroupingRule, RuleConfig, SSTProblem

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
        sol = problem.solve()
        self.assertEqual(sol.status, "INFEASIBLE")

    def test_grouping_infeasible_assumptions(self):
        rule = MaxGroupingRule(
            RuleConfig(mode="HARD", params={"max_group": 2, "assumption_friendly": True})
        )
        locks = {(0, 0): "0", (1, 0): "0", (2, 0): "0"}
        problem = SSTProblem(
            T=[3],
            locks=locks,
            targets=[{"0": 3, "90": 0, "+45": 0, "-45": 0}],
            rules=[rule],
        )
        sol = problem.solve()
        self.assertEqual(sol.status, "INFEASIBLE")
        self.assertIn("hard_rule:MaxGrouping", sol.infeasible_assumptions)
