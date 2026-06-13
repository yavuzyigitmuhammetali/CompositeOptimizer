from __future__ import annotations

from sst.reporting.external_evaluator import evaluate_sst_detailed


def _get_score(report, rule_id: str) -> float:
    for entry in report.rule_evaluations:
        if entry.rule_id == rule_id:
            return float(entry.score_0_100)
    raise AssertionError(f"Rule not found: {rule_id}")


def _good_grid() -> list[list[str]]:
    return [
        ["+45", "+45", "+45"],
        ["-45", "-45", "DROP"],
        ["0", "0", "DROP"],
        ["0", "0", "DROP"],
        ["-45", "-45", "DROP"],
        ["+45", "+45", "+45"],
    ]


def _bad_symmetry_grid() -> list[list[str]]:
    grid = _good_grid()
    grid[0][0] = "90"
    return grid


def _bad_grouping_grid() -> list[list[str]]:
    return [
        ["0", "+45", "+45"],
        ["0", "-45", "DROP"],
        ["0", "0", "DROP"],
        ["0", "0", "DROP"],
        ["0", "-45", "DROP"],
        ["0", "+45", "+45"],
    ]


def test_external_evaluator_scores_drop_when_rule_quality_degrades() -> None:
    good_report = evaluate_sst_detailed(
        grid=_good_grid(), panel_names=["P1", "P2", "P3"]
    )
    bad_symmetry_report = evaluate_sst_detailed(
        grid=_bad_symmetry_grid(), panel_names=["P1", "P2", "P3"]
    )
    bad_grouping_report = evaluate_sst_detailed(
        grid=_bad_grouping_grid(), panel_names=["P1", "P2", "P3"]
    )

    assert _get_score(bad_symmetry_report, "Symmetry") < _get_score(
        good_report, "Symmetry"
    )
    assert _get_score(bad_grouping_report, "MaxGrouping") < _get_score(
        good_report, "MaxGrouping"
    )


def test_external_evaluator_scores_use_two_decimal_precision() -> None:
    report = evaluate_sst_detailed(grid=_good_grid(), panel_names=["P1", "P2", "P3"])
    scores = [entry.score_0_100 for entry in report.rule_evaluations]
    assert scores
    for score in scores:
        assert round(float(score), 2) == float(score)

    serialized_scores = [
        item["score_0_100"]
        for item in report.to_dict()["rule_evaluations"]
        if "score_0_100" in item
    ]
    assert serialized_scores
    for score in serialized_scores:
        assert round(float(score), 2) == float(score)
