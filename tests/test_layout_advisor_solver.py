import pytest

from sst.validation.orientation_percentage import evaluate_orientation_percentage_panels
from sst.rules.orientation_percentage import OrientationPercentageRule
from sst_cp_sat import BalanceRule, RuleConfig, SSTProblem


pytestmark = pytest.mark.unit


def _single_panel_counts(grid):
    counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
    for row in grid:
        value = str(row[0])
        if value != "DROP":
            counts[value] += 1
    return counts


def test_relaxed_count_layout_advisor_solve_finds_nearest_feasible_counts():
    targets = [{"0": 4, "90": 0, "+45": 0, "-45": 0}]
    rules = [
        BalanceRule(RuleConfig(mode="HARD")),
        OrientationPercentageRule(
            RuleConfig(mode="HARD", params={"min_pct": 0.08, "max_pct": 0.67})
        ),
    ]
    problem = SSTProblem(
        T=[4],
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=7,
    )

    exact = problem.solve(time_limit_s=0.2)
    assert exact.status == "INFEASIBLE"

    relaxed = problem.solve(
        time_limit_s=0.5,
        enforce_target_counts=False,
        count_deviation_targets=targets,
    )

    assert relaxed.status in ("OPTIMAL", "FEASIBLE")
    counts = _single_panel_counts(relaxed.grid)
    assert counts["+45"] == counts["-45"]

    panels = [
        {
            "name": "P1",
            "count0": counts["0"],
            "count90": counts["90"],
            "count45": counts["+45"],
            "countm45": counts["-45"],
        }
    ]
    _bounds, results = evaluate_orientation_percentage_panels(panels, None)
    assert results[0].ok

    assert relaxed.rule_report["Balance"]["penalty"] == 0
    assert relaxed.rule_report["OrientationPercentage"]["penalty"] == 0
    assert relaxed.rule_report["PanelCountDeviation"]["penalty"] > 0
