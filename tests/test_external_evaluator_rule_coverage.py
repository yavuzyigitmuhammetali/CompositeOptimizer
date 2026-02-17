from __future__ import annotations

from sst.reporting.external_evaluator import evaluate_sst_detailed


def _sample_grid() -> list[list[str]]:
    return [
        ["+45", "+45", "+45"],
        ["-45", "-45", "DROP"],
        ["0", "0", "DROP"],
        ["0", "0", "DROP"],
        ["-45", "-45", "DROP"],
        ["+45", "+45", "+45"],
    ]


def test_external_evaluator_covers_all_target_rules() -> None:
    report = evaluate_sst_detailed(grid=_sample_grid(), panel_names=["P1", "P2", "P3"])
    rule_ids = {entry.rule_id for entry in report.rule_evaluations}
    assert rule_ids == {
        "Symmetry",
        "Balance",
        "OrientationPercentage",
        "ExternalPlies",
        "RegularDistribution",
        "MaxGrouping",
        "BucklingPlacement",
        "LateralBending",
        "Coupling",
        "InterlaminarDisorientation",
        "DropOffStrategy",
        "SurfaceDropProtection",
        "PanelValidation",
    }
    report_dict = report.to_dict()
    assert "total_score" not in report_dict
    assert "overall_score" not in report_dict
