from __future__ import annotations

from pathlib import Path

import pytest

from sst.reporting.external_evaluator import evaluate_sst_detailed


def _sample_grid() -> list[list[str]]:
    return [
        ["90", "+45", "+45", "+45"],
        ["-45", "-45", "-45", "DROP"],
        ["0", "0", "0", "DROP"],
        ["0", "0", "0", "DROP"],
        ["-45", "-45", "-45", "DROP"],
        ["+45", "+45", "+45", "+45"],
    ]


def test_pdf_report_uses_visual_page_only_when_evidence_exists(tmp_path: Path) -> None:
    pytest.importorskip("reportlab")
    pypdf = pytest.importorskip("pypdf")

    from sst.reporting.pdf_report import build_detailed_pdf_report

    report = evaluate_sst_detailed(
        grid=_sample_grid(),
        panel_names=["P1", "P2", "P3", "P4"],
        output_dir=str(tmp_path / "assets"),
        language="en",
    )
    pdf_path = tmp_path / "layout_report.pdf"
    build_detailed_pdf_report(report=report, output_path=str(pdf_path), language="en")

    reader = pypdf.PdfReader(str(pdf_path))
    page_texts = [page.extract_text() or "" for page in reader.pages]
    rule_images = (report.artifacts or {}).get("rule_images", {})
    if not isinstance(rule_images, dict):
        rule_images = {}

    pages_for_rule = []
    for idx, evaluation in enumerate(report.rule_evaluations, start=1):
        marker = f"{idx}. {evaluation.display_name}"
        matches = [
            page_idx for page_idx, text in enumerate(page_texts) if marker in text
        ]
        expected = 2 if str(evaluation.rule_id) in rule_images else 1
        assert len(matches) == expected, (
            f"Rule marker '{marker}' should appear on exactly {expected} page(s)."
        )
        pages_for_rule.extend(matches)

    assert len(set(pages_for_rule)) == sum(
        2 if str(item.rule_id) in rule_images else 1 for item in report.rule_evaluations
    )
