from __future__ import annotations

from sst.reporting.external_evaluator import evaluate_sst_detailed


def _problematic_grid() -> list[list[str]]:
    return [
        ["0", "DROP", "DROP"],
        ["0", "+45", "DROP"],
        ["90", "+45", "0"],
        ["0", "+45", "90"],
        ["0", "DROP", "+45"],
        ["90", "DROP", "DROP"],
    ]


def test_external_evaluator_generates_explanations_and_cell_findings() -> None:
    report = evaluate_sst_detailed(
        grid=_problematic_grid(), panel_names=["P1", "P2", "P3"]
    )

    assert report.rule_evaluations
    assert all(str(entry.explanation).strip() for entry in report.rule_evaluations)

    detailed_findings = []
    for entry in report.rule_evaluations:
        for finding in entry.findings:
            if finding.cells:
                detailed_findings.append(finding)

    assert detailed_findings, (
        "Expected at least one finding with explicit cell coordinates."
    )
    assert any(
        ("Panel" in finding.message) or ("satir" in finding.message)
        for finding in detailed_findings
    )
