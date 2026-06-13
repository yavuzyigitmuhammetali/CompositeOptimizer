from __future__ import annotations

from sst.reporting.external_evaluator import evaluate_sst_detailed


def _grid_with_violations() -> list[list[str]]:
    return [
        ["90", "+45"],
        ["-45", "-45"],
        ["0", "0"],
        ["0", "0"],
        ["-45", "-45"],
        ["+45", "+45"],
    ]


def test_external_evaluator_localizes_report_to_english() -> None:
    report = evaluate_sst_detailed(
        grid=_grid_with_violations(),
        panel_names=["P1", "P2"],
        language="en",
    )

    assert report.metadata.get("language") == "en"
    assert any("This report is generated" in note for note in report.notes)

    symmetry = next(
        item for item in report.rule_evaluations if item.rule_id == "Symmetry"
    )
    assert "Symmetry score is computed" in symmetry.explanation
    assert symmetry.findings
    assert any("not mirrored" in finding.message for finding in symmetry.findings)
