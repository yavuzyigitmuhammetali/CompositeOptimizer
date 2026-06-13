import pytest

from sst_cp_sat import RuleConfig, SSTProblem
from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule
from sst.rules.regular_distribution import RegularDistributionRule


pytestmark = pytest.mark.unit


def _solve_case(
    T, *, rules, targets, fixed_grid, time_limit_s=0.2, collect_stats=False
):
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=1,
    )
    return problem.solve(
        stage="polish",
        time_limit_s=time_limit_s,
        fixed_grid=fixed_grid,
        adjacency_band_k=None,
        explain_infeasibility=False,
        collect_stats=collect_stats,
    )


def _legacy_penalty_for_grid(grid, counts):
    t = sum(counts)
    penalty = 0
    for a in range(4):
        cum = 0
        pos = 0
        for r_full, row in enumerate(grid):
            val = row[0]
            if val == "DROP":
                continue
            pos += 1
            if ANGLE_INDEX[val] == a:
                cum += 1
            diff = abs(cum * t - pos * counts[a])
            penalty += diff
    return penalty


def _targets_to_counts(targets_panel):
    if isinstance(targets_panel, dict):
        counts = [0, 0, 0, 0]
        for key, val in targets_panel.items():
            counts[ANGLE_INDEX[str(key)]] = int(val)
        return counts
    return [int(v) for v in targets_panel]


def _build_fixed_grid(T, angle="0"):
    R_full = max(T)
    grid = []
    for r in range(R_full):
        row = []
        for t in T:
            row.append(angle if r < t else "DROP")
        grid.append(row)
    return grid


class _DataSpyRule(Rule):
    name = "DataSpy"

    def __init__(self, config: RuleConfig):
        super().__init__(config)
        self.seen = None

    def add_soft(self, model, vars, data):
        self.seen = data
        return []

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


def test_regular_distribution_legacy_penalty_matches_reference():
    targets = [{"0": 2, "90": 2, "+45": 1, "-45": 1}]
    grid = [["0"], ["90"], ["0"], ["+45"], ["-45"], ["90"]]
    rule = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "legacy", "cluster_window": 0},
        )
    )
    sol = _solve_case([6], rules=[rule], targets=targets, fixed_grid=grid)
    counts = _targets_to_counts(targets[0])
    expected = _legacy_penalty_for_grid(grid, counts)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["RegularDistribution"]["penalty"] == expected


def test_regular_distribution_strided_stride_one_matches_legacy():
    targets = [{"0": 2, "90": 2, "+45": 1, "-45": 1}]
    grid = [["0"], ["90"], ["0"], ["+45"], ["-45"], ["90"]]
    legacy_rule = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "legacy", "cluster_window": 0},
        )
    )
    strided_rule = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "strided", "stride": 1, "cluster_window": 0},
        )
    )
    legacy_sol = _solve_case([6], rules=[legacy_rule], targets=targets, fixed_grid=grid)
    strided_sol = _solve_case(
        [6], rules=[strided_rule], targets=targets, fixed_grid=grid
    )
    assert legacy_sol.status in ("OPTIMAL", "FEASIBLE")
    assert strided_sol.status in ("OPTIMAL", "FEASIBLE")
    assert (
        strided_sol.rule_report["RegularDistribution"]["penalty"]
        == legacy_sol.rule_report["RegularDistribution"]["penalty"]
    )


def test_regular_distribution_strided_reduces_model_size():
    T = [72, 64, 56, 48, 40]
    targets = []
    for t in T:
        targets.append({"0": t, "90": 0, "+45": 0, "-45": 0})
    grid = _build_fixed_grid(T, angle="0")
    legacy_rule = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "legacy", "cluster_window": 0},
        )
    )
    strided_rule = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "strided", "stride": 4, "cluster_window": 0},
        )
    )
    legacy_sol = _solve_case(
        T,
        rules=[legacy_rule],
        targets=targets,
        fixed_grid=grid,
        time_limit_s=0.1,
        collect_stats=True,
    )
    strided_sol = _solve_case(
        T,
        rules=[strided_rule],
        targets=targets,
        fixed_grid=grid,
        time_limit_s=0.1,
        collect_stats=True,
    )
    assert legacy_sol.stats
    assert strided_sol.stats
    assert strided_sol.stats["vars_total"] < legacy_sol.stats["vars_total"]


