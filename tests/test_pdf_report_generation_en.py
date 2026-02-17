from __future__ import annotations

from pathlib import Path

import pytest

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


def test_pdf_report_english_generation(tmp_path: Path) -> None:
    pytest.importorskip("reportlab")
    pypdf = pytest.importorskip("pypdf")

    from sst.reporting.pdf_report import build_detailed_pdf_report

    report = evaluate_sst_detailed(
        grid=_sample_grid(),
        panel_names=["P1", "P2", "P3"],
        output_dir=str(tmp_path / "assets_en"),
        language="en",
    )

    pdf_path = tmp_path / "detailed_report_en.pdf"
    build_detailed_pdf_report(report=report, output_path=str(pdf_path), language="en")

    reader = pypdf.PdfReader(str(pdf_path))
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    assert "Detailed SST Evaluation Report" in text
    assert "Rule Definition" in text
    assert "Rule Expectation" in text
    assert "Recommendations" in text
    assert "Solver Reference Penalties" in text
    assert "Appendix - Grid" in text
