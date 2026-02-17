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


def test_pdf_report_is_generated_and_contains_expected_sections(tmp_path: Path) -> None:
    pytest.importorskip("reportlab")
    pypdf = pytest.importorskip("pypdf")

    from sst.reporting.pdf_report import build_detailed_pdf_report

    artifacts_dir = tmp_path / "assets"
    report = evaluate_sst_detailed(
        grid=_sample_grid(),
        panel_names=["P1", "P2", "P3"],
        output_dir=str(artifacts_dir),
    )

    pdf_path = tmp_path / "detailed_report.pdf"
    out = build_detailed_pdf_report(report=report, output_path=str(pdf_path))
    assert out == str(pdf_path)
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0

    reader = pypdf.PdfReader(str(pdf_path))
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    assert "SST Detayli Degerlendirme Raporu" in text
    assert "Rule 1 - Symmetry" in text
    assert "Kural Tanimi" in text
    assert "Kuralin Beklentisi" in text
    assert "Oneriler" in text
    assert "Solver Referans Cezalari" in text
    assert "Appendix - Grid" in text