def test_regular_distribution_cluster_penalty_toggle():
    targets = [{"0": 3, "90": 0, "+45": 0, "-45": 0}]
    grid = [["0"], ["0"], ["0"]]
    rule_cluster = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "impl": "strided",
                "stride": 1,
                "cluster_window": 3,
                "cluster_k": 1,
                "cluster_weight": 1,
                "enable_cluster": True,
            },
        )
    )
    rule_no_cluster = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "impl": "strided",
                "stride": 1,
                "cluster_window": 3,
                "cluster_k": 1,
                "cluster_weight": 1,
                "enable_cluster": False,
            },
        )
    )
    sol_cluster = _solve_case(
        [3], rules=[rule_cluster], targets=targets, fixed_grid=grid
    )
    sol_no_cluster = _solve_case(
        [3], rules=[rule_no_cluster], targets=targets, fixed_grid=grid
    )
    assert sol_cluster.status in ("OPTIMAL", "FEASIBLE")
    assert sol_no_cluster.status in ("OPTIMAL", "FEASIBLE")
    assert sol_cluster.rule_report["RegularDistribution"]["penalty"] > 0
    assert sol_no_cluster.rule_report["RegularDistribution"]["penalty"] == 0


def test_regular_distribution_scale_by_stride_brings_penalty_closer():
    targets = [{"0": 2, "90": 2, "+45": 1, "-45": 1}]
    grid = [["0"], ["90"], ["0"], ["+45"], ["-45"], ["90"]]
    legacy_rule = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "legacy", "cluster_window": 0},
        )
    )
    strided_unscaled = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "impl": "strided",
                "stride": 2,
                "cluster_window": 0,
                "scale_by_stride": False,
            },
        )
    )
    strided_scaled = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "impl": "strided",
                "stride": 2,
                "cluster_window": 0,
                "scale_by_stride": True,
            },
        )
    )
    legacy_sol = _solve_case([6], rules=[legacy_rule], targets=targets, fixed_grid=grid)
    unscaled_sol = _solve_case(
        [6], rules=[strided_unscaled], targets=targets, fixed_grid=grid
    )
    scaled_sol = _solve_case(
        [6], rules=[strided_scaled], targets=targets, fixed_grid=grid
    )
    penalty_legacy = legacy_sol.rule_report["RegularDistribution"]["penalty"]
    penalty_unscaled = unscaled_sol.rule_report["RegularDistribution"]["penalty"]
    penalty_scaled = scaled_sol.rule_report["RegularDistribution"]["penalty"]
    assert penalty_scaled >= penalty_unscaled * 1.5
    assert abs(penalty_scaled - penalty_legacy) < abs(penalty_unscaled - penalty_legacy)


def test_regular_distribution_zero_target_skip_reduces_model_size():
    T = [48, 40, 32]
    targets = []
    for t in T:
        targets.append({"0": t, "90": 0, "+45": 0, "-45": 0})
    grid = _build_fixed_grid(T, angle="0")
    rule_skip = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"impl": "strided", "stride": 2, "cluster_window": 0},
        )
    )
    rule_no_skip = RegularDistributionRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "impl": "strided",
                "stride": 2,
                "cluster_window": 0,
                "disable_zero_skip": True,
            },
        )
    )
    sol_skip = _solve_case(
        T,
        rules=[rule_skip],
        targets=targets,
        fixed_grid=grid,
        time_limit_s=0.1,
        collect_stats=True,
    )
    sol_no_skip = _solve_case(
        T,
        rules=[rule_no_skip],
        targets=targets,
        fixed_grid=grid,
        time_limit_s=0.1,
        collect_stats=True,
    )
    assert sol_skip.stats["vars_total"] < sol_no_skip.stats["vars_total"]


def test_target_counts_are_available_in_data():
    spy = _DataSpyRule(RuleConfig(mode="SOFT"))
    targets = [{"0": 2, "90": 0, "+45": 0, "-45": 0}]
    grid = [["0"], ["0"]]
    _solve_case([2], rules=[spy], targets=targets, fixed_grid=grid)
    assert spy.seen is not None
    assert "target_counts" in spy.seen
    assert spy.seen["target_counts"][0][0] == 2
