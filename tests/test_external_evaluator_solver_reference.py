from __future__ import annotations

from sst.reporting.external_evaluator import evaluate_sst_detailed


def _sample_grid() -> list[list[str]]:
    return [
        ["+45", "+45"],
        ["-45", "-45"],
        ["0", "0"],
        ["0", "0"],
        ["-45", "-45"],
        ["+45", "+45"],
    ]


def _by_rule(report):
    return {entry.rule_id: entry for entry in report.rule_evaluations}


def test_external_evaluator_maps_solver_penalties_as_reference() -> None:
    solver_rule_report = {
        "Symmetry": {"penalty": 12, "count": 3},
        "InterlaminarShear": {"penalty": 5, "count": 2},
        "GeneralDisorientation": {"penalty": 7, "count": 4},
        "NoSurfaceDrop": {"penalty": 2, "count": 1},
        "NoNearMidplaneDrop": {"penalty": 4, "count": 2},
        "DropOffUniform": {"penalty": 3, "count": 2},
        "DropOffPackage": {"penalty": 1, "count": 1},
    }
    report = evaluate_sst_detailed(
        grid=_sample_grid(),
        panel_names=["P1", "P2"],
        solver_rule_report=solver_rule_report,
    )
    by_rule = _by_rule(report)

    assert by_rule["Symmetry"].solver_penalty == 12
    assert by_rule["Symmetry"].solver_count == 3

    assert by_rule["InterlaminarDisorientation"].solver_penalty == 12
    assert by_rule["InterlaminarDisorientation"].solver_count == 6

    assert by_rule["SurfaceDropProtection"].solver_penalty == 6
    assert by_rule["SurfaceDropProtection"].solver_count == 3

    assert by_rule["DropOffStrategy"].solver_penalty == 4
    assert by_rule["DropOffStrategy"].solver_count == 3

    assert by_rule["Balance"].solver_penalty is None
    assert by_rule["Balance"].solver_count is None
