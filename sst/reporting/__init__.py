from __future__ import annotations

from typing import Any

from .canonical_profile import CANONICAL_EVALUATION_PROFILE
from .external_evaluator import CANONICAL_PROFILE, evaluate_sst_detailed
from .types import CellRef, DetailedEvaluationReport, RuleEvaluation, RuleFinding

try:
    from .pdf_report import build_detailed_pdf_report
except Exception as _pdf_import_error:
    _PDF_IMPORT_ERROR = _pdf_import_error

    def build_detailed_pdf_report(*args: Any, **kwargs: Any) -> str:
        raise ModuleNotFoundError(
            "Detailed PDF reporting requires optional dependency 'reportlab'."
        ) from _PDF_IMPORT_ERROR

__all__ = [
    "CANONICAL_PROFILE",
    "CANONICAL_EVALUATION_PROFILE",
    "CellRef",
    "DetailedEvaluationReport",
    "RuleEvaluation",
    "RuleFinding",
    "build_detailed_pdf_report",
    "evaluate_sst_detailed",
]
