import sys

import pytest

from sst_cp_sat import CouplingRule, RuleConfig, SSTProblem


pytestmark = pytest.mark.slow


def _build_monotone_grid(T):
    if not T:
        raise ValueError("T is empty")
    R_full = max(T)
    pattern = ["+45", "-45", "0", "90"]
    row_angles = [pattern[i % len(pattern)] for i in range(R_full)]
    grid = []
    for r in range(R_full):
        angle = row_angles[r]
        row = [angle if r < T[p] else "DROP" for p in range(len(T))]
        grid.append(row)
    targets = []
    for p in range(len(T)):
        counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
        for r in range(R_full):
            val = grid[r][p]
            if val in counts:
                counts[val] += 1
        targets.append(counts)
    return grid, targets


def test_coupling_scan_reduces_model_size_vs_legacy_adjacency():
    # Chosen to make adjacency expensive enough to show a clear delta,
    # but still fast to solve in CI and local runs.
    T = [30, 28, 26, 24, 22, 20, 18, 16, 14, 12]
    grid, targets = _build_monotone_grid(T)

    scan = CouplingRule(RuleConfig(mode="SOFT", weight=1, params={"impl": "scan"}))
    legacy = CouplingRule(
        RuleConfig(mode="SOFT", weight=1, params={"impl": "legacy_adjacency"})
    )

    if sys.platform.startswith("win"):
        scan_time_limit_s = 2.0
        legacy_time_limit_s = 4.0
    else:
        scan_time_limit_s = 0.2
        legacy_time_limit_s = 0.8

    scan_sol = SSTProblem(
        T=T,
        targets=targets,
        rules=[scan],
        num_search_workers=1,
        random_seed=1,
    ).solve(
        stage="polish",
        fixed_grid=grid,
        adjacency_band_k=None,
        collect_stats=True,
        time_limit_s=scan_time_limit_s,
        explain_infeasibility=False,
    )
    legacy_sol = SSTProblem(
        T=T,
        targets=targets,
        rules=[legacy],
        num_search_workers=1,
        random_seed=1,
    ).solve(
        stage="polish",
        fixed_grid=grid,
        adjacency_band_k=None,
        collect_stats=True,
        time_limit_s=legacy_time_limit_s,
        explain_infeasibility=False,
    )

    assert scan_sol.status in ("OPTIMAL", "FEASIBLE")
    assert legacy_sol.status in ("OPTIMAL", "FEASIBLE")

    # Same semantics, different modeling strategy.
    assert (
        scan_sol.rule_report["Coupling"]["count"]
        == legacy_sol.rule_report["Coupling"]["count"]
    )

    scan_bool = int(scan_sol.stats.get("vars_bool", 0))
    legacy_bool = int(legacy_sol.stats.get("vars_bool", 0))
    assert scan_bool > 0 and legacy_bool > 0

    # Expect a meaningful reduction when adjacency variables are avoided.
    assert scan_bool < legacy_bool
    assert legacy_bool >= int(scan_bool * 1.2)
